"""Estimación previa del coste (FR-010, R4)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from schema_agent.configs.base import Configuration
from schema_agent.data.schema import get_schema
from schema_agent.harness.turn_input import build_turn_input
from schema_agent.llm.client import LLMClient, cost_usd
from schema_agent.models import Dialogue

OUTPUT_MARGIN = 1.5
COUNT_WORKERS = 8


@dataclass
class Estimate:
    turns: int
    input_tokens: int
    output_tokens: int  # estimados: tokens de las referencias × 1,5
    max_output_tokens: int  # máximo por llamada
    usd: float
    upper_usd: float  # entrada contada + máximo de salida en cada turno
    max_input_tokens: int
    context_window: int | None
    approximated_history: bool  # True si la entrada usa el SQL de referencia como aproximación del historial
    # Configuraciones agénticas (004, R7): entrada de una corrección por turno y coste con ella; `upper_usd` cuenta
    # entonces dos llamadas por turno al máximo de salida. None en las configuraciones de una llamada.
    correction_input_tokens: int | None = None
    with_correction_usd: float | None = None
    # S4 (005): tamaño medio del esquema completo por turno en la raíz de datos (lo que reciben A0 y A-min)
    mean_tables: float = 0.0
    mean_columns: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def estimate(
    config: Configuration, client: LLMClient, dialogues: list[Dialogue], sparc_root: Path | str | None = None
) -> Estimate:
    """Cuenta los tokens de entrada de cada turno con el cliente (sin generar).

    P no usa el SQL previo, así que su entrada se conoce de antemano; para configuraciones que lo usan, se pasa el SQL
    de referencia como aproximación y se declara (`approximated_history`). Solo se usa para contar tokens: nunca
    llega a la configuración ni al modelo."""
    if not hasattr(config, "build_prompt"):
        raise TypeError(f"la configuración {config.name} no expone build_prompt para la estimación")
    uses_history = getattr(config, "uses_predicted_sql", False)
    bound = getattr(config, "correction_prompt_bound", None)
    prompts, golds, corrections = [], [], []
    tables = columns = 0
    for d in dialogues:
        schema = get_schema(d.db_id, sparc_root)
        ddl = schema.ddl
        tables += len(schema.tables) * d.n_turns
        columns += sum(len(c) for c in schema.columns.values()) * d.n_turns
        for t in range(1, d.n_turns + 1):
            ti = build_turn_input(d.questions, d.gold_sql[: t - 1], t, ddl, d.db_id)
            prompts.append(config.build_prompt(ti))
            golds.append(d.gold_sql[t - 1])
            if bound is not None:
                corrections.append(bound(ti))
    # El conteo es una llamada por texto al proveedor (sin coste); se hacen en paralelo.
    with ThreadPoolExecutor(max_workers=COUNT_WORKERS) as pool:
        in_counts = list(pool.map(client.count_tokens_retrying, prompts))
        out_counts = list(pool.map(client.count_tokens_retrying, golds))
        corr_counts = list(pool.map(client.count_tokens_retrying, corrections))
    turns = len(prompts)
    input_tokens = sum(in_counts)
    max_in = max(in_counts, default=0)
    output_tokens = round(sum(out_counts) * OUTPUT_MARGIN)
    max_out = int(client.decoding.get("max_output_tokens", 0))
    calls_per_turn, correction_in, with_correction = 1, None, None
    if bound is not None:
        calls_per_turn = 2
        correction_in = sum(corr_counts) + turns * int(getattr(config, "correction_allowance_tokens", 0))
        with_correction = cost_usd(client.model, input_tokens + correction_in, 2 * output_tokens, client.prices)
    upper_in = input_tokens + (correction_in or 0)
    return Estimate(
        turns=turns,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        max_output_tokens=max_out,
        usd=cost_usd(client.model, input_tokens, output_tokens, client.prices),
        upper_usd=cost_usd(client.model, upper_in, max_out * turns * calls_per_turn, client.prices),
        max_input_tokens=max_in,
        context_window=client.context_window(),
        approximated_history=uses_history,
        correction_input_tokens=correction_in,
        with_correction_usd=with_correction,
        mean_tables=tables / turns if turns else 0.0,
        mean_columns=columns / turns if turns else 0.0,
    )
