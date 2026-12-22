# Automated Weather ETL Pipeline

[![Daily Weather ETL](https://github.com/Leyaa-b/weather-etl-pipeline/actions/workflows/daily-etl.yml/badge.svg)](https://github.com/Leyaa-b/weather-etl-pipeline/actions/workflows/daily-etl.yml)

An end-to-end, idempotent data pipeline that ingests daily weather data from the [Open-Meteo API](https://open-meteo.com/), transforms and validates it with `pandas`, and loads it into a SQLite database. The pipeline runs automatically every day through **GitHub Actions**. The repository also includes an **AWS Lambda + S3** handler that reuses the same ETL code, designed for serverless deployment.

## Architecture and Workflow

```text
Open-Meteo REST API
        |
        v  (retries + exponential backoff)
  etl.py: Extract & Transform (pandas)
        |
        v  (nulls, duplicates, ranges, min/max checks)
  Data Quality Gate (fails fast on critical errors)
        |
        |--> Scheduled runner: GitHub Actions (daily at 06:00 IST) -> SQLite upsert + idempotency check
        |--> Cloud design: AWS EventBridge -> Lambda -> S3 (raw/ JSON and clean/ partitioned CSV)
```

## What It Does

1. **Extract:** calls the Open-Meteo API (no API key needed) with retries and exponential backoff to handle temporary network failures.
2. **Transform:** builds a typed `pandas` DataFrame, removes duplicate records, standardises data types, and derives the average daily temperature plus an ingestion timestamp.
3. **Validate:** runs automated data quality checks before loading:
   * Null or duplicate dates
   * Missing values
   * Logical anomalies (`min_temp > max_temp`)
   * Out-of-range temperatures and negative rainfall
   * Empty payload protection
4. **Load (idempotent):** upserts into SQLite (`daily_weather`), so re-running the pipeline never creates duplicate rows.

## Repository Structure

| Path | Description |
| :--- | :--- |
| `etl.py` | Core extract, transform, validate, and SQLite load logic |
| `lambda_function.py` | AWS Lambda handler that reuses `etl.py` and writes partitioned data to S3 |
| `.github/workflows/daily-etl.yml` | Scheduled GitHub Actions workflow (daily at `00:30 UTC` / `06:00 IST`) |
| `requirements.txt` | Python dependencies |
| `screenshots/` | Execution logs and verification screenshots |

## Scheduled Execution (GitHub Actions)

The workflow runs every day at **06:00 IST** (`cron: '30 0 * * *'`). Each run:

1. Installs dependencies on Python 3.12 with `pip` caching.
2. Runs `python etl.py` and prints the data quality report.
3. Runs `etl.py` a **second time** and asserts the row count stays at `14`, which verifies idempotency.

![GitHub Actions ETL Run](screenshots/github-actions-success.png)

> **Note:** GitHub Actions runners are temporary, so the SQLite file is created fresh on each run. The idempotency check proves that repeated loads do not duplicate data. See *Future Enhancements* for persisting history.

## Run Locally

```bash
git clone https://github.com/Leyaa-b/weather-etl-pipeline.git
cd weather-etl-pipeline

python -m venv venv
venv\Scripts\activate        # Windows (macOS/Linux: source venv/bin/activate)

pip install -r requirements.txt
python etl.py
```

Verify the loaded data and idempotency by running the pipeline twice and counting the rows:

```bash
python etl.py
python -c "import sqlite3; c = sqlite3.connect('weather.db'); print(c.execute('SELECT COUNT(*) FROM daily_weather').fetchone())"
```

Expected output: `(14,)` after both runs.

## AWS Serverless Design (`lambda_function.py`)

The Lambda handler is included as a deployment-ready design for a serverless data lake layout. The live scheduled run in this repository uses GitHub Actions and SQLite.

* **Compute:** AWS Lambda (Python 3.12, 512 MB memory, 60 s timeout) with the `AWSSDKPandas-Python312` managed layer
* **Storage:** Amazon S3 partitioned zones:
  * Raw zone: `raw/<date>/weather.json`
  * Clean zone: `clean/dt=<date>/weather.csv`
* **Orchestration:** Amazon EventBridge schedule rule (`cron(30 0 * * ? *)`, daily at 06:00 IST)
* **Security:** least-privilege IAM execution role that allows `s3:PutObject` only on the target bucket:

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

* **Environment variable:** `BUCKET=<your-bucket-name>`
* **Observability:** Amazon CloudWatch Logs capture row counts and data quality metrics

## Skills Demonstrated

**Implemented and running:** Python · pandas · SQL (SQLite) · REST API ingestion · data quality validation · idempotent ETL · GitHub Actions (scheduling and automation)

**Designed (Lambda handler included):** AWS Lambda · Amazon S3 · Amazon EventBridge · IAM least privilege · CloudWatch

## Future Enhancements

* Add unit tests with `pytest` and run them in GitHub Actions before the ETL step
* Persist `weather.db` between runs (workflow artifact or committed file) to build history beyond the API window
* Containerise the pipeline with Docker
* Catalogue the S3 `clean/` prefix with an AWS Glue crawler and query it with Amazon Athena
* Connect a Power BI or Tableau dashboard to track weather trends
