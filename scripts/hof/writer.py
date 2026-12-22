"""Deterministic JSON writer, schema validation and carry-over of existing real data."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import ROOT

DATA_DIR = ROOT / "src" / "data"
SCHEMA_DIR = ROOT / "scripts" / "schemas"
GENERATED = ["seasons", "managers", "records", "draft_awards", "waiver_gems",
             "waiver_activity", "median_standings", "brackets", "unmapped_owners", "period_scores", "scoreboard",
             "power_rankings", "power_rankings_history", "predictions", "predictions_history", "luck", "weekly_awards",
             "lineup_efficiency", "draft_board", "head_to_head", "rules"]


def dumps(obj: Any) -> str:
    """Sorted keys, 2-space indent, trailing newline."""
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


_SCALAR = r'(?:"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?)'
_SCALAR_ARRAY = re.compile(r"\[\s*(" + _SCALAR + r"(?:\s*,\s*" + _SCALAR + r")*)\s*\]")


def dumps_owners_map(obj: Any) -> str:
    """Like dumps, but arrays of scalars stay on one line (matches the hand-edited layout)."""
    return _SCALAR_ARRAY.sub(lambda m: "[" + re.sub(r"\s*,\s*", ", ", m.group(1)) + "]", dumps(obj))


def validate_outputs(outputs: Dict[str, Any], schema_dir: Path = SCHEMA_DIR) -> List[str]:
    import jsonschema

    errors: List[str] = []
    for name, obj in outputs.items():
        schema = json.loads((schema_dir / (name + ".schema.json")).read_text())
        validator = jsonschema.Draft7Validator(schema)
        for err in sorted(validator.iter_errors(obj), key=lambda e: list(e.path)):
            where = "/".join(str(p) for p in err.path)
            errors.append("%s.json: %s: %s" % (name, where, err.message[:200]))
    return errors


def read_json(path: Path) -> Optional[Any]:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except ValueError:
        return None


def _strip_generated_at(obj: Any) -> Any:
    if not isinstance(obj, dict):
        return obj
    out = dict(obj)
    if isinstance(out.get("meta"), dict):
        out["meta"] = {k: v for k, v in out["meta"].items() if k != "generated_at"}
    return out


def stabilize_timestamps(outputs: Dict[str, Any], data_dir: Path = DATA_DIR) -> None:
    """Reuse the old generated_at when nothing else in a file changed, so reruns give no diff.

    Every file starts with the same meta dict, so each gets its own copy first. Otherwise reusing an
    old timestamp in one unchanged file would also rewind it in the files that did change."""
    for obj in outputs.values():
        if isinstance(obj.get("meta"), dict):
            obj["meta"] = dict(obj["meta"])
    for name, obj in outputs.items():
        old = read_json(data_dir / (name + ".json"))
        if isinstance(old, dict) and isinstance(old.get("meta"), dict) \
                and _strip_generated_at(old) == _strip_generated_at(obj) and "generated_at" in old["meta"]:
            obj["meta"]["generated_at"] = old["meta"]["generated_at"]


def load_carried(data_dir: Path = DATA_DIR) -> Dict[str, Any]:
    """Existing real (non-mock) per-year entries, keyed by file. Mock data is never carried over."""
    def real(name: str) -> Optional[Dict[str, Any]]:
        data = read_json(data_dir / (name + ".json"))
        if isinstance(data, dict) and not data.get("meta", {}).get("is_mock", True):
            return data
        return None

    out: Dict[str, Any] = {"seasons": {}, "brackets": {}, "draft_awards": {}, "waiver_gems": {}, "waiver_activity": {},
                           "lineup_efficiency": {}, "draft_board": {}, "median": {}, "unmapped": [], "period_scores": [], "scoreboard": None,
                           "power_history": {}, "playoff_history": {}, "predictions_history": {}, "power_rankings": None, "predictions": None}
    seasons = real("seasons")
    if seasons:
        out["seasons"] = {str(s["year"]): s for s in seasons["seasons"]}
    for key, name, field in (("brackets", "brackets", "brackets"), ("draft_awards", "draft_awards", "seasons"),
                             ("waiver_gems", "waiver_gems", "seasons"),
                             ("waiver_activity", "waiver_activity", "seasons"),
                             ("lineup_efficiency", "lineup_efficiency", "seasons"),
                             ("draft_board", "draft_board", "seasons"),
                             ("median", "median_standings", "seasons")):
        data = real(name)
        if data:
            out[key] = data[field]
    scores = real("period_scores")
    if scores:
        out["period_scores"] = scores["games"]
    board = real("scoreboard")
    if board:
        out["scoreboard"] = {k: board[k] for k in ("season", "week", "matchups")}
    history = real("power_rankings_history")
    if history:
        out["power_history"] = history["seasons"]
        out["playoff_history"] = history.get("playoff_seasons", {})
    pred_history = real("predictions_history")
    if pred_history:
        out["predictions_history"] = pred_history["seasons"]
    for name in ("power_rankings", "predictions"):
        data = real(name)
        if data:
            out[name] = {k: v for k, v in data.items() if k != "meta"}
    unmapped = real("unmapped_owners")
    if unmapped:
        out["unmapped"] = unmapped["unmapped"]
    return out


def write_outputs(outputs: Dict[str, Any], data_dir: Path = DATA_DIR) -> List[str]:
    """Write changed files; returns the names written."""
    stabilize_timestamps(outputs, data_dir)
    written = []
    for name in GENERATED:
        text = dumps(outputs[name])
        path = data_dir / (name + ".json")
        if not path.exists() or path.read_text() != text:
            path.write_text(text)
            written.append(name)
    return written


def write_last_refresh(fetched_at: str, data_dir: Optional[Path] = None) -> bool:
    """Record when ESPN was last fetched by a real refresh run. Called only after a live fetch, never for
    --from-cache or --dry-run, so rebuilding from the cache cannot change it. Returns True if the file changed."""
    path = (data_dir or DATA_DIR) / "last_refresh.json"
    text = dumps({"fetched_at": fetched_at})
    if path.exists() and path.read_text() == text:
        return False
    path.write_text(text)
    return True
def write_owners_map(updated: Dict[str, Any], data_dir: Path = DATA_DIR) -> bool:
    """Write owners_map.json only when espn_owner_ids were appended."""
    path = data_dir / "owners_map.json"
    current = read_json(path)
    if current == updated:
        return False
    path.write_text(dumps_owners_map(updated))
    return True


def discrepancy_report(problems: List[str]) -> str:
    lines = ["# Discrepancies", "",
             "Generated by `scripts/fetch_espn_history.py`. Items here need commissioner review.", ""]
    if problems:
        lines += ["- " + p for p in sorted(set(problems))]
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"
