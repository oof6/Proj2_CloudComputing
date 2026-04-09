import io
import logging
import os
from datetime import datetime, timezone
from decimal import Decimal
import matplotlib.dates as mdates

import boto3
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import requests
import seaborn as sns
from boto3.dynamodb.conditions import Key

matplotlib.use("Agg")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# CONFIG
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
DATA_ID     = "WEATHER_LOG" # DynamoDB Partition Key
TABLE_NAME  = os.environ["DYNAMODB_TABLE"]
S3_BUCKET   = os.environ["S3_BUCKET"]
AWS_REGION  = os.environ.get("AWS_REGION", "us-east-1")

# Set to track charlottesville, va
LAT = 38.03
LON = -78.48

# -----------------------------------------------------------------
# Step 1 — Fetch current weather and return a DynamoDB item
# -----------------------------------------------------------------

def fetch_weather() -> dict:
    """Fetch current temperature and return a DynamoDB item."""
    params = {
        "latitude": LAT,
        "longitude": LON,
        "current": "temperature_2m"
    }
    resp = requests.get(WEATHER_URL, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    
    temp = Decimal(str(data["current"]["temperature_2m"]))
    
    return {
        "id": DATA_ID,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "temperature_c": temp,
        "latitude": Decimal(str(LAT)),
        "longitude": Decimal(str(LON))
    }

# -----------------------------------------------------------------
# Step 2 — Query DynamoDB for the most recent previous entry
# -----------------------------------------------------------------

def fetch_history(table) -> pd.DataFrame:
    """Query DynamoDB for weather history."""
    items, kwargs = [], dict(
        KeyConditionExpression=Key("id").eq(DATA_ID),
        ScanIndexForward=True,
    )
    while True:
        resp = table.query(**kwargs)
        items.extend(resp.get("Items", []))
        if "LastEvaluatedKey" not in resp:
            break
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]

    if not items: return pd.DataFrame()

    df = pd.DataFrame(items)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["temperature_c"] = df["temperature_c"].astype(float)
    return df.sort_values("timestamp").reset_index(drop=True)

# -----------------------------------------------------------------
# Step 3 — Generate plot
# -----------------------------------------------------------------

def generate_plot(df: pd.DataFrame) -> io.BytesIO | None:
    """Render temp-over-time plot."""
    if df.empty or len(df) < 2:
        return None

    sns.set_theme(style="darkgrid")
    fig, ax = plt.subplots(figsize=(12, 6))
    
    sns.lineplot(data=df, x="timestamp", y="temperature_c", ax=ax, color="#FF6B35", linewidth=2)
    
    ax.set_title(f"Local Temperature Tracking ({LAT}, {LON})")
    ax.set_ylabel("Temperature (°C)")

    # days 
    # _______________________
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d\n%H:%M'))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=4)) # labels every 4 hours
    # ______________________
    fig.autofmt_xdate()
    
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    buf.seek(0)
    plt.close(fig)
    return buf

# -----------------------------------------------------------------
# Step 4 — Push plot to S3
# -----------------------------------------------------------------

def push_to_s3(buf, filename, content_type):
    s3 = boto3.client("s3", region_name=AWS_REGION)
    s3.put_object(Bucket=S3_BUCKET, Key=filename, Body=buf.getvalue(), ContentType=content_type)

# -----------------------------------------------------------------
# Step 5 — Main
# -----------------------------------------------------------------
def main():
    dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
    table = dynamodb.Table(TABLE_NAME)

    # Collect
    item = fetch_weather()
    table.put_item(Item=item)
    log.info(f"Recorded temp: {item['temperature_c']}°C")

    # Process
    history = fetch_history(table)
    
    # Publish Plot
    plot_buf = generate_plot(history)
    if plot_buf:
        push_to_s3(plot_buf, "plot.png", "image/png")

    #  Publish CSV
    csv_buf = io.StringIO()
    history.to_csv(csv_buf, index=False)
    push_to_s3(io.BytesIO(csv_buf.getvalue().encode()), "data.csv", "text/csv")

if __name__ == "__main__":
    main()
