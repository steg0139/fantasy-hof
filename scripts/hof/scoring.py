"""ESPN scoring settings: which stat earns how many points."""
from __future__ import annotations
from typing import Any, Dict


def scoring_map(raw: Dict[str, Any]) -> Dict[str, float]:
    """{str(statId): points} for scoring items with nonzero points; {} when settings are missing."""
    settings = raw.get("settings") or {}
    items = (settings.get("scoringSettings") or {}).get("scoringItems") or []
    out: Dict[str, float] = {}
    for item in items:
        points = item.get("points")
        if item.get("statId") is None or not points:
            continue
        out[str(item["statId"])] = points
    return dict(sorted(out.items(), key=lambda kv: int(kv[0])))
