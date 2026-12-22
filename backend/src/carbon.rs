use crate::scheduler::SLOTS;
use chrono::{DateTime, Duration, Timelike, Utc};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

pub const HISTORICAL_URL: &str =
    "https://api.carbonintensity.org.uk/intensity/2026-11-01T00:30Z/2026-12-01T00:00Z";
pub const SOURCE: &str = "NESO Carbon Intensity API, Great Britain national, CC BY 4.0";
const RAW: &str = include_str!("../../data/historical/neso-gb-2026-11.json");

pub const GB: &str = "GB";
pub const TR: &str = "TR";
pub const GB_UNIT: &str = "gCO₂/kWh";
pub const TR_UNIT: &str = "gCO₂eq/kWh";
fn default_region() -> String {
    GB.into()
}
fn default_unit() -> String {
    GB_UNIT.into()
}
fn default_resolution() -> u32 {
    30
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Profile {
    #[serde(default = "default_region")]
    pub region: String,
    #[serde(default = "default_unit")]
    pub unit: String,
    #[serde(default = "default_resolution")]
    pub data_resolution_minutes: u32,
    pub label: String,
    pub start_utc: String,
    pub kind: String,
    pub source: String,
    pub intensities: Vec<u32>,
    pub retrieved_at: Option<String>,
}
#[derive(Deserialize)]
struct Envelope {
    data: Vec<Record>,
}
#[derive(Deserialize)]
struct Record {
    from: String,
    to: String,
    intensity: Intensity,
}
#[derive(Deserialize)]
struct Intensity {
    forecast: Option<u32>,
    actual: Option<u32>,
}

fn parse(s: &str) -> Result<DateTime<Utc>, String> {
    // API uses minute precision UTC timestamps.
    let full = if s.len() == 17 && s.ends_with('Z') {
        format!("{}:00Z", &s[..16])
    } else {
        s.into()
    };
    DateTime::parse_from_rfc3339(&full)
        .map(|d| d.with_timezone(&Utc))
        .map_err(|e| e.to_string())
}

pub fn historical() -> Result<Vec<Profile>, String> {
    let envelope: Envelope = serde_json::from_str(RAW).map_err(|e| e.to_string())?;
    let mut groups = BTreeMap::<String, Vec<Record>>::new();
    for r in envelope.data {
        groups
            .entry(parse(&r.from)?.format("%Y-%m-%d").to_string())
            .or_default()
            .push(r);
    }
    let expected = parse("2026-11-01T00:00Z")?;
    if groups.len() != 30 {
        return Err("Expected 30 complete days.".into());
    }
    groups
        .into_iter()
        .enumerate()
        .map(|(idx, (day, records))| {
            let start = parse(&format!("{day}T00:00Z"))?;
            if start != expected + Duration::days(idx as i64) {
                return Err("Missing historical day.".into());
            }
            profile_from_records(
                records,
                start,
                false,
                format!("{day} · historical actual estimate"),
                None,
            )
        })
        .collect()
}

fn profile_from_records(
    records: Vec<Record>,
    start: DateTime<Utc>,
    forecast: bool,
    label: String,
    retrieved_at: Option<String>,
) -> Result<Profile, String> {
    let mut values = BTreeMap::new();
    for r in records {
        let from = parse(&r.from)?;
        let to = parse(&r.to)?;
        if from < start || from >= start + Duration::hours(24) {
            continue;
        }
        if to - from != Duration::minutes(30) {
            return Err("Unexpected slot duration.".into());
        }
        let v = if forecast {
            r.intensity.forecast
        } else {
            r.intensity.actual
        }
        .ok_or("Missing intensity value")?;
        if v > 5000 || values.insert(from, v).is_some() {
            return Err("Invalid or duplicate carbon slot.".into());
        }
    }
    if values.len() != SLOTS {
        return Err(format!("Expected 48 slots, received {}.", values.len()));
    }
    let intensities = (0..SLOTS)
        .map(|i| {
            values
                .get(&(start + Duration::minutes(30 * i as i64)))
                .copied()
                .ok_or("Missing or misaligned slot".into())
        })
        .collect::<Result<Vec<u32>, String>>()?;
    Ok(Profile {
        region: GB.into(),
        unit: GB_UNIT.into(),
        data_resolution_minutes: 30,
        label,
        start_utc: start.to_rfc3339(),
        kind: if forecast {
            "forecast"
        } else {
            "historical_actual_estimate"
        }
        .into(),
        source: SOURCE.into(),
        intensities,
        retrieved_at,
    })
}

pub async fn forecast(client: &reqwest::Client) -> Result<Profile, String> {
    let now = Utc::now();
    // Next half-hour boundary; never plan a past slot.
    let floor = now
        .with_minute((now.minute() / 30) * 30)
        .and_then(|d| d.with_second(0))
        .and_then(|d| d.with_nanosecond(0))
        .ok_or("Invalid clock")?;
    let start = floor + Duration::minutes(30);
    let from = (start + Duration::minutes(30)).format("%Y-%m-%dT%H:%MZ");
    let to = (start + Duration::hours(24)).format("%Y-%m-%dT%H:%MZ");
    let url = format!("https://api.carbonintensity.org.uk/intensity/{from}/{to}");
    let envelope = client
        .get(url)
        .header("Accept", "application/json")
        .send()
        .await
        .map_err(|e| e.to_string())?
        .error_for_status()
        .map_err(|e| e.to_string())?
        .json::<Envelope>()
        .await
        .map_err(|e| e.to_string())?;
    profile_from_records(
        envelope.data,
        start,
        true,
        "Upcoming 24 hours · forecast".into(),
        Some(Utc::now().to_rfc3339()),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    fn day() -> Vec<Record> {
        serde_json::from_str::<Envelope>(RAW)
            .unwrap()
            .data
            .into_iter()
            .take(48)
            .collect()
    }
    #[test]
    fn forecast_parser_complete() {
        let s = parse("2026-11-01T00:00Z").unwrap();
        let p = profile_from_records(
            day(),
            s,
            true,
            "fixture forecast".into(),
            Some("fixture".into()),
        )
        .unwrap();
        assert_eq!(p.kind, "forecast");
        assert_eq!(p.intensities.len(), 48);
        assert_eq!(p.intensities[0], 197);
    }
    #[test]
    fn forecast_parser_rejects_missing() {
        let s = parse("2026-11-01T00:00Z").unwrap();
        let mut records = day();
        records.pop();
        assert!(profile_from_records(records, s, true, "fixture".into(), None).is_err());
    }
    #[test]
    fn forecast_parser_rejects_null() {
        let s = parse("2026-11-01T00:00Z").unwrap();
        let mut records = day();
        records[0].intensity.forecast = None;
        assert!(profile_from_records(records, s, true, "fixture".into(), None).is_err());
    }
}
