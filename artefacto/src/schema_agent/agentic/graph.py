"""El flujo de A-min como `StateGraph` de LangGraph (R12).

    generate → execute ─┬─(sin disparo, o tras la corrección)→ choose → END
                        └─(error, tiempo agotado o vacío)→ correct ─┬→ execute
                                                                    └─(la corrección no cabe en la ventana)→ choose

Salvaguardas (principio III): los nodos llaman al `LLMClient` del arnés (límite de gasto, reintentos y registro de
*tokens* y coste), no a modelos de LangChain; no hay *checkpointer* (la reanudación es la del arnés, por turno); el
estado del grafo solo contiene objetos inmutables y cada nodo devuelve una actualización.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from schema_agent.agentic.corrector import CorrectionPrompt
from schema_agent.agentic.steps import (
    MISSING_SQL_MESSAGE,
    AgenticTurn,
    Attempt,
    CorrectionStep,
    choose_final,
    message_of,
    trigger_of,
)
from schema_agent.agentic.types import CorrectionTrigger, FinalReason
from schema_agent.configs.p import extract_sql
from schema_agent.llm.client import ContextOverflow, LLMClient
from schema_agent.models import ConfigOutput, Execution, LLMCall, TurnInput

NODES = ("generate", "execute", "correct", "choose")
# Camino más largo: generate, execute, correct, execute, choose (5 pasos); LangGraph exige límite > pasos.
RECURSION_LIMIT = 6
OVERFLOW = "la corrección supera la ventana de contexto"


class Executor(Protocol):
    """Ejecuta un SQL en solo lectura sobre la base del diálogo."""

    def __call__(self, db_id: str, sql: str) -> Execution: ...


class TurnState(TypedDict, total=False):
    turn_input: TurnInput
    first_output: ConfigOutput
    pending_sql: str
    first: Attempt
    trigger: CorrectionTrigger | None
    message: str
    correction_call: LLMCall
    correction_text: str
    second: Attempt
    overflow: bool
    turn: AgenticTurn


@dataclass(frozen=True, slots=True)
class GraphDeps:
    """Dependencias de los nodos: la generación y el *prompt* de la configuración envuelta, el cliente del arnés, el
    ejecutor, la instrucción de corrección y el criterio de «analizable» (R4)."""

    generate: Callable[[TurnInput], ConfigOutput]
    prompt: Callable[[TurnInput], str]
    client: LLMClient
    executor: Executor
    corrector: CorrectionPrompt
    parse_ok: Callable[[str, str], bool]


def build_graph(deps: GraphDeps) -> CompiledStateGraph[TurnState, None, TurnState, TurnState]:
    def generate(state: TurnState) -> dict[str, Any]:
        out = deps.generate(state["turn_input"])
        return {"first_output": out, "pending_sql": out.sql}

    def execute(state: TurnState) -> dict[str, Any]:
        db_id, sql = state["turn_input"].db_id, state["pending_sql"]
        if sql.strip():
            attempt = Attempt(sql, deps.executor(db_id, sql), deps.parse_ok(db_id, sql))
        else:
            attempt = Attempt(sql, Execution(ok=False, error=MISSING_SQL_MESSAGE), False)
        if "first" in state:
            return {"second": attempt}
        trigger = trigger_of(attempt.execution, sql)
        message = message_of(attempt.execution, trigger) if trigger else ""
        return {"first": attempt, "trigger": trigger, "message": message}

    def after_execute(state: TurnState) -> Literal["correct", "choose"]:
        return "choose" if "second" in state or state["trigger"] is None else "correct"

    def correct(state: TurnState) -> dict[str, Any]:
        ti, first, trigger = state["turn_input"], state["first"], state["trigger"]
        assert trigger is not None
        prompt = deps.corrector.build(deps.prompt(ti), first.sql, trigger, state["message"])
        try:
            text, call = deps.client.generate(prompt)
        except ContextOverflow:
            return {"overflow": True}
        return {"correction_call": call, "correction_text": text, "pending_sql": extract_sql(text)}

    def after_correct(state: TurnState) -> Literal["execute", "choose"]:
        return "choose" if state.get("overflow") else "execute"

    def choose(state: TurnState) -> dict[str, Any]:
        first, trigger = state["first"], state["trigger"]
        if trigger is None:
            return {"turn": AgenticTurn(first, None, first.sql, FinalReason.FIRST_OK)}
        if state.get("overflow"):
            dropped = Attempt("", Execution(ok=False, error=OVERFLOW), False)
            step = CorrectionStep(trigger, state["message"], dropped)
            return {"turn": AgenticTurn(first, step, first.sql, FinalReason.KEPT_FIRST_CORRECTION_OVERFLOW)}
        step = CorrectionStep(trigger, state["message"], state["second"])
        final_sql, reason = choose_final(first, step)
        return {"turn": AgenticTurn(first, step, final_sql, reason)}

    graph = StateGraph(TurnState)
    graph.add_node("generate", generate)
    graph.add_node("execute", execute)
    graph.add_node("correct", correct)
    graph.add_node("choose", choose)
    graph.add_edge(START, "generate")
    graph.add_edge("generate", "execute")
    graph.add_conditional_edges("execute", after_execute, {"correct": "correct", "choose": "choose"})
    graph.add_conditional_edges("correct", after_correct, {"execute": "execute", "choose": "choose"})
    graph.add_edge("choose", END)
    return graph.compile()
