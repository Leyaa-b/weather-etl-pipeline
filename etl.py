"""Weather ETL: pull daily weather from the free Open-Meteo API, clean and validate it
with pandas, and load it into SQLite. No API key needed."""
import json
import sqlite3
import time
import urllib.request
from datetime import datetime, timezone

import pandas as pd

API_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=8.5241&longitude=76.9366"  # Thiruvananthapuram
    "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
    "&timezone=Asia%2FKolkata&past_days=7&forecast_days=7"
)


def fetch(url: str = API_URL, retries: int = 3, backoff: int = 2) -> dict:
    """GET the API with simple retry and exponential backoff."""
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # network error, timeout, bad JSON
            if attempt == retries:
                raise
            print(f"Attempt {attempt} failed ({exc}); retrying...")
            time.sleep(backoff ** attempt)


def clean(raw: dict) -> pd.DataFrame:
    """Turn the API response into a clean, typed DataFrame."""
    daily = raw["daily"]
    df = pd.DataFrame(
        {
            "date": daily["time"],
            "temp_max_c": daily["temperature_2m_max"],
            "temp_min_c": daily["temperature_2m_min"],
            "rain_mm": daily["precipitation_sum"],
        }
    )
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["temp_max_c", "temp_min_c", "rain_mm"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["date"]).drop_duplicates(subset=["date"], keep="last")
    df["temp_avg_c"] = ((df["temp_max_c"] + df["temp_min_c"]) / 2).round(1)
    df["ingested_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return df.reset_index(drop=True)


def validate(df: pd.DataFrame) -> dict:
    """Data quality checks. Raises ValueError if a critical check fails."""
    report = {
        "rows": len(df),
        "null_dates": int(df["date"].isna().sum()),
        "duplicate_dates": int(df["date"].duplicated().sum()),
        "missing_values": int(df[["temp_max_c", "temp_min_c", "rain_mm"]].isna().sum().sum()),
        "min_gt_max": int((df["temp_min_c"] > df["temp_max_c"]).sum()),
        "temp_out_of_range": int(((df["temp_max_c"] > 60) | (df["temp_min_c"] < -20)).sum()),
        "negative_rain": int((df["rain_mm"] < 0).sum()),
    }
    critical = ["null_dates", "duplicate_dates", "min_gt_max", "temp_out_of_range", "negative_rain"]
    failed = {k: report[k] for k in critical if report[k] > 0}
    if report["rows"] == 0:
        failed["rows"] = 0
    if failed:
        raise ValueError(f"Data quality checks failed: {failed}")
    return report


def load_sqlite(df: pd.DataFrame, db_path: str = "weather.db") -> int:
    """Idempotent load: re-running updates existing dates instead of duplicating them."""
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS daily_weather (
                   date TEXT PRIMARY KEY,
                   temp_max_c REAL, temp_min_c REAL, rain_mm REAL,
                   temp_avg_c REAL, ingested_at TEXT)"""
        )
        rows = [
            (r.date, r.temp_max_c, r.temp_min_c, r.rain_mm, r.temp_avg_c, r.ingested_at)
            for r in df.itertuples(index=False)
        ]
        conn.executemany(
            """INSERT INTO daily_weather VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(date) DO UPDATE SET
                 temp_max_c=excluded.temp_max_c, temp_min_c=excluded.temp_min_c,
                 rain_mm=excluded.rain_mm, temp_avg_c=excluded.temp_avg_c,
                 ingested_at=excluded.ingested_at""",
            rows,
        )
        return len(rows)


def run(db_path: str = "weather.db") -> dict:
    raw = fetch()
    df = clean(raw)
    report = validate(df)
    loaded = load_sqlite(df, db_path)
    print(f"Loaded {loaded} rows. Quality report: {report}")
    return report


if __name__ == "__main__":
    run()
