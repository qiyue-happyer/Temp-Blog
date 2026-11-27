"""读取 Lighthouse JSON 报告，打印四类分数与关键指标（给验收留痕）。"""

import json
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/lighthouse/home.json")
data = json.loads(path.read_text(encoding="utf-8"))

print(f"report: {path}")
for key, cat in data["categories"].items():
    print(f"{key:16s} {round(cat['score'] * 100)}")

print("--- key metrics ---")
audits = data["audits"]
for key in (
    "first-contentful-paint",
    "largest-contentful-paint",
    "total-blocking-time",
    "cumulative-layout-shift",
    "speed-index",
    "interactive",
    "server-response-time",
):
    item = audits.get(key)
    if item:
        print(f"{key:26s} {item.get('displayValue')}")

print("--- failing audits ---")
for key, item in audits.items():
    score = item.get("score")
    if score is not None and score < 1 and item.get("scoreDisplayMode") == "binary":
        print(f"  {key}: {item.get('title')}")
