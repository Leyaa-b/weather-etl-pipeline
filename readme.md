# Automated Weather ETL Pipeline

[![Daily Weather ETL](https://github.com/YOUR-USERNAME/weather-etl-pipeline/actions/workflows/daily-etl.yml/badge.svg)](https://github.com/YOUR-USERNAME/weather-etl-pipeline/actions/workflows/daily-etl.yml)

An end-to-end, idempotent data pipeline that ingests daily weather data from the [Open-Meteo API](https://open-meteo.com/), transforms and validates it using `pandas`, and loads it into a SQLite database. The pipeline runs automatically every day via **GitHub Actions** and includes a serverless **AWS Lambda + S3** handler ready for cloud deployment.

## Architecture & Workflow

```text
Open-Meteo REST API
        │
        ▼ (retries + exponential backoff)
  etl.py — Extract & Transform (pandas)
        │
        ▼ (nulls, duplicates, ranges, min/max checks)
  Data Quality Gate (fails fast on critical errors)
        │
        ├──► Live Scheduled Runner: GitHub Actions (daily @ 06:00 IST) → SQLite upsert + idempotency check
        └──► Cloud Production Design: AWS EventBridge → Lambda → S3 (raw/ JSON & clean/ partitioned CSV)
```

## What It Does

1. **Extract:** Calls the Open-Meteo API (no API key required) with retries and exponential backoff to handle transient network failures.
2. **Transform:** Builds a typed `pandas` DataFrame, deduplicates records, standardizes types, and derives average daily temperature plus an ingestion timestamp.
3. **Validate:** Runs automated data quality checks before loading:
   * Null or duplicate dates
   * Missing values
   * Logical anomalies (`min_temp > max_temp`)
   * Out-of-range temperatures & negative rainfall
   * Empty payload protection
4. **Load (Idempotent):** Executes an upsert into SQLite (`daily_weather`), guaranteeing that re-running the pipeline never produces duplicate rows.

## Repository Structure

| Path | Description |
| :--- | :--- |
| `etl.py` | Core extract, transform, validate, and SQLite load logic |
| `lambda_function.py` | AWS Lambda handler reusing `etl.py` to write partitioned data to S3 |
| `.github/workflows/daily-etl.yml` | Scheduled GitHub Actions workflow (runs daily at `00:30 UTC` / `06:00 IST`) |
| `requirements.txt` | Python dependencies |
| `screenshots/` | Execution logs and verification screenshots |

## Live Scheduled Execution (GitHub Actions)

This repository runs automatically every day at **06:00 IST** (`cron: '30 0 * * *'`) via GitHub Actions. Each run:

1. Installs dependencies on Python 3.12 with `pip` caching.
2. Executes `python etl.py` and prints the data quality report.
3. Executes a **second consecutive run** and asserts the row count remains `14` to verify idempotency.

![GitHub Actions ETL Run](screenshots/github-actions-success.png)

## Run Locally

```bash
git clone https://github.com/YOUR-USERNAME/weather-etl-pipeline.git
cd weather-etl-pipeline

python -m venv venv
venv\Scripts\activate      # Windows (use `source venv/bin/activate` on macOS/Linux)

pip install -r requirements.txt
python etl.py
```

Verify the loaded data and idempotency:

```bash
python etl.py
python -c "import sqlite3; c=sqlite3.connect('weather.db'); print(c.execute('SELECT COUNT(*) FROM daily_weather').fetchone())"
```

Expected output: `(14,)` after both runs.

## AWS Serverless Deployment (`lambda_function.py`)

The repository includes a ready-to-deploy AWS handler designed for a serverless data lake layout:

* **Compute:** AWS Lambda (`Python 3.12`, 512 MB memory, 60s timeout) with the `AWSSDKPandas-Python312` managed layer
* **Storage:** Amazon S3 partitioned zones:
  * Raw zone: `raw/<date>/weather.json`
  * Clean zone: `clean/dt=<date>/weather.csv`
* **Orchestration:** Amazon EventBridge schedule rule (`cron(30 0 * * ? *)`, daily at 06:00 IST)
* **Security:** Least-privilege IAM execution role granting `s3:PutObject` scoped strictly to the target bucket ARN:
  ```json
  {
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Action": ["s3:PutObject"],
      "Resource": "arn:aws:s3:::YOUR-BUCKET-NAME/*"
    }]
  }
  ```
* **Environment Variable:** `BUCKET=<your-bucket-name>`
* **Observability:** Amazon CloudWatch Logs capturing row counts and data quality metrics

## Skills Demonstrated

`Python` · `pandas` · `SQL (SQLite)` · `REST API Ingestion` · `Data Quality Validation` · `Idempotent ETL` · `GitHub Actions (CI/CD & Scheduling)` · `AWS Lambda` · `Amazon S3` · `EventBridge` · `IAM Least Privilege` · `CloudWatch`

## Future Enhancements

* Add unit tests with `pytest` and run them in GitHub Actions before the ETL step
* Containerize the pipeline with Docker
* Catalog the S3 `clean/` prefix with an AWS Glue Crawler and query with Amazon Athena
* Connect a Power BI or Tableau dashboard to track weather trends