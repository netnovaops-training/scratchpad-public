"""Reference observation sources -> rows for weather_reference (SI units, UTC).

  ghcnd           NOAA NCEI daily summaries (GHCN-Daily): ASOS/COOP/CoCoRaHS stations, daily
  iem_asos        ASOS/METAR hourly reports of airport stations (NOAA data, served by Iowa Environmental Mesonet)
  openmeteo       Open-Meteo archive (reanalysis at a point), hourly and daily
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

from common import CLOUD_PCT, UTC, f_to_c, naive_utc, num, station_pressure

NCEI = "https://www.ncei.noaa.gov/access/services/data/v1"
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
OM_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
KT = 0.514444
MILE_M = 1609.344

GHCND_TYPES = "TMAX,TMIN,TAVG,TOBS,PRCP,SNOW,SNWD,AWND,WSFG,WSF2,WSF5,WDF2,WDF5,WT01,WT02,WT03,WT04,WT05,WT06,WT08,WT09,WT11,WT13,WT16,WT17,WT18"
GHCND_NUM = {"TMAX": "temp_max_c", "TMIN": "temp_min_c", "TAVG": "temp_avg_c", "TOBS": "temp_obs_c",
             "PRCP": "precip_mm", "SNOW": "snowfall_mm", "SNWD": "snow_depth_mm", "AWND": "wind_avg_ms",
             "WSFG": "wind_gust_ms", "WSF5": "wind_peak_ms"}
GHCND_EVENTS = {"WT01": "fog", "WT02": "heavy_fog", "WT03": "thunder", "WT04": "ice_pellets", "WT05": "hail",
                "WT06": "glaze", "WT08": "haze", "WT09": "blowing_snow", "WT11": "high_wind", "WT13": "mist",
                "WT16": "rain", "WT17": "freezing_rain", "WT18": "snow"}


# ---- GHCN-Daily ------------------------------------------------------------------------

def ghcnd_url(ghcnd_id: str, start: date, end: date) -> str:
    return NCEI + "?" + urlencode({"dataset": "daily-summaries", "stations": ghcnd_id, "startDate": start.isoformat(),
                                    "endDate": end.isoformat(), "dataTypes": GHCND_TYPES, "format": "json",
                                    "units": "metric", "includeAttributes": "false"})


def fetch_ghcnd(client, ghcnd_id: str, start: date, end: date) -> list:
    data = client.get_json(ghcnd_url(ghcnd_id, start, end), allow_empty=True)
    return data if isinstance(data, list) else []


def ghcnd_rows(records: list, station_id: str) -> list:
    rows = []
    for rec in sorted(records, key=lambda r: str(r.get("DATE", ""))):
        try:
            day = date.fromisoformat(str(rec["DATE"])[:10])
        except (KeyError, ValueError):
            continue
        row = {"station_id": station_id, "source": "ghcnd", "obs_date": day}
        for key, col in GHCND_NUM.items():
            v = num(rec.get(key))
            if v is not None:
                row[col] = v
        wdir = num(rec.get("WDF2")) if num(rec.get("WDF2")) is not None else num(rec.get("WDF5"))
        if wdir is not None:
            row["wind_dir_deg"] = wdir
        if "temp_avg_c" not in row and "temp_max_c" in row and "temp_min_c" in row:
            row["temp_avg_c"] = round((row["temp_max_c"] + row["temp_min_c"]) / 2, 2)
        ev = [name for key, name in GHCND_EVENTS.items() if str(rec.get(key, "")).strip() == "1"]
        if ev:
            row["events"] = ",".join(ev)
        if len(row) > 3:
            rows.append(row)
    return rows


# ---- IEM ASOS hourly -------------------------------------------------------------------

IEM_FIELDS = ["tmpf", "dwpf", "relh", "drct", "sknt", "gust", "p01i", "alti", "mslp", "vsby",
              "skyc1", "skyc2", "skyc3", "feel", "snowdepth"]


def iem_url(iem_id: str, start: date, end: date) -> str:
    """Routine hourly reports (report_type=3) from start 00:00Z up to end 24:00Z."""
    q = [("station", iem_id)] + [("data", f) for f in IEM_FIELDS]
    q += [("sts", f"{start.isoformat()}T00:00Z"), ("ets", f"{(end + timedelta(days=1)).isoformat()}T00:00Z"),
          ("tz", "Etc/UTC"), ("format", "onlycomma"), ("missing", "empty"), ("trace", "T"),
          ("direct", "no"), ("report_type", "3")]
    return IEM + "?" + urlencode(q)


def fetch_iem(client, iem_id: str, start: date, end: date) -> list:
    """Fetch as CSV text rows. (The client returns JSON only, so this uses its transport directly.)"""
    return client.get_text(iem_url(iem_id, start, end), accept="text/csv")


def iem_rows(csv_text: str, station_id: str, elevation_m: float) -> list:
    out: dict = {}
    for rec in csv.DictReader(io.StringIO(csv_text)):
        try:
            t = datetime.strptime(rec["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=UTC)
        except (KeyError, ValueError):
            continue
        hour = (t + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
        dist = abs((t - hour).total_seconds())
        if hour in out and out[hour][0] <= dist:
            continue
        temp_c = f_to_c(num(rec.get("tmpf")))
        slp = num(rec.get("mslp"))
        if slp is None and num(rec.get("alti")) is not None:
            slp = num(rec["alti"]) * 33.8639
        p = (rec.get("p01i") or "").strip()
        precip = 0.0 if p == "T" else (num(p) * 25.4 if num(p) is not None else None)
        sky = [CLOUD_PCT[c.strip()] for c in (rec.get("skyc1"), rec.get("skyc2"), rec.get("skyc3"))
               if c and c.strip() in CLOUD_PCT]
        sd = num(rec.get("snowdepth"))
        vals = {
            "temperature_c": temp_c, "dew_point_c": f_to_c(num(rec.get("dwpf"))), "humidity_pct": num(rec.get("relh")),
            "feels_like_c": f_to_c(num(rec.get("feel"))),
            "wind_speed_ms": None if num(rec.get("sknt")) is None else num(rec["sknt"]) * KT,
            "wind_gust_ms": None if num(rec.get("gust")) is None else num(rec["gust"]) * KT,
            "wind_dir_deg": num(rec.get("drct")),
            "sea_level_pressure_hpa": slp,
            "pressure_hpa": None if slp is None else station_pressure(slp, elevation_m, temp_c),
            "precip_mm": precip, "snow_depth_mm": None if sd is None else sd * 25.4,
            "cloud_cover_pct": float(max(sky)) if sky else None,
            "visibility_m": None if num(rec.get("vsby")) is None else num(rec["vsby"]) * MILE_M,
        }
        row = {"station_id": station_id, "source": "iem_asos", "obs_time": naive_utc(hour)}
        row.update({k: round(v, 3) for k, v in vals.items() if v is not None})
        if len(row) > 3:
            out[hour] = (dist, row)
    return [r for _, r in (out[h] for h in sorted(out))]


# ---- Open-Meteo archive ------------------------------------------------------------------

OM_HOURLY = {"temperature_2m": "temperature_c", "relative_humidity_2m": "humidity_pct", "dew_point_2m": "dew_point_c",
             "apparent_temperature": "feels_like_c", "precipitation": "precip_mm", "snowfall": "snowfall_mm",
             "snow_depth": "snow_depth_mm", "surface_pressure": "pressure_hpa", "pressure_msl": "sea_level_pressure_hpa",
             "cloud_cover": "cloud_cover_pct", "wind_speed_10m": "wind_speed_ms", "wind_gusts_10m": "wind_gust_ms",
             "wind_direction_10m": "wind_dir_deg", "visibility": "visibility_m",
             "soil_temperature_0_to_7cm": "soil_temp_c", "soil_moisture_0_to_7cm": "soil_moisture"}
OM_SCALE = {"snowfall": 10.0, "snow_depth": 1000.0}          # cm -> mm, m -> mm
OM_DAILY = {"temperature_2m_max": "temp_max_c", "temperature_2m_min": "temp_min_c", "precipitation_sum": "precip_mm",
            "snowfall_sum": "snowfall_mm", "wind_speed_10m_max": "wind_peak_ms", "wind_gusts_10m_max": "wind_gust_ms",
            "wind_direction_10m_dominant": "wind_dir_deg"}


def om_url(lat: float, lon: float, start: date, end: date, hourly: bool) -> str:
    q = {"latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}", "start_date": start.isoformat(),
         "end_date": end.isoformat(), "wind_speed_unit": "ms", "timezone": "UTC"}
    if hourly:
        q["hourly"] = ",".join(OM_HOURLY)
    else:
        q["daily"] = ",".join(OM_DAILY)
    return OM_ARCHIVE + "?" + urlencode(q)


def fetch_om(client, lat, lon, start, end, hourly: bool) -> dict:
    data = client.get_json(om_url(lat, lon, start, end, hourly))
    return data if isinstance(data, dict) else {}


def om_hourly_rows(data: dict, station_id: str) -> list:
    h = data.get("hourly") or {}
    rows = []
    for i, t in enumerate(h.get("time") or []):
        row = {"station_id": station_id, "source": "openmeteo_archive",
               "obs_time": datetime.fromisoformat(t)}
        for api, col in OM_HOURLY.items():
            arr = h.get(api)
            v = arr[i] if arr and i < len(arr) else None
            if v is not None:
                row[col] = round(float(v) * OM_SCALE.get(api, 1.0), 3)
        if len(row) > 3:
            rows.append(row)
    return rows


def om_daily_rows(data: dict, station_id: str) -> list:
    d = data.get("daily") or {}
    rows = []
    for i, t in enumerate(d.get("time") or []):
        row = {"station_id": station_id, "source": "openmeteo_archive", "obs_date": date.fromisoformat(t)}
        for api, col in OM_DAILY.items():
            arr = d.get(api)
            v = arr[i] if arr and i < len(arr) else None
            if v is not None:
                row[col] = round(float(v) * (10.0 if api == "snowfall_sum" else 1.0), 3)
        if len(row) > 3:
            rows.append(row)
    return rows
