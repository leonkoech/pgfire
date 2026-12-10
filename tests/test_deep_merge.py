"""set(merge=True) deep-merges nested maps, like Firestore.

Before 0.1.7 the merge was a shallow `data || new`, so
set({"company_data": {"status": "x"}}, merge=True) replaced company_data
outright and dropped its other keys. update() keeps Firestore's update()
semantics: a top-level map value replaces the whole map.
"""
from datetime import datetime, timezone

from pgfire import DELETE_FIELD, ArrayUnion, Increment


def _ref(db, key="u"):
    return db.collection("test_users").document(key)


def _seed(ref):
    ref.set({
        "email": "a@b.com",
        "company_data": {"company_id": "acme", "role": "employee",
                         "prefs": {"lang": "en", "tz": "EAT"}},
        "tags": ["a", "b"],
    })


def test_nested_map_merges_key_by_key(db):
    ref = _ref(db)
    _seed(ref)
    ref.set({"company_data": {"status": "deactivated"}}, merge=True)
    cd = ref.get().to_dict()["company_data"]
    assert cd == {"company_id": "acme", "role": "employee", "status": "deactivated",
                  "prefs": {"lang": "en", "tz": "EAT"}}


def test_merges_several_levels_deep(db):
    ref = _ref(db)
    _seed(ref)
    ref.set({"company_data": {"prefs": {"tz": "UTC"}, "role": "admin"}}, merge=True)
    d = ref.get().to_dict()
    assert d["company_data"] == {"company_id": "acme", "role": "admin",
                                 "prefs": {"lang": "en", "tz": "UTC"}}
    assert d["email"] == "a@b.com"


def test_scalars_lists_and_empty_maps_replace(db):
    ref = _ref(db)
    _seed(ref)
    ref.set({"tags": ["c"], "email": None, "company_data": {"prefs": {}}}, merge=True)
    d = ref.get().to_dict()
    assert d["tags"] == ["c"]                       # lists replace, not append
    assert d["email"] is None
    assert d["company_data"]["prefs"] == {}         # empty map replaces
    assert d["company_data"]["company_id"] == "acme"


def test_map_over_missing_or_non_map_value(db):
    ref = _ref(db)
    ref.set({"email": "a@b.com", "company_data": "legacy-string"})
    ref.set({"company_data": {"company_id": "acme"}, "new": {"x": {"y": 1}}}, merge=True)
    d = ref.get().to_dict()
    assert d["company_data"] == {"company_id": "acme"}
    assert d["new"] == {"x": {"y": 1}}


def test_merge_on_missing_document_inserts(db):
    ref = _ref(db, "fresh")
    ref.set({"company_data": {"company_id": "acme"}}, merge=True)
    assert ref.get().to_dict() == {"company_data": {"company_id": "acme"}}


def test_keys_with_quotes_and_datetimes(db):
    ref = _ref(db)
    _seed(ref)
    when = datetime(2026, 12, 10, 18, 0, tzinfo=timezone.utc)
    ref.set({"company_data": {"it's": "ok", "at": when}}, merge=True)
    cd = ref.get().to_dict()["company_data"]
    assert cd["it's"] == "ok"
    assert cd["at"].startswith("2026-12-10T18:00")
    assert cd["company_id"] == "acme"


def test_deep_merge_with_transforms(db):
    ref = _ref(db)
    _seed(ref)
    ref.set({"company_data": {"status": "active"}, "n": Increment(2),
             "tags": ArrayUnion(["c"]), "email": DELETE_FIELD}, merge=True)
    d = ref.get().to_dict()
    assert d["company_data"]["company_id"] == "acme"
    assert d["company_data"]["status"] == "active"
    assert d["n"] == 2
    assert d["tags"] == ["a", "b", "c"]
    assert "email" not in d


def test_batch_set_merge_is_deep(db):
    ref = _ref(db)
    _seed(ref)
    batch = db.batch()
    batch.set(ref, {"company_data": {"status": "deactivated"}}, merge=True)
    batch.commit()
    cd = ref.get().to_dict()["company_data"]
    assert cd["company_id"] == "acme" and cd["status"] == "deactivated"


def test_update_still_replaces_a_map_like_firestore(db):
    ref = _ref(db)
    _seed(ref)
    ref.update({"company_data": {}})
    assert ref.get().to_dict()["company_data"] == {}
    ref.update({"company_data": {"company_id": "globex"}, "n": Increment(1)})
    assert ref.get().to_dict()["company_data"] == {"company_id": "globex"}
