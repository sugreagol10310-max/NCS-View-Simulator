
import json
import pandas as pd
from pathlib import Path

RAW_DIR = Path("data/raw/youtube_archive")
OUT_DIR = Path("data/processed")

OUT_DIR.mkdir(parents=True, exist_ok=True)

records = []

for file in RAW_DIR.glob("*.json"):
    with file.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    video_id = raw.get("videoId", file.stem)

    for item in raw.get("data", []):
        records.append({
            "video_id": video_id,
            "source": "youtube_archive",
            "timestamp": item.get("timestamp"),
            "views": item.get("views"),
            "likes": item.get("likes"),
            "comments": item.get("comments"),
            "vph": item.get("vph"),
        })

df = pd.DataFrame(records)

df["timestamp"] = pd.to_datetime(
    df["timestamp"], utc=True, errors="coerce"
)

df = df.sort_values(["video_id", "timestamp"])

df.to_csv(
    OUT_DIR / "youtube_archive.csv",
    index=False,
    encoding="utf-8-sig"
)

print(f"Exported {len(df)} records.")
print(f"Videos: {df['video_id'].nunique()}")
