//! Optional, authenticated Turkey data adapter. The academic token is never sent to the UI.
//! Request hourly data, explicitly hold each hourly value over its two scheduler slots.
//! Electricity Maps reports gCO2eq/kWh, unlike NESO's generation CO2/kWh.
use crate::carbon::{Profile, TR, TR_UNIT};
use chrono::{DateTime, Duration, NaiveDate, Timelike, Utc};
use reqwest::{Client, StatusCode, header::HeaderValue};
use serde::Deserialize;
use std::collections::BTreeMap;

const BASE: &str = "https://api.electricitymaps.com/v5/carbon-intensity";
pub const SOURCE: &str = "Electricity Maps · Türkiye (TR), direct, consumption-based · hourly (held over two half-hour slots)";
const COMMON: [(&str, &str); 5] = [
    ("zone", TR),
    ("temporalGranularity", "hourly"),
    ("resamplingMethod", "NONE"),
    ("emissionFactorType", "direct"),
    ("flowTraced", "true"),
];

#[derive(Debug)]
pub enum Error {
    NotConfigured,
    Invalid(String),
    Unavailable(String),
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Envelope {
    zone: String,
    unit: String,
    flow_traced: bool,
    emission_factor_type: String,
    temporal_granularity: String,
    resampling_method: String,
    data: Vec<Datum>,
}
#[derive(Deserialize)]
struct Datum {
    value: Option<f64>,
    datetime: DateTime<Utc>,
}

pub fn configured() -> bool {
    std::env::var("ELECTRICITY_MAPS_API_KEY").is_ok_and(|s| !s.trim().is_empty())
}

async fn request(
    client: &Client,
    route: &str,
    params: &[(&str, String)],
) -> Result<Envelope, Error> {
    let key = std::env::var("ELECTRICITY_MAPS_API_KEY")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .ok_or(Error::NotConfigured)?;
    let mut header = HeaderValue::from_str(key.trim())
        .map_err(|_| Error::Unavailable("API key format is invalid.".into()))?;
    header.set_sensitive(true);
    let response = client
        .get(format!("{BASE}/{route}"))
        .query(&COMMON)
        .query(&params)
        .header("auth-token", header)
        .header("Accept", "application/json")
        .send()
        .await
        .map_err(|_| Error::Unavailable("Connection failed or timed out.".into()))?;
    if !response.status().is_success() {
        let status = response.status();
        let message = match status {
            StatusCode::UNAUTHORIZED | StatusCode::FORBIDDEN => {
                "API credentials or academic access were rejected.".into()
            }
            StatusCode::NOT_FOUND => {
                "The requested Turkish data or forecast is not available for this API subscription."
                    .into()
            }
            StatusCode::TOO_MANY_REQUESTS => "Provider rate limit reached; try later.".into(),
            _ => format!("Provider returned HTTP {}.", status.as_u16()),
        };
        // Do not echo server bodies, request headers, or credentials in error messages.
        return Err(Error::Unavailable(message));
    }
    response
        .json()
        .await
        .map_err(|_| Error::Unavailable("Unexpected provider response.".into()))
}

fn normalize(
    envelope: Envelope,
    start: DateTime<Utc>,
    forecast: bool,
    retrieved: DateTime<Utc>,
) -> Result<Profile, Error> {
    if envelope.zone != TR
        || envelope.unit != TR_UNIT
        || !envelope.flow_traced
        || envelope.emission_factor_type != "direct"
        || envelope.temporal_granularity != "hourly"
        || envelope.resampling_method != "NONE"
    {
        return Err(Error::Unavailable("Provider metadata does not match the requested Turkish hourly direct consumption profile.".into()));
    }
    if start.minute() != 0 || start.second() != 0 || start.nanosecond() != 0 {
        return Err(Error::Invalid("Expected a whole-hour UTC start.".into()));
    }
    let mut values = BTreeMap::new();
    for d in envelope.data {
        if d.datetime < start || d.datetime >= start + Duration::hours(24) {
            continue;
        }
        let v = d
            .value
            .filter(|v| v.is_finite() && (0.0..=5000.0).contains(v))
            .ok_or_else(|| Error::Unavailable("Missing or invalid hourly intensity.".into()))?;
        if d.datetime.minute() != 0
            || d.datetime.second() != 0
            || d.datetime.nanosecond() != 0
            || values.insert(d.datetime, v.round() as u32).is_some()
        {
            return Err(Error::Unavailable(
                "Duplicate or misaligned provider hour.".into(),
            ));
        }
    }
    if values.len() != 24 {
        return Err(Error::Unavailable(format!(
            "Expected 24 complete hourly values; received {}.",
            values.len()
        )));
    }
    let mut intensities = Vec::with_capacity(48);
    for i in 0..24 {
        let v = values
            .get(&(start + Duration::hours(i)))
            .ok_or_else(|| Error::Unavailable("Missing provider hour.".into()))?;
        intensities.extend([*v, *v]);
    }
    Ok(Profile {
        region: TR.into(),
        unit: TR_UNIT.into(),
        data_resolution_minutes: 60,
        label: if forecast {
            "Türkiye · upcoming 24 hours · provider forecast".into()
        } else {
            format!("{} · Türkiye historical estimate", start.format("%Y-%m-%d"))
        },
        start_utc: start.to_rfc3339(),
        kind: if forecast {
            "forecast"
        } else {
            "historical_actual_estimate"
        }
        .into(),
        source: SOURCE.into(),
        intensities,
        retrieved_at: Some(retrieved.to_rfc3339()),
    })
}

pub async fn historical(client: &Client, day: NaiveDate) -> Result<Profile, Error> {
    if day >= Utc::now().date_naive() {
        return Err(Error::Invalid(
            "Select a completed UTC day before today.".into(),
        ));
    }
    let start = day
        .and_hms_opt(0, 0, 0)
        .ok_or_else(|| Error::Invalid("Invalid UTC day.".into()))?
        .and_utc();
    // V5 range is inclusive: 00:00 through 23:00, not next day's midnight.
    let params = [
        ("start", start.to_rfc3339()),
        ("end", (start + Duration::hours(23)).to_rfc3339()),
    ];
    let result = request(client, "actuals/range", &params).await?;
    normalize(result, start, false, Utc::now())
}

fn next_hour(now: DateTime<Utc>) -> DateTime<Utc> {
    now.with_minute(0)
        .unwrap()
        .with_second(0)
        .unwrap()
        .with_nanosecond(0)
        .unwrap()
        + Duration::hours(1)
}

pub async fn forecast(client: &Client) -> Result<Profile, Error> {
    let result = request(client, "forecasts/latest", &[("horizonHours", "24".into())]).await?;
    let now = Utc::now();
    // Use the shorter forecast if it includes the entire future window.
    // Only a short horizon warrants trying the 48-hour endpoint; authentication and data
    // validity failures are returned without retries or cross-region substitution.
    match normalize(result, next_hour(now), true, now) {
        Err(Error::Unavailable(ref message))
            if message.starts_with("Expected 24 complete hourly values") =>
        {
            let extended =
                request(client, "forecasts/latest", &[("horizonHours", "48".into())]).await?;
            let received = Utc::now();
            normalize(extended, next_hour(received), true, received)
        }
        outcome => outcome,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn fixture(start: DateTime<Utc>) -> Envelope {
        // Synthetic test fixture. Not Turkish observations.
        Envelope {
            zone: TR.into(),
            unit: TR_UNIT.into(),
            flow_traced: true,
            emission_factor_type: "direct".into(),
            temporal_granularity: "hourly".into(),
            resampling_method: "NONE".into(),
            data: (0..24)
                .map(|i| Datum {
                    value: Some(250.2 + i as f64),
                    datetime: start + Duration::hours(i),
                })
                .collect(),
        }
    }
    fn start() -> DateTime<Utc> {
        "2026-11-01T00:00:00Z".parse().unwrap()
    }
    #[test]
    fn hourly_data_preserved_and_labeled() {
        let p = normalize(fixture(start()), start(), false, start()).unwrap();
        assert_eq!(
            (
                p.region.as_str(),
                p.unit.as_str(),
                p.data_resolution_minutes
            ),
            (TR, TR_UNIT, 60)
        );
        assert_eq!(p.intensities.len(), 48);
        assert_eq!(&p.intensities[..4], &[250, 250, 251, 251]);
        assert_eq!(&p.intensities[46..], &[273, 273]);
        assert_eq!(p.start_utc, "2026-11-01T00:00:00+00:00");
    }
    #[test]
    fn rejects_wrong_zone_unit_method_and_resolution() {
        let mut e = fixture(start());
        e.zone = "GB".into();
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.unit = "W".into();
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.flow_traced = false;
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.emission_factor_type = "lifecycle".into();
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.temporal_granularity = "30_minutes".into();
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.resampling_method = "FFILL".into();
        assert!(normalize(e, start(), false, start()).is_err());
    }
    #[test]
    fn rejects_missing_null_duplicate_negative_and_misaligned() {
        let mut e = fixture(start());
        e.data.pop();
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.data[0].value = None;
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.data[1].datetime = e.data[0].datetime;
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.data[0].value = Some(-1.);
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.data[0].value = Some(5000.01);
        assert!(normalize(e, start(), false, start()).is_err());
        let mut e = fixture(start());
        e.data[0].datetime += Duration::minutes(30);
        assert!(normalize(e, start(), false, start()).is_err());
    }
    #[test]
    fn forecast_starts_next_hour_and_ignores_old_extra_hours() {
        let now = start() + Duration::minutes(42);
        let next = start() + Duration::hours(1);
        assert_eq!(next_hour(now), next);
        let mut e = fixture(next);
        e.data.insert(
            0,
            Datum {
                value: Some(10.),
                datetime: start(),
            },
        );
        e.data.push(Datum {
            value: Some(12.),
            datetime: next + Duration::hours(24),
        });
        let p = normalize(e, next, true, now).unwrap();
        assert_eq!(p.kind, "forecast");
        assert_eq!(p.intensities[0], 250);
        assert_eq!(p.start_utc, "2026-11-01T01:00:00+00:00");
    }
    #[test]
    fn parses_documented_v5_response() {
        let e: Envelope=serde_json::from_value(serde_json::json!({
            "zone":"TR","unit":"gCO₂eq/kWh","flowTraced":true,"emissionFactorType":"direct",
            "temporalGranularity":"hourly","resamplingMethod":"NONE",
            "data":[{"value":129.88,"datetime":"2026-11-30T08:00:00.000Z","updatedAt":"2026-11-30T08:06:38.620Z","source":"Electricity Maps","isResampled":false}]
        })).unwrap();
        assert_eq!(e.data[0].value, Some(129.88));
    }
}
