"""T020 (005, FR-004–FR-007; US1, escenario 4): las cuatro configuraciones sobre una raíz ampliada de juguete con el
modelo simulado; esquema recibido, procedencia del estado y evaluación oficial de un SQL con una distracción."""

from __future__ import annotations

from pathlib import Path

import pytest

from schema_agent.configs.base import get_config
from schema_agent.data.schema import get_schema
from schema_agent.harness.context import config_kwargs
from schema_agent.harness.runner import data_record, new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.models import Dialogue
from schema_agent.runlog.store import RunStore
from schema_agent.scale.enlarge import SchemaEnlarger
from schema_agent.scale.levels import Level
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.params import StateParams
from schema_agent.state.state import StateTracker
from unit._roots import make_root

POOL = ("toy_music", "toy_zoo", "toy_shop")
DIALOGUES = [
    Dialogue(
        split="train",
        index=0,
        db_id="toy_music",
        questions=["Show all album titles.", "Only those of band 1.", "How many are there?"],
        gold_sql=[
            "SELECT title FROM album",
            "SELECT title FROM album WHERE band_id = 1",
            "SELECT count(*) FROM album WHERE band_id = 1",
        ],
    )
]


@pytest.fixture(scope="module")
def root(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("escala")
    src = make_root(base / "sparc")
    SchemaEnlarger(src, base / "out", POOL, seed=2026, totals={Level.n20: 6}).build(Level.n20, ["toy_music"])
    return base / "out" / "n20"


def run(name: str, root: Path, tmp: Path):
    client = FakeClient.with_gold(DIALOGUES)
    config = get_config(name, **config_kwargs(name, client, root))
    store = RunStore(name, tmp / "runs", tmp / "res")
    r = new_run(name, config, client, {"path": "m", "sha256": "x"}, budget_usd=1.0, data=data_record("n20", root))
    run_dialogues(config, DIALOGUES, store, r, OfficialMetrics(root), root, client=client)
    return sorted(store.read_turns(), key=lambda x: x.turn), store


@pytest.mark.parametrize("name", ["A0", "C-min", "A-min", "A-min-estado"])
def test_runs_on_enlarged_root(name, root, tmp_path):
    recs, store = run(name, root, tmp_path)
    assert store.read_run().state == "completed"
    assert all(r.ex == 1 for r in recs)
    full = len(get_schema("toy_music", root).tables)
    sizes = [r.output.details["schema_size"]["tables"] for r in recs]
    if name in ("A0", "A-min"):
        assert sizes == [full] * len(recs) and full == 6
    else:
        assert all(s <= full for s in sizes) and sizes[-1] < full  # subesquema restringido tras el turno 1


@pytest.mark.parametrize("name", ["C-min", "A-min-estado"])
def test_state_provenance_100(name, root, tmp_path):
    recs, _ = run(name, root, tmp_path)
    tracker = StateTracker(SqlElementExtractor(get_schema("toy_music", root)), StateParams.load().theta)
    timeline = tracker.replay([r.output.sql for r in recs])
    assert all(timeline.states[r.turn - 1].to_dict() == r.output.details.get("state") for r in recs)


def test_official_metrics_with_distractor_sql(root):
    distractor = next(t for t in get_schema("toy_music", root).tables if "__" in t)
    m = OfficialMetrics(root)
    score = m.score_turn("toy_music", f"SELECT * FROM {distractor}", "SELECT title FROM album")
    assert score.ex == 0 and score.gold_error is None
