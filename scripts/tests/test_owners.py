from fixtures import OWNERS_MAP, make_raw
from hof.normalize import OwnerMatcher, normalize_id, normalize_season


def test_normalize_id_ignores_braces_and_case():
    assert normalize_id("{abc-1}") == normalize_id("ABC-1 ")


def test_match_by_id_ignores_case_and_braces():
    m = OwnerMatcher(OWNERS_MAP)
    assert m.match("id-1", {}) == ("alpha-a", "id")
    assert m.match("{ID-2}", {}) == ("bravo-b", "id")


def test_match_by_alias_learns_owner_id():
    m = OwnerMatcher(OWNERS_MAP)
    slug, how = m.match("{NEW-ID}", {"displayName": "espn99", "firstName": "Alpha", "lastName": "Q"})
    assert (slug, how) == ("alpha-a", "alias")
    updated = m.updated_owners_map(OWNERS_MAP)
    assert updated["managers"]["alpha-a"]["espn_owner_ids"] == ["{ID-1}", "{NEW-ID}"]
    assert OWNERS_MAP["managers"]["alpha-a"]["espn_owner_ids"] == ["{ID-1}"]  # input untouched
    assert m.match("{NEW-ID}", {}) == ("alpha-a", "id")  # later seasons match by id


def test_ambiguous_alias_is_not_guessed():
    m = OwnerMatcher(OWNERS_MAP)
    slug, how = m.match("{J}", {"displayName": "Johnny", "firstName": "", "lastName": ""})
    assert (slug, how) == (None, "none")
    assert m.new_ids == {}


def test_unmatched_owner_goes_to_unmapped_and_is_not_merged():
    raw = make_raw(10, 5, 8, "none")
    raw["teams"][0]["owners"] = ["{STRANGER}"]
    raw["members"][0] = {"id": "{STRANGER}", "displayName": "nobody", "firstName": "Zed", "lastName": "Z"}
    model, unmapped = normalize_season(raw, 2020, OwnerMatcher(OWNERS_MAP), 2026)
    assert [u["owner_id"] for u in unmapped] == ["{STRANGER}"]
    assert unmapped[0]["year"] == 2020 and unmapped[0]["team_name"] == "Alpha FC"
    assert model["teams"][0]["manager"].startswith("unmapped-")
    assert model["teams"][1]["manager"] == "bravo-b"


def test_unmatched_updates_nothing_in_owners_map():
    m = OwnerMatcher(OWNERS_MAP)
    m.match("{STRANGER}", {"displayName": "nobody", "firstName": "Zed", "lastName": "Z"})
    assert m.updated_owners_map(OWNERS_MAP) == OWNERS_MAP


def test_owners_map_layout_roundtrips_and_only_appends(tmp_path):
    import json
    from hof import writer

    text = writer.dumps_owners_map(OWNERS_MAP)
    assert '"espn_owner_ids": ["{ID-1}"]' in text and json.loads(text) == OWNERS_MAP
    (tmp_path / "owners_map.json").write_text(text)
    assert writer.write_owners_map(OWNERS_MAP, tmp_path) is False  # nothing to append: file untouched
    m = OwnerMatcher(OWNERS_MAP)
    m.match("{NEW}", {"displayName": "x", "firstName": "Bravo", "lastName": ""})
    assert writer.write_owners_map(m.updated_owners_map(OWNERS_MAP), tmp_path) is True
    saved = json.loads((tmp_path / "owners_map.json").read_text())
    assert saved["managers"]["bravo-b"]["espn_owner_ids"] == ["{ID-2}", "{NEW}"]
def test_two_owner_ids_for_one_manager_and_co_owned_team():
    import copy
    om = copy.deepcopy(OWNERS_MAP)
    om["managers"]["alpha-a"]["espn_owner_ids"] = ["{ID-1}", "{ID-OLD}"]  # e.g. Kathleen + Thomas George
    m = OwnerMatcher(om)
    # old sole-owner seasons resolve to the merged manager
    raw = make_raw(10, 5, 8, "none")
    raw["teams"][1]["owners"] = ["{ID-OLD}"]
    model, unmapped = normalize_season(raw, 2018, m, 2026)
    assert model["teams"][1]["manager"] == "alpha-a" and unmapped == []
    # co-owned team, either owner order, resolves to the merged manager
    for owners in (["{ID-OLD}", "{ID-1}"], ["{ID-1}", "{ID-OLD}"]):
        raw = make_raw(10, 5, 8, "none")
        raw["teams"][1]["owners"] = owners
        model, unmapped = normalize_season(raw, 2019, m, 2026)
        assert model["teams"][1]["manager"] == "alpha-a" and unmapped == []
    assert m.new_ids == {}
