"""Validate the JSON files in src/data against scripts/schemas."""
from __future__ import annotations

import json
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent.parent
SCHEMA_DIR = ROOT / "scripts" / "schemas"
DATA_DIR = ROOT / "src" / "data"

DATA_FILES = [
    "owners_map",
    "legacy_overrides",
    "lore",
    "seasons",
    "managers",
    "records",
    "draft_awards",
    "waiver_gems",
    "waiver_activity",
    "median_standings",
    "brackets",
    "unmapped_owners",
    "scoreboard",
    "power_rankings",
    "power_rankings_history",
    "predictions",
    "predictions_history",
    "luck",
    "weekly_awards",
    "draft_board",
    "head_to_head",
    "rules",
]


def validate_all(data_dir: Path = DATA_DIR) -> List[str]:
    """Return a list of error strings; an empty list means everything is valid."""
    import jsonschema

    errors: List[str] = []
    for name in DATA_FILES:
        schema = json.loads((SCHEMA_DIR / (name + ".schema.json")).read_text())
        path = data_dir / (name + ".json")
        if not path.exists():
            errors.append("%s.json: missing" % name)
            continue
        data = json.loads(path.read_text())
        validator = jsonschema.Draft7Validator(schema)
        for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
            where = "/".join(str(p) for p in err.path)
            errors.append("%s.json: %s: %s" % (name, where, err.message[:200]))
    return errors


if __name__ == "__main__":
    problems = validate_all()
    for p in problems:
        print(p)
    raise SystemExit(1 if problems else 0)
