"""T012 (005, FR-004; R3 paso 6): entrada de `tables.json` ampliada con índices coherentes del formato de Spider."""

from schema_agent.scale.enlarge import extend_tables_entry

from ._roots import TOY, TOY_FKS, tables_entry

TARGET = tables_entry("toy_music", TOY["toy_music"], TOY_FKS["toy_music"])
SOURCES = {db: tables_entry(db, TOY[db], TOY_FKS[db]) for db in ("toy_zoo", "toy_shop")}
TAKEN = [("toy_zoo", "keeper"), ("toy_zoo", "animal"), ("toy_shop", "product")]


def extended():
    return extend_tables_entry(TARGET, SOURCES, TAKEN)


def test_original_part_unchanged():
    e = extended()
    n = len(TARGET["column_names_original"])
    assert e["table_names_original"][:2] == TARGET["table_names_original"]
    assert e["column_names_original"][:n] == TARGET["column_names_original"]
    assert e["column_types"][:n] == TARGET["column_types"]
    assert e["foreign_keys"][: len(TARGET["foreign_keys"])] == TARGET["foreign_keys"]


def test_added_tables_prefixed_and_columns_point_to_them():
    e = extended()
    assert e["table_names_original"][2:] == ["toy_zoo__keeper", "toy_zoo__animal", "toy_shop__product"]
    assert len(e["table_names"]) == len(e["table_names_original"])
    for ti, _col in e["column_names_original"][1:]:
        assert 0 <= ti < len(e["table_names_original"])
    animal = e["table_names_original"].index("toy_zoo__animal")
    assert [c for ti, c in e["column_names_original"] if ti == animal] == ["animal_id", "species", "keeper_id"]
    assert len(e["column_names"]) == len(e["column_names_original"]) == len(e["column_types"])


def test_keys_reindexed():
    e = extended()
    cols = e["column_names_original"]
    names = e["table_names_original"]

    def col(i):
        return names[cols[i][0]], cols[i][1]

    assert ("toy_zoo__keeper", "keeper_id") in [col(i) for i in e["primary_keys"]]
    assert (("toy_zoo__animal", "keeper_id"), ("toy_zoo__keeper", "keeper_id")) in [
        (col(a), col(b)) for a, b in e["foreign_keys"]
    ]


def test_foreign_key_to_table_not_taken_is_dropped():
    e = extend_tables_entry(TARGET, SOURCES, [("toy_zoo", "animal")])
    assert len(e["foreign_keys"]) == len(TARGET["foreign_keys"])


def test_official_evaluation_loads_it(tmp_path):
    import json

    from schema_agent.metrics.official import vendor

    evaluation, _, _ = vendor()
    p = tmp_path / "tables.json"
    p.write_text(json.dumps([extended()]))
    kmaps = evaluation.build_foreign_key_map_from_json(str(p))
    assert "toy_music" in kmaps
