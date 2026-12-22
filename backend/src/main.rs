use axum::{
    Json, Router,
    extract::{Path, State},
    http::StatusCode,
    response::{IntoResponse, Response},
    routing::{get, post, put},
};
use greencompute::{
    carbon::{self, Profile},
    experiment, forecast_ml,
    scheduler::{self, Task},
};
use serde::{Deserialize, Serialize};
use sqlx::{Row, SqlitePool, sqlite::SqliteConnectOptions};
use std::{path::PathBuf, str::FromStr, time::Duration};
use tower_http::services::ServeDir;
#[derive(Clone)]
struct AppState {
    db: SqlitePool,
    profiles: Vec<Profile>,
    client: reqwest::Client,
}
#[derive(Debug)]
struct AppError(StatusCode, String);
impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        (self.0, Json(serde_json::json!({"error":self.1}))).into_response()
    }
}
fn bad(e: String) -> AppError {
    AppError(StatusCode::BAD_REQUEST, e)
}
fn internal(e: impl std::fmt::Display) -> AppError {
    eprintln!("Server error: {e}");
    AppError(
        StatusCode::INTERNAL_SERVER_ERROR,
        "Internal storage or application error.".into(),
    )
}
fn upstream(e: String) -> AppError {
    AppError(
        StatusCode::BAD_GATEWAY,
        format!("NESO data unavailable: {e}. Select a historical day instead."),
    )
}
#[derive(Deserialize)]
struct TaskInput {
    name: String,
    duration_slots: usize,
    deadline_slot: usize,
    power_w: u32,
}
impl TaskInput {
    fn into_task(self, id: String) -> Task {
        Task {
            id,
            name: self.name,
            duration_slots: self.duration_slots,
            deadline_slot: self.deadline_slot,
            power_w: self.power_w,
        }
    }
}
async fn list_tasks(State(s): State<AppState>) -> Result<Json<Vec<Task>>, AppError> {
    let rows =
        sqlx::query("SELECT id,name,duration_slots,deadline_slot,power_w FROM tasks ORDER BY id")
            .fetch_all(&s.db)
            .await
            .map_err(internal)?;
    Ok(Json(
        rows.iter()
            .map(|r| Task {
                id: r.get::<i64, _>("id").to_string(),
                name: r.get("name"),
                duration_slots: r.get::<i64, _>("duration_slots") as usize,
                deadline_slot: r.get::<i64, _>("deadline_slot") as usize,
                power_w: r.get::<i64, _>("power_w") as u32,
            })
            .collect(),
    ))
}
async fn create_task(
    State(s): State<AppState>,
    Json(input): Json<TaskInput>,
) -> Result<impl IntoResponse, AppError> {
    let mut t = input.into_task("pending".into());
    scheduler::validate_task(&t).map_err(bad)?;
    // Bound stored workload count. SQLite serializes the single INSERT statement.
    let result=sqlx::query("INSERT INTO tasks (name,duration_slots,deadline_slot,power_w) SELECT ?,?,?,? WHERE (SELECT count(*) FROM tasks)<48")
        .bind(&t.name).bind(t.duration_slots as i64).bind(t.deadline_slot as i64).bind(i64::from(t.power_w)).execute(&s.db).await.map_err(internal)?;
    if result.rows_affected() == 0 {
        return Err(bad("At most 48 tasks are supported.".into()));
    }
    t.id = result.last_insert_rowid().to_string();
    Ok((StatusCode::CREATED, Json(t)))
}
async fn update_task(
    State(s): State<AppState>,
    Path(id): Path<i64>,
    Json(input): Json<TaskInput>,
) -> Result<Json<Task>, AppError> {
    let t = input.into_task(id.to_string());
    scheduler::validate_task(&t).map_err(bad)?;
    let result = sqlx::query(
        "UPDATE tasks SET name=?,duration_slots=?,deadline_slot=?,power_w=? WHERE id=?",
    )
    .bind(&t.name)
    .bind(t.duration_slots as i64)
    .bind(t.deadline_slot as i64)
    .bind(i64::from(t.power_w))
    .bind(id)
    .execute(&s.db)
    .await
    .map_err(internal)?;
    if result.rows_affected() == 0 {
        return Err(AppError(StatusCode::NOT_FOUND, "Task not found.".into()));
    }
    Ok(Json(t))
}
async fn delete_task(
    State(s): State<AppState>,
    Path(id): Path<i64>,
) -> Result<StatusCode, AppError> {
    let result = sqlx::query("DELETE FROM tasks WHERE id=?")
        .bind(id)
        .execute(&s.db)
        .await
        .map_err(internal)?;
    if result.rows_affected() == 0 {
        return Err(AppError(StatusCode::NOT_FOUND, "Task not found.".into()));
    }
    Ok(StatusCode::NO_CONTENT)
}
async fn reset_tasks(State(s): State<AppState>) -> Result<Json<Vec<Task>>, AppError> {
    let mut tx = s.db.begin().await.map_err(internal)?;
    sqlx::query("DELETE FROM tasks")
        .execute(&mut *tx)
        .await
        .map_err(internal)?;
    for (name, duration, deadline, power) in [
        ("Database backup", 2, 32, 140),
        ("Image processing", 4, 36, 200),
        ("Report generation", 1, 24, 80),
        ("Data analysis", 3, 44, 175),
    ] {
        sqlx::query("INSERT INTO tasks(name,duration_slots,deadline_slot,power_w) VALUES(?,?,?,?)")
            .bind(name)
            .bind(duration)
            .bind(deadline)
            .bind(power)
            .execute(&mut *tx)
            .await
            .map_err(internal)?;
    }
    tx.commit().await.map_err(internal)?;
    list_tasks(State(s)).await
}
async fn profiles(State(s): State<AppState>) -> Json<Vec<Profile>> {
    Json(s.profiles)
}
async fn forecast(State(s): State<AppState>) -> Result<Json<Profile>, AppError> {
    Ok(Json(carbon::forecast(&s.client).await.map_err(upstream)?))
}
#[derive(Deserialize)]
struct CompareInput {
    tasks: Vec<Task>,
    profile: Profile,
}
#[derive(Serialize)]
struct CompareOutput {
    profile: Profile,
    comparison: scheduler::Comparison,
    tasks: Vec<Task>,
}
async fn compare(Json(input): Json<CompareInput>) -> Result<Json<CompareOutput>, AppError> {
    let result = scheduler::compare(&input.tasks, &input.profile.intensities).map_err(bad)?;
    Ok(Json(CompareOutput {
        profile: input.profile,
        comparison: result,
        tasks: input.tasks,
    }))
}
async fn ml_forecast() -> Result<Json<serde_json::Value>, AppError> {
    let mut archive = forecast_ml::archive().map_err(internal)?;
    let scheduling: serde_json::Value = serde_json::from_str(include_str!(
        "../../experiments/forecast/scheduling_results.json"
    ))
    .map_err(internal)?;
    if scheduling["data_manifest_sha256"] != archive["data_manifest_sha256"] {
        return Err(internal("Forecast and scheduler archives do not match"));
    }
    archive
        .as_object_mut()
        .ok_or_else(|| internal("Invalid ML archive"))?
        .remove("validation_days");
    archive["scheduling"] = serde_json::json!({
        "description": scheduling["description"],
        "scenario_count": scheduling["scenario_count"],
        "run_count": scheduling["run_count"],
        "summaries": scheduling["summaries"],
    });
    Ok(Json(archive))
}
async fn run_experiment() -> Result<Json<experiment::Experiment>, AppError> {
    Ok(Json(experiment::run().map_err(internal)?))
}
#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..");
    let db_url = std::env::var("DATABASE_URL")
        .unwrap_or_else(|_| format!("sqlite://{}", root.join("data/greencompute.db").display()));
    let opts = SqliteConnectOptions::from_str(&db_url)?.create_if_missing(true);
    let db = sqlx::sqlite::SqlitePoolOptions::new()
        .max_connections(1)
        .connect_with(opts)
        .await?;
    sqlx::query("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, duration_slots INTEGER NOT NULL CHECK(duration_slots BETWEEN 1 AND 48), deadline_slot INTEGER NOT NULL CHECK(deadline_slot BETWEEN duration_slots AND 48), power_w INTEGER NOT NULL CHECK(power_w BETWEEN 1 AND 5000))").execute(&db).await?;
    let state = AppState {
        db,
        profiles: carbon::historical().map_err(std::io::Error::other)?,
        client: reqwest::Client::builder()
            .timeout(Duration::from_secs(15))
            .build()?,
    };
    let app = Router::new()
        .route(
            "/api/health",
            get(|| async { Json(serde_json::json!({"status":"ok"})) }),
        )
        .route("/api/tasks", get(list_tasks).post(create_task))
        .route("/api/tasks/{id}", put(update_task).delete(delete_task))
        .route("/api/demo/reset", post(reset_tasks))
        .route("/api/profiles", get(profiles))
        .route("/api/forecast", get(forecast))
        .route("/api/ml-forecast", get(ml_forecast))
        .route("/api/compare", post(compare))
        .route("/api/experiments", get(run_experiment))
        .fallback_service(ServeDir::new(root.join("frontend/dist")))
        .with_state(state);
    let addr = std::env::var("GREENCOMPUTE_ADDR").unwrap_or_else(|_| "127.0.0.1:3000".into());
    let listener = tokio::net::TcpListener::bind(&addr).await?;
    println!("GreenCompute: http://{addr}");
    axum::serve(listener, app).await?;
    Ok(())
}
