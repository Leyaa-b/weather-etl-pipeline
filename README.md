# Weather ETL Pipeline (Python, pandas, SQLite, AWS Lambda and S3)

A small data pipeline that pulls daily weather data from a free public API (Open-Meteo, no API key),
cleans and validates it with pandas, and loads it into a database. The same code runs locally
(loads into SQLite) and on AWS (Lambda writes raw and clean files to S3 on a daily schedule).

## What it does
1. **Extract:** calls the Open-Meteo API with retries and exponential backoff.
2. **Transform:** builds a typed pandas DataFrame, removes duplicates, converts types and adds an average temperature and an ingestion timestamp.
3. **Validate:** data quality checks (null or duplicate dates, minimum temperature above maximum, out-of-range temperatures, negative rainfall, empty result). The run fails if a critical check fails.
4. **Load:** an idempotent upsert into SQLite (re-running never creates duplicate rows).
5. **Deploy (AWS):** a Lambda function writes `raw/` JSON and `clean/` CSV files to S3, triggered daily by Amazon EventBridge.

## Files
| File | Purpose |
|---|---|
| `etl.py` | fetch, clean, validate and load functions; run locally with `python etl.py` |
| `lambda_function.py` | AWS Lambda handler that reuses `etl.py` and writes to S3 |
| `requirements.txt` | Python dependencies |

## Run it locally
```
pip install -r requirements.txt
python etl.py
```
This creates `weather.db`. Check the data:
```
sqlite3 weather.db "SELECT * FROM daily_weather ORDER BY date;"
```

## Deploy on AWS (free-tier friendly)
1. **S3 bucket:** create a bucket with a unique name (for example `yourname-weather-etl`) and keep "Block all public access" on.
2. **Lambda function:** create a function named `weather-etl` with the Python 3.12 runtime. Let AWS create a basic execution role.
3. **Permissions:** add this inline policy to the function's role (replace the bucket name):
```
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["s3:PutObject"],
    "Resource": "arn:aws:s3:::yourname-weather-etl/*"
  }]
}
```
4. **Code:** zip `etl.py` and `lambda_function.py` together (both at the top level of the zip) and upload the zip.
5. **pandas layer:** in the function, choose Add a layer, then AWS layers, and pick the `AWSSDKPandas-Python312` layer. It provides pandas.
6. **Settings:** add the environment variable `BUCKET=yourname-weather-etl`, set the timeout to 60 seconds and memory to 512 MB.
7. **Test:** run a test event of `{}`. Check S3 for `raw/<date>/weather.json` and `clean/dt=<date>/weather.csv`.
8. **Schedule:** add an EventBridge trigger with the schedule expression `cron(30 0 * * ? *)` (runs daily at 06:00 IST).
9. **Monitor:** open the CloudWatch logs for the function to see the row counts and quality report.
10. **Optional:** create a Glue crawler on the `clean/` prefix and query the data with Amazon Athena.

## Notes
- Lambda storage is temporary, so the AWS version stores results in S3. For a persistent database on AWS you could use Amazon RDS for PostgreSQL, but it costs more.
- **Avoid unexpected bills:** set an AWS Budget alert, and delete the Lambda, trigger and S3 objects when you are done.
- Never commit AWS keys to GitHub.

## Skills shown
Python, pandas, REST API ingestion, retries, data quality validation, idempotent loads, SQL (SQLite), AWS Lambda, S3, EventBridge, CloudWatch, IAM least privilege.

## Ideas to extend
Add unit tests with pytest, a GitHub Actions workflow that runs the tests, Docker packaging, Athena queries, or a Power BI or Tableau dashboard on the clean data.
