"""AWS Lambda handler: fetch, clean and validate weather data, then write the raw JSON
and the cleaned CSV to S3. Triggered on a schedule by Amazon EventBridge.
Set the environment variable BUCKET to your S3 bucket name."""
import io
import json
import os
from datetime import datetime, timezone

import boto3

import etl

s3 = boto3.client("s3")


def lambda_handler(event, context):
    bucket = os.environ["BUCKET"]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    raw = etl.fetch()
    df = etl.clean(raw)
    report = etl.validate(df)  # raises on failure, so the invocation is marked failed

    s3.put_object(Bucket=bucket, Key=f"raw/{today}/weather.json",
                  Body=json.dumps(raw).encode("utf-8"))
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    s3.put_object(Bucket=bucket, Key=f"clean/dt={today}/weather.csv",
                  Body=buf.getvalue().encode("utf-8"))

    print(f"Wrote {len(df)} rows to s3://{bucket}/clean/dt={today}/weather.csv; report={report}")
    return {"status": "ok", "rows": len(df), "quality": report}
