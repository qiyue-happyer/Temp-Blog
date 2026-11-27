"""打印 Lighthouse 里 accessibility / console 审计的明细，便于定位修复点。"""

import json
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/lighthouse/home.json")
data = json.loads(path.read_text(encoding="utf-8"))
audits = data["audits"]

for key in ("color-contrast", "errors-in-console", "link-name", "button-name", "image-alt", "heading-order"):
    item = audits.get(key)
    if not item:
        continue
    print(f"=== {key} | score={item.get('score')} | {item.get('title')}")
    details = item.get("details") or {}
    for entry in (details.get("items") or [])[:8]:
        node = entry.get("node") or {}
        print("  -", node.get("selector"))
        print("    snippet:", (node.get("snippet") or "")[:160])
        if entry.get("explanation"):
            print("    why:", entry["explanation"].replace("\n", " ")[:400])
        if entry.get("source"):
            print("    source:", str(entry["source"])[:200])
        if entry.get("description"):
            print("    desc:", str(entry["description"])[:200])
    print()
