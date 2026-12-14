from pathlib import Path
import re
import json

def read_text(path):
    return Path(path).read_text(encoding="utf-8")

def write_text(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.strip() + "\n", encoding="utf-8")

def slugify(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:40] or "engineering-run"

def dump_json(path, value):
    write_text(path, json.dumps(value, indent=2, default=str))
