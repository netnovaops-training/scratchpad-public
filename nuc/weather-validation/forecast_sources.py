"""Forecast sources -> rows for forecast_log.forecast (SI units, UTC).

  nws          api.weather.gov raw gridpoint forecast (hourly-expanded): issue time = its updateTime
  open-meteo   api.open-meteo.com, several models in one request: issue time = the hour it was fetched
  jason_model  rows imported from a JSON file (the slot for Jason's own model)
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import schema
from common import UTC, hour_floor, naive_utc

NWS_API = "https://api.weather.gov"
OM_FORECAST = "https://api.open-meteo.com/v1/forecast"

# NWS gridpoint property -> (our variable, kind, is_amount_over_period)
NWS_VARS = {
    "temperature": ("temperature_c", "value", False), "dewpoint": ("dew_point_c", "value", False),
    "relativeHumidity": ("humidity_pct", "value", False), "windSpeed": ("wind_speed_ms", "value", False),
    "windGust": ("wind_gust_ms", "value", False), "windDirection": ("wind_dir_deg", "value", False),
    "skyCover": ("cloud_cover_pct", "value", False), "probabilityOfPrecipitation": ("precip_prob", "probability", False),
    "quantitativePrecipitation": ("precip_mm", "value", True), "snowfallAmount": ("snowfall_mm", "value", True),
}
UNITS = {"temperature_c": "degC", "dew_point_c": "degC", "humidity_pct": "pct", "wind_speed_ms": "m/s",
         "wind_gust_ms": "m/s", "wind_dir_deg": "deg", "cloud_cover_pct": "pct", "precip_prob": "fraction",
         "precip_mm": "mm", "snowfall_mm": "mm", "pressure_hpa": "hPa"}
# Open-Meteo hourly variable -> (our variable, kind, multiplier)
OM_VARS = {
    "temperature_2m": ("temperature_c", "value", 1.0), "relative_humidity_2m": ("humidity_pct", "value", 1.0),
    "dew_point_2m": ("dew_point_c", "value", 1.0), "precipitation": ("precip_mm", "value", 1.0),
    "precipitation_probability": ("precip_prob", "probability", 0.01), "snowfall": ("snowfall_mm", "value", 10.0),
    "wind_speed_10m": ("wind_speed_ms", "value", 1.0), "wind_gusts_10m": ("wind_gust_ms", "value", 1.0),
    "wind_direction_10m": ("wind_dir_deg", "value", 1.0), "surface_pressure": ("pressure_hpa", "value", 1.0),
    "cloud_cover": ("cloud_cover_pct", "value", 1.0),
}
_DUR = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?)?$")


def parse_dt(s: str) -> datetime:
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(UTC)


def lead_hours(valid: datetime, issue: datetime) -> int:
    return max(0, int((valid - issue).total_seconds() // 3600))


def _row(source, model, location, variable, issue, valid, kind, value) -> dict:
    return {"source": source, "model": model, "location": location, "variable": variable,
            "issue_time": naive_utc(issue), "valid_time": naive_utc(valid), "kind": kind,
            "value": round(float(value), 4), "unit": UNITS[variable], "lead_hours": lead_hours(valid, issue)}


# ---- NWS ---------------------------------------------------------------------------------

def nws_points_url(lat: float, lon: float) -> str:
    return f"{NWS_API}/points/{lat:.4f},{lon:.4f}"


def nws_grid_url(points_json: dict) -> str:
    url = (points_json.get("properties") or {}).get("forecastGridData", "")
    if not url.startswith(NWS_API + "/gridpoints/"):
        raise ValueError("bad_points_answer")
    return url


def _to_ms(value: float, unit: str):
    if unit.endswith("km_h-1"):
        return value / 3.6
    if unit.endswith("m_s-1"):
        return value
    if unit.endswith("mi_h-1"):
        return value * 0.44704
    return None


def _to_c(value: float, unit: str):
    if unit.endswith("degC"):
        return value
    if unit.endswith("degF"):
        return (value - 32) * 5 / 9
    return None


def nws_rows(grid_json: dict, location: str, horizon_hours: int) -> tuple:
    """(issue_time, rows). Each series item covers `duration` hours; it is spread over those hours
    (amounts are divided between them, everything else repeated)."""
    p = grid_json.get("properties") or {}
    issue = parse_dt(p.get("updateTime") or p["generatedAt"])
    first = hour_floor(issue)
    last = issue + timedelta(hours=horizon_hours)
    rows = []
    for prop, (var, kind, amount) in NWS_VARS.items():
        series = p.get(prop) or {}
        unit = str(series.get("uom") or "")
        for item in series.get("values") or []:
            v = item.get("value")
            if v is None:
                continue
            try:
                start_s, dur_s = item["validTime"].split("/")
                start = parse_dt(start_s)
                m = _DUR.match(dur_s)
                hours = int(m.group(1) or 0) * 24 + int(m.group(2) or 0)
            except (KeyError, ValueError, AttributeError):
                continue
            if not m or hours < 1:
                continue
            v = float(v)
            if var in ("temperature_c", "dew_point_c"):
                v = _to_c(v, unit)
            elif var in ("wind_speed_ms", "wind_gust_ms"):
                v = _to_ms(v, unit)
            elif kind == "probability":
                v = v / 100.0
            elif amount:
                v = v / hours if unit.endswith("mm") else None
            if v is None:
                continue
            for h in range(hours):
                valid = start + timedelta(hours=h)
                if first <= valid < last:
                    rows.append(_row("nws", "gridpoint", location, var, issue, valid, kind, v))
    return issue, rows


# ---- Open-Meteo ----------------------------------------------------------------------------

def om_forecast_url(lat: float, lon: float, models: list, horizon_hours: int) -> str:
    return OM_FORECAST + "?" + urlencode({
        "latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}", "hourly": ",".join(OM_VARS),
        "models": ",".join(models), "wind_speed_unit": "ms", "timezone": "UTC", "forecast_hours": horizon_hours})


def om_rows(data: dict, location: str, models: list, issue: datetime, horizon_hours: int) -> list:
    h = data.get("hourly") or {}
    times = [parse_dt(t + "+00:00") for t in h.get("time") or []]
    rows = []
    for model in models:
        for api, (var, kind, mult) in OM_VARS.items():
            arr = h.get(f"{api}_{model}")
            if arr is None and len(models) == 1:
                arr = h.get(api)
            # Open-Meteo precipitation, snowfall and precipitation probability are for "the preceding hour";
            # our valid_time is the START of the hour a value covers, so those are moved back one hour.
            shift = timedelta(hours=1) if var in ("precip_mm", "precip_prob", "snowfall_mm") else timedelta(0)
            for t, v in zip(times, arr or []):
                valid = t - shift
                if v is None or valid < hour_floor(issue) or valid >= issue + timedelta(hours=horizon_hours):
                    continue
                rows.append(_row("open-meteo", model, location, var, issue, valid, kind, float(v) * mult))
    return rows


# ---- Jason's model ---------------------------------------------------------------------------

def model_rows(items: list, default_location: str) -> tuple:
    """Validate forecasts handed in as a list of dicts. Returns (rows, error_count).
    Needed keys: model, issue_time, valid_time, variable, value. Optional: location, kind (value|probability)."""
    rows, bad = [], 0
    for it in items:
        try:
            var = it["variable"]
            if var not in schema.VARIABLES:
                raise ValueError
            kind = it.get("kind") or ("probability" if var == "precip_prob" else "value")
            val = float(it["value"])
            if kind == "probability" and not (0.0 <= val <= 1.0):
                raise ValueError
            issue, valid = parse_dt(it["issue_time"]), hour_floor(parse_dt(it["valid_time"]))
            model = str(it["model"])[:40]
            if not model or valid < hour_floor(issue):
                raise ValueError
            rows.append(_row("jason_model", model, str(it.get("location") or default_location)[:32], var,
                             issue, valid, kind, val))
        except (KeyError, ValueError, TypeError):
            bad += 1
    return rows, bad


def load_model_file(path: str) -> list:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data["forecasts"] if isinstance(data, dict) else data
