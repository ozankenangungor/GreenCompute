# Carbon data provenance

Source: National Energy System Operator (NESO) Carbon Intensity API, Great Britain national data. License: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). API documentation: https://api.carbonintensity.org.uk/ and https://carbonintensity.org.uk/.

Raw response requested on 21 December 2026 UTC:
https://api.carbonintensity.org.uk/intensity/2026-11-01T00:30Z/2026-12-01T00:00Z

The API interval convention was checked against the returned timestamps. The unmodified JSON contains exactly 1,440 consecutive, non-null actual estimates, beginning 2026-11-01T00:00Z and ending 2026-12-01T00:00Z (exclusive). Units: gCO2/kWh. Historical “actual” means NESO's estimate derived from metered generation, not a direct emission measurement. Raw values have not been modified. The application groups rows by UTC day and validates every slot. Forecast fields are retained but are not used as prospective forecasts in this experiment.

SHA-256: 07f98ecadc72ce7aa27cce8182f1342482b29471042a87ce95b2d66fd83c5bc7
