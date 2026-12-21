"""Table definitions the code relies on (a test compares them with the real databases)."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SQL_DIR = HERE / "sql"

OBS_HOURLY_COLS = ["temperature_c", "dew_point_c", "humidity_pct", "feels_like_c", "wind_speed_ms", "wind_gust_ms",
                   "wind_dir_deg", "pressure_hpa", "sea_level_pressure_hpa", "precip_mm", "snowfall_mm",
                   "snow_depth_mm", "cloud_cover_pct", "visibility_m", "uv_index", "soil_temp_c", "soil_moisture"]
OBS_DAILY_COLS = ["temp_max_c", "temp_min_c", "temp_avg_c", "temp_obs_c", "precip_mm", "snowfall_mm",
                  "snow_depth_mm", "wind_avg_ms", "wind_gust_ms", "wind_peak_ms", "wind_dir_deg", "events"]
STATION_COLS = ["name", "lat", "lon", "elevation_m", "ghcnd_id", "iem_id", "distance_km", "role"]

HOURLY_KEY = ("station_id", "source", "obs_time")
DAILY_KEY = ("station_id", "source", "obs_date")
FORECAST_KEY = ("source", "model", "location", "variable", "issue_time", "valid_time")
FORECAST_COLS = ["kind", "value", "unit", "lead_hours"]

# Forecast variables and what each is later compared with (obs_hourly column, divisor to the forecast unit).
VARIABLES = {
    "temperature_c": "temperature_c", "dew_point_c": "dew_point_c", "humidity_pct": "humidity_pct",
    "wind_speed_ms": "wind_speed_ms", "wind_gust_ms": "wind_gust_ms", "wind_dir_deg": "wind_dir_deg",
    "cloud_cover_pct": "cloud_cover_pct", "pressure_hpa": "pressure_hpa",
    "precip_prob": "precip_mm", "precip_mm": "precip_mm", "snowfall_mm": "snowfall_mm",
}


def schema_sql(which: str) -> str:
    return (SQL_DIR / f"schema_{which}.sql").read_text(encoding="utf-8")


def ensure(db, which: str) -> None:
    """Create the tables if they are missing (CREATE TABLE IF NOT EXISTS: never alters or drops anything)."""
    db.run_script(schema_sql(which))
