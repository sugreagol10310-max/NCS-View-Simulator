from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


# All sources are converted into this single observation schema.
COLUMNS = [
    "video_id",
    "title",
    "channel",
    "upload_date",
    "source",
    "record_type",
    "timestamp",
    "date_precision",
    "views",
    "likes",
    "dislikes",
    "comments",
    "vph",
    "from",
    "kinds",
    "archive_source",
    "available",
    "url",
    "link",
]


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def base_fields(raw: dict[str, Any], fallback_id: str) -> dict[str, Any]:
    return {
        "video_id": raw.get("videoId") or raw.get("id") or fallback_id,
        "title": raw.get("title"),
        "channel": raw.get("channel"),
        "upload_date": raw.get("upload_date"),
    }


def convert_vidiq(path: Path) -> list[dict[str, Any]]:
    raw = read_json(path)
    if not isinstance(raw.get("data"), list):
        raise ValueError("VidIQ JSON must contain a 'data' array")

    common = base_fields(raw, path.stem)
    rows = []

    for item in raw["data"]:
        rows.append({
            **common,
            "source": "vidiq",
            "record_type": "stats",
            "timestamp": item.get("timestamp"),
            "date_precision": "datetime",
            "views": item.get("views"),
            "likes": item.get("likes"),
            "comments": item.get("comments"),
            "vph": item.get("vph"),
        })

    return rows


def convert_youtube_archive(path: Path) -> list[dict[str, Any]]:
    raw = read_json(path)
    common = base_fields(raw, path.stem)
    rows = []

    # Archive API's aggregated view-history observations.
    for item in raw.get("views_history", []):
        rows.append({
            **common,
            "source": "youtube_archive",
            "record_type": "views_history",
            "timestamp": item.get("date"),
            "date_precision": "date",
            "views": item.get("views"),
            "from": item.get("from"),
            "kinds": "|".join(item.get("kinds") or []),
        })

    # Individual archived captures are retained as a separate record type.
    for item in raw.get("captures", []):
        rows.append({
            **common,
            "source": "youtube_archive",
            "record_type": "capture",
            "timestamp": item.get("date"),
            "date_precision": "date",
            "views": item.get("views"),
            "likes": item.get("likes"),
            "dislikes": item.get("dislikes"),
            "archive_source": item.get("source"),
            "available": item.get("available"),
            "url": item.get("url"),
            "link": item.get("link"),
        })

    if not raw.get("views_history") and not raw.get("captures"):
        raise ValueError("Archive JSON has neither 'views_history' nor 'captures'")

    return rows


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert VidIQ and YouTube Archive JSON files into one common CSV."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("data/raw"),
        help="Root folder containing vidiq/ and youtube_archive/ subfolders.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/observations.csv"),
        help="Output CSV path.",
    )
    args = parser.parse_args()

    rows: list[dict[str, Any]] = []
    errors: list[str] = []

    source_dirs = [
        ("vidiq", args.raw_dir / "vidiq", convert_vidiq),
        ("youtube_archive", args.raw_dir / "youtube_archive", convert_youtube_archive),
    ]

    for source_name, folder, converter in source_dirs:
        if not folder.exists():
            print(f"[INFO] Folder not found, skipped: {folder}")
            continue

        for path in sorted(folder.glob("*.json")):
            try:
                converted = converter(path)
                rows.extend(converted)
                print(f"[OK] {source_name}: {path.name} -> {len(converted)} rows")
            except Exception as exc:
                errors.append(f"{path}: {exc}")
                print(f"[ERROR] {path.name}: {exc}")

    # Keep observations separate; do not deduplicate overlapping source records.
    rows.sort(key=lambda r: (
        str(r.get("video_id") or ""),
        str(r.get("timestamp") or ""),
        str(r.get("source") or ""),
        str(r.get("record_type") or ""),
    ))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n[DONE] {len(rows)} rows -> {args.output}")
    if errors:
        print(f"[WARNING] {len(errors)} file(s) failed to convert.")


if __name__ == "__main__":
    main()
