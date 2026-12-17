"""Entidades del arnés (specs/002-mvp-arnes/data-model.md), con serialización a JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from typing import Any, ClassVar, Literal

Split = Literal["train", "dev"]
TurnStatus = Literal["ok", "empty_sql", "context_overflow"]
RunState = Literal[
    "planned",
    "running",
    "completed",
    "stopped_budget",
    "stopped_error",
    "interrupted",
    "cancelled",
]
TURN_GROUPS = ("1", "2", "3", "4", ">4")
MAX_ROWS = 100


def turn_group(turn: int) -> str:
    """Grupo oficial de turno: 1..4 o >4 (aclaración 2)."""
    if turn < 1:
        raise ValueError(f"turno inválido: {turn}")
    return str(turn) if turn <= 4 else ">4"


class JsonMixin:
    """`to_dict`/`to_json` y `from_dict` para dataclasses anidadas."""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)  # type: ignore[call-overload]

    def to_json(self, **kw: Any) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kw)

    @classmethod
    def from_dict(cls, data: dict[str, Any]):
        known = {f.name for f in fields(cls)}  # type: ignore[arg-type]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class Dialogue(JsonMixin):
    split: Split
    index: int
    db_id: str
    questions: list[str]
    gold_sql: list[str]

    def __post_init__(self) -> None:
        if self.split not in ("train", "dev"):
            raise ValueError(f"split inválido: {self.split}")
        if len(self.questions) != len(self.gold_sql):
            raise ValueError("questions y gold_sql deben tener la misma longitud")

    @property
    def n_turns(self) -> int:
        return len(self.questions)


@dataclass
class TurnInput(JsonMixin):
    turn: int
    previous_questions: list[str]
    previous_predicted_sql: list[str]  # nunca las de referencia (FR-005)
    question: str
    schema_ddl: str
    db_id: str

    def __post_init__(self) -> None:
        if self.turn < 1:
            raise ValueError(f"turno inválido: {self.turn}")
        if len(self.previous_questions) != self.turn - 1:
            raise ValueError("previous_questions debe tener turn-1 elementos")
        if len(self.previous_predicted_sql) != self.turn - 1:
            raise ValueError("previous_predicted_sql debe tener turn-1 elementos")


@dataclass
class Retry(JsonMixin):
    error: str
    wait_s: float


@dataclass
class LLMCall(JsonMixin):
    model: str
    model_version: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    cost_usd: float
    retries: list[Retry] = field(default_factory=list)
    finish_reason: str = ""  # vacío en registros anteriores a T063

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LLMCall:
        d = dict(data)
        d["retries"] = [Retry(**r) for r in d.get("retries", [])]
        return super().from_dict(d)


@dataclass
class ConfigOutput(JsonMixin):
    sql: str  # puede ser vacía
    raw_response: str
    llm_calls: list[LLMCall] = field(default_factory=list)
    # S2 (R9): estado, traza y subesquema del turno; vacío en P y en los registros de S1
    details: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ConfigOutput:
        return cls(
            sql=data["sql"],
            raw_response=data["raw_response"],
            llm_calls=[LLMCall.from_dict(c) for c in data.get("llm_calls", [])],
            details=dict(data.get("details", {})),
        )

    def totals(self, with_retries: bool = True) -> dict[str, float]:
        """Tokens, coste y reintentos del turno, sumados sobre sus llamadas al modelo."""
        c = self.llm_calls
        out = {
            "input_tokens": sum(x.input_tokens for x in c),
            "output_tokens": sum(x.output_tokens for x in c),
            "usd": sum(x.cost_usd for x in c),
        }
        if with_retries:
            out["retries"] = sum(len(x.retries) for x in c)
        return out


@dataclass
class Execution(JsonMixin):
    ok: bool
    rows: list[list[Any]] = field(default_factory=list)  # ≤ 100
    error: str | None = None
    elapsed_s: float = 0.0
    timed_out: bool = False

    def __post_init__(self) -> None:
        self.rows = [list(r) for r in self.rows[:MAX_ROWS]]


@dataclass
class TurnRecord(JsonMixin):
    run_id: str
    dialogue_index: int
    db_id: str
    turn: int
    input: dict[str, Any]  # TurnInput sin schema_ddl, con schema_sha256
    output: ConfigOutput
    gold_sql: str
    execution: Execution
    status: TurnStatus
    qm: int
    ex: int
    qm_parse_failed: bool = False
    turn_group: str = ""

    def __post_init__(self) -> None:
        if self.status not in ("ok", "empty_sql", "context_overflow"):
            raise ValueError(f"status inválido: {self.status}")
        if self.qm not in (0, 1) or self.ex not in (0, 1):
            raise ValueError("qm y ex deben ser 0 o 1")
        if not self.turn_group:
            self.turn_group = turn_group(self.turn)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TurnRecord:
        d = dict(data)
        d["output"] = ConfigOutput.from_dict(d["output"])
        d["execution"] = Execution.from_dict(d["execution"])
        return super().from_dict(d)


@dataclass
class Run(JsonMixin):
    run_id: str
    config: str
    config_version: str
    prompt_sha256: str
    model: str
    model_version: str
    decoding: dict[str, Any]
    sample: dict[str, Any]  # {"path", "sha256", "split", "seed"}
    budget_usd: float
    estimated_cost_usd: float
    estimated_cost_upper_usd: float
    spent_usd: float
    started_at: str
    updated_at: str
    state: RunState
    eval_code: dict[str, str] = field(default_factory=lambda: {"repo": "test-suite-sql-eval", "commit": "e97acc5"})
    # S2 (R9, R11): huella de config/estado.toml (vacía en P y A0) y registro previo {path, sha256, commit} o vacío
    params_sha256: str = ""
    prereg: dict[str, str] = field(default_factory=dict)
    # S3 (004/FR-018): coste de las llamadas de turnos que no llegaron a registrarse (ya incluido en spent_usd)
    partial_turn_usd: float = 0.0
    # S3 (004, R12): versiones de dependencias que fijan el comportamiento de la configuración (p. ej., langgraph)
    deps: dict[str, str] = field(default_factory=dict)
    # S4 (005, R2): raíz de datos {level, root, tables_sha256}; vacío = copia de SParC sin ampliar
    data: dict[str, str] = field(default_factory=dict)

    TRANSITIONS: ClassVar[dict[str, set[str]]] = {
        "planned": {"running", "cancelled"},
        "running": {"completed", "stopped_budget", "stopped_error", "interrupted"},
        "stopped_budget": {"running"},
        "stopped_error": {"running"},
        "interrupted": {"running"},
        "completed": set(),
        "cancelled": set(),
    }

    def transition(self, new_state: RunState) -> None:
        if new_state not in self.TRANSITIONS[self.state]:
            raise ValueError(f"transición no permitida: {self.state} → {new_state}")
        self.state = new_state


@dataclass
class Score(JsonMixin):
    correct: int
    total: int
    pct: float


SPARC_CONTAMINATION = (
    "Posible contaminación: SParC es público desde 2019 y pudo formar parte de los datos de "
    "entrenamiento del modelo; las cifras pueden sobrestimar su desempeño."
)


@dataclass
class MetricsSummary(JsonMixin):
    qm: Score
    im: Score
    ex: Score
    by_turn_group: dict[str, dict[str, Any]]  # grupo → {qm, ex, n_turns}
    cost: dict[str, Any]
    run: dict[str, Any]
    counts: dict[str, int]
    limitations: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if SPARC_CONTAMINATION not in self.limitations:
            self.limitations.insert(0, SPARC_CONTAMINATION)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MetricsSummary:
        d = dict(data)
        for k in ("qm", "im", "ex"):
            d[k] = Score.from_dict(d[k])
        return super().from_dict(d)
