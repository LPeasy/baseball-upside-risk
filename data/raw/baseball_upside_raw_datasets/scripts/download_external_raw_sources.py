"""
Download external raw sources that were identified but not copied into this package.

Usage:
    python scripts/download_external_raw_sources.py

Notes:
- This script requires internet access.
- It only downloads direct public raw URLs listed in DOWNLOADS below.
- It does not bypass paywalls, authentication, robots restrictions, or terms of service.
"""
from pathlib import Path
from urllib.request import urlopen, Request
import shutil

ROOT = Path(__file__).resolve().parents[1]

DOWNLOADS = [
    {
        "dataset_id": "mlb_draft_2025_json_external",
        "url": "https://raw.githubusercontent.com/CodeMateo15/CollegeBaseballStatsPackage/main/src/data/mlb_draft_cache/2025.json",
        "target": ROOT / "raw" / "external_downloads" / "mlb_draft_2025_github_raw.json",
    },
]

def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": "baseball-upside-research/1.0"})
    with urlopen(req, timeout=60) as response, target.open("wb") as out:
        shutil.copyfileobj(response, out)

def main() -> None:
    for item in DOWNLOADS:
        print(f"Downloading {item['dataset_id']} -> {item['target']}")
        download(item["url"], item["target"])
    print("Done.")

if __name__ == "__main__":
    main()
