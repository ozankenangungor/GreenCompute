//! Archived, day-ahead ML forecast replay. No Python runtime is needed by the web server.
use chrono::{Duration, NaiveDate};
use serde::{Deserialize, Serialize};
use serde_json::Value;

const ARCHIVE: &str = include_str!("../../experiments/forecast/forecast_results.json");

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct ForecastDay {
    pub date: String,
    pub actual: Vec<u32>,
    pub daily_naive: Vec<u32>,
    pub weekly_naive: Vec<u32>,
    pub ml: Vec<u32>,
}

pub fn archive() -> Result<Value, String> {
    let report: Value = serde_json::from_str(ARCHIVE).map_err(|e| e.to_string())?;
    if report["schema_version"] != 1 || report["model"] != "HistGradientBoostingRegressor" {
        return Err("Unexpected forecast archive schema or model".into());
    }
    days(&report)?;
    Ok(report)
}

pub fn days(report: &Value) -> Result<Vec<ForecastDay>, String> {
    let ds: Vec<ForecastDay> =
        serde_json::from_value(report["test_days"].clone()).map_err(|e| e.to_string())?;
    let start = NaiveDate::parse_from_str(
        report["splits"]["test_start"]
            .as_str()
            .ok_or("Missing test start")?,
        "%Y-%m-%d",
    )
    .map_err(|e| e.to_string())?;
    let end = NaiveDate::parse_from_str(
        report["splits"]["test_end_exclusive"]
            .as_str()
            .ok_or("Missing test end")?,
        "%Y-%m-%d",
    )
    .map_err(|e| e.to_string())?;
    if ds.is_empty() || (end - start).num_days() != ds.len() as i64 {
        return Err("Unexpected test-day count".into());
    }
    for (i, d) in ds.iter().enumerate() {
        let expected = (start + Duration::days(i as i64))
            .format("%Y-%m-%d")
            .to_string();
        if d.date != expected
            || [&d.actual, &d.daily_naive, &d.weekly_naive, &d.ml]
                .iter()
                .any(|v| v.len() != 48 || v.iter().any(|&x| x > 5000))
        {
            return Err(format!("Invalid forecast day {}", d.date));
        }
    }
    Ok(ds)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn archive_contains_complete_ordered_days() {
        let report = archive().unwrap();
        assert_eq!(days(&report).unwrap().len(), 41);
    }
    #[test]
    fn rejects_incomplete_or_out_of_range_profile() {
        let mut report = archive().unwrap();
        report["test_days"][0]["ml"][0] = serde_json::json!(5001);
        assert!(days(&report).is_err());
        let mut report = archive().unwrap();
        report["test_days"][0]["ml"].as_array_mut().unwrap().pop();
        assert!(days(&report).is_err());
    }
    #[test]
    fn rejects_wrong_date() {
        let mut report = archive().unwrap();
        report["test_days"][0]["date"] = serde_json::json!("2026-12-01");
        assert!(days(&report).is_err());
    }
}
