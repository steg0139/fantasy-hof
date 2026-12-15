"""draft_selections.json is written only by the web API; the ingestion writer must never touch it."""
from hof import writer
from hof.schema_check import DATA_FILES


def test_write_outputs_leaves_draft_selections_untouched(tmp_path):
    path = tmp_path / "draft_selections.json"
    original = '{"seasons": {"2027": {"picks": [{"choice": 1, "manager": "john-i", "slot": 5, "picked_at": "2027-08-01T00:00:00Z"}]}}}\n'
    path.write_text(original)

    outputs = {name: {"meta": {"generated_at": "t"}} for name in writer.GENERATED}
    writer.write_outputs(outputs, tmp_path)

    assert path.read_text() == original
    assert "draft_selections" not in writer.GENERATED
    assert "draft_selections" not in DATA_FILES
