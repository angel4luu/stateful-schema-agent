"""Reproducción sin modelo del subesquema con otros parámetros (005, exploración tras la compuerta; sin veredicto).

Para cada turno registrado de una ejecución con estado, vuelve a construir la entrada de C-min con los parámetros dados,
usando el historial de SQL predicho que quedó registrado, y mide G1(b) (tablas necesarias en el subesquema), las tablas
por turno y los caracteres del *prompt*. Es una aproximación contrafactual: con otros parámetros el modelo habría
producido otro historial.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

from schema_agent.configs.stateful import CMin
from schema_agent.context.views import RestrictedSchemaView, SchemaView
from schema_agent.data.schema import DbSchema
from schema_agent.gate.tuning import table_recall_from_records
from schema_agent.llm.client import LLMClient
from schema_agent.models import TurnInput, TurnRecord
from schema_agent.posthoc.embeddings import EmbeddingCandidates
from schema_agent.state.params import StateParams


class _CMinWithSource(CMin):
    """C-min con otra fuente de candidatas (R15); el resto no cambia."""

    source: EmbeddingCandidates

    def schema_view(self) -> SchemaView:
        p = self.params
        return RestrictedSchemaView(self.source, p.neighbour_depth, p.candidates_k, p.fallback)


def replay_recall(
    records: Sequence[TurnRecord],
    schema_of: Callable[[str], DbSchema],
    params: StateParams,
    client: LLMClient,
    source: EmbeddingCandidates | None = None,
    with_history: bool = False,
) -> dict[str, Any]:
    """`client` no se usa para generar: solo construye la entrada. `source` sustituye a las candidatas léxicas."""
    if source is None:
        config = CMin(client=client, params=params, schema_of=schema_of)
    else:
        config = _CMinWithSource(client=client, params=params, schema_of=schema_of)
        config.source = source
    if source is not None:
        texts = []
        for r in records:
            source.context = r.input["previous_questions"] if with_history else ()
            texts.append(source.query_text(r.input["question"]))
        source.prefetch(texts)
    out: list[TurnRecord] = []
    tables = chars = 0
    for r in records:
        ti = TurnInput(
            turn=r.input["turn"],
            previous_questions=r.input["previous_questions"],
            previous_predicted_sql=r.input["previous_predicted_sql"],
            question=r.input["question"],
            schema_ddl=schema_of(r.db_id).ddl,
            db_id=r.db_id,
        )
        if source is not None:
            source.context = ti.previous_questions if with_history else ()
        prompt, details = config._prepare(ti)
        restricted = details["restricted"]
        tables += len(restricted["tables"])
        chars += len(prompt)
        out.append(replace(r, output=replace(r.output, details={"restricted": restricted})))
    recall = table_recall_from_records(out, schema_of)
    n = len(records)
    return {
        "recall_pct": round(recall.pct, 4),
        "turns": recall.turns,
        "incomplete": len(recall.incomplete),
        "incomplete_turns": sorted([i.dialogue_index, i.turn] for i in recall.incomplete),
        "tables_per_turn": round(tables / n, 4),
        "prompt_chars_per_turn": round(chars / n, 1),
    }
