"""Exploratory inheritance tuning report and power from stored turn records (006, US2)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from schema_agent.gate.measures import Metric, by_dialogue, cost_per_turn, dialogue_ratio, paired, pct
from schema_agent.gate.report import RunData
from schema_agent.gate.stats import PairedBootstrap, PowerCalculator
from schema_agent.inherit.heritage import overinherited, underinherited
from schema_agent.models import TurnRecord
from schema_agent.scale.ratio import token_ratio, turn_input_tokens

VARIANTS = {"r1": "V1", "r2": "V2", "r3": "V3"}


def _keys(records: Sequence[TurnRecord]) -> list[tuple[int, int]]:
    keys = [(r.dialogue_index, r.turn) for r in records]
    if len(keys) != len(set(keys)):
        raise ValueError("una ejecución tiene turnos duplicados")
    return sorted(keys)


def validate_pair(base: RunData, module: RunData) -> str:
    """Require the same arm, sample, model, data root, and dialogue/turn keys."""
    b, m = base.run, module.run
    if b.state != "completed" or m.state != "completed":
        raise ValueError("las dos ejecuciones deben estar completas")
    suffix = m.config.removeprefix(b.config + "-")
    if m.config != b.config + "-" + suffix or suffix not in VARIANTS or b.config not in {"A-min", "A-min-estado-col"}:
        raise ValueError("la ejecución con módulo debe ser -r{k} del mismo brazo")
    if b.sample != m.sample:
        raise ValueError("las ejecuciones usan muestras distintas")
    if (b.model, b.model_version) != (m.model, m.model_version):
        raise ValueError("las ejecuciones usan modelos distintos")
    if public_data(b.data) != public_data(m.data):
        raise ValueError("las ejecuciones usan raíces de datos distintas")
    if _keys(base.records) != _keys(module.records):
        raise ValueError("las ejecuciones no tienen los mismos (diálogo, turno)")
    return suffix


def public_data(data: Mapping[str, Any]) -> dict[str, Any]:
    """Datos de la raíz sin la ruta local (los informes van a `resultados/`; test_no_secrets)."""
    return {k: v for k, v in data.items() if k != "root"}


def _percentage(hits: int, total: int) -> float:
    return round(100.0 * hits / total, 4) if total else 0.0


def _metrics(records: Sequence[TurnRecord]) -> dict[str, Any]:
    grouped = by_dialogue(records)
    n = len(records)
    later = [r for r in records if r.turn >= 2]
    positions = {str(i): [r for r in records if r.turn == i] for i in range(1, 5)}
    positions["≥5"] = [r for r in records if r.turn >= 5]
    previous = {(r.dialogue_index, r.turn): r for r in records}
    over = sum(overinherited(r) for r in later)
    under = sum(underinherited(r, previous.get((r.dialogue_index, r.turn - 1))) for r in later)
    union = sum(overinherited(r) or underinherited(r, previous.get((r.dialogue_index, r.turn - 1))) for r in later)
    inherits = [r.output.details.get("inherit") or {} for r in later]
    # Fallo del módulo (spec, casos límite; FR-003): decisión que no sigue el formato, también en V2, donde el turno
    # se aplica con la decisión marcada como inválida. Un SQL previo no analizable no es fallo: no se aplica.
    failures = sum(
        d.get("skip_reason") == "invalid_decision" or (d.get("decision") or {}).get("valid") is False for d in inherits
    )
    calls = [c for r in records for c in r.output.llm_calls]
    return {
        "turns": n,
        "dialogues": len(grouped),
        "ex_t2_pct": _percentage(sum(r.ex for r in later), len(later)),
        "qm_t2_pct": pct(dialogue_ratio(recs, Metric.QM) for recs in grouped.values()),
        "im_pct": pct(dialogue_ratio(recs, Metric.IM) for recs in grouped.values()),
        "ex_by_turn": {
            k: {"n": len(rs), "pct": _percentage(sum(r.ex for r in rs), len(rs))} for k, rs in positions.items()
        },
        "input_tokens_per_turn": round(sum(turn_input_tokens(r) for r in records) / n, 4) if n else 0.0,
        "output_tokens_per_turn": round(sum(c.output_tokens for c in calls) / n, 4) if n else 0.0,
        "calls_per_turn": round(len(calls) / n, 4) if n else 0.0,
        "latency_s_per_turn": round(sum(c.latency_s for c in calls) / n, 6) if n else 0.0,
        "cost_per_turn_usd": round(cost_per_turn(records), 8),
        "application_rate_pct": _percentage(sum(bool(d.get("applied")) for d in inherits), len(later)),
        "failure_rate_pct": _percentage(failures, len(later)),
        "heritage_over_pct": _percentage(over, len(later)),
        "heritage_under_pct": _percentage(under, len(later)),
        "heritage_union_pct": _percentage(union, len(later)),
        "heritage_counts": {"over": over, "under": under, "union": union, "turns_t2": len(later)},
    }


class TuningReport:
    """Build the exploratory report from paired complete runs; no model or database access."""

    def __init__(self, resamples: int = 10_000, seed: int = 2026) -> None:
        self.bootstrap = PairedBootstrap(resamples=resamples, seed=seed)

    def build(self, runs: Sequence[tuple[RunData, RunData]]) -> dict[str, Any]:
        if not runs:
            raise ValueError("se necesita al menos un par de ejecuciones")
        suffixes: set[tuple[str, str]] = set()
        configs: dict[str, RunData] = {}
        pair_data: dict[str, dict[str, Any]] = {}
        reference = runs[0][0].run
        for base, module in runs:
            variant = validate_pair(base, module)
            arm = base.run.config
            key = (arm, variant)
            if key in suffixes:
                raise ValueError("par repetido")
            suffixes.add(key)
            if (base.run.sample, base.run.model, base.run.model_version, public_data(base.run.data)) != (
                reference.sample,
                reference.model,
                reference.model_version,
                public_data(reference.data),
            ):
                raise ValueError("los pares no comparten muestra, modelo y raíz")
            for item in (base, module):
                old = configs.get(item.run.config)
                if old is not None and (old.run.run_id != item.run.run_id or _keys(old.records) != _keys(item.records)):
                    raise ValueError("una configuración aparece en ejecuciones distintas")
                configs[item.run.config] = item
            pairs = paired(by_dialogue(base.records), by_dialogue(module.records), Metric.EX)
            interval = self.bootstrap.interval(pairs)
            pair_data[f"{arm}:{variant}"] = {
                "without": base.run.run_id,
                "with": module.run.run_id,
                "variant": VARIANTS[variant],
                "delta_ex": interval.to_dict(),
            }

        metrics = {name: _metrics(item.records) for name, item in sorted(configs.items())}
        e2 = [name for name in metrics if name.startswith("A-min-estado-col-r")]
        chosen: dict[str, Any] | None = None
        if e2:
            top = max(metrics[name]["ex_t2_pct"] for name in e2)
            eligible = [name for name in e2 if top - metrics[name]["ex_t2_pct"] <= 1.0 + 1e-9]
            name = min(eligible, key=lambda x: (metrics[x]["input_tokens_per_turn"], -metrics[x]["ex_t2_pct"], x))
            chosen = {
                "config": name,
                "variant": VARIANTS[name.rsplit("-", 1)[1]],
                "ex_t2_pct": metrics[name]["ex_t2_pct"],
            }

        ratios: dict[str, float] = {}
        for variant in VARIANTS:
            ag, e2name = f"A-min-{variant}", f"A-min-estado-col-{variant}"
            if ag in configs and e2name in configs:
                ratios[variant] = round(token_ratio(configs[ag].records, configs[e2name].records), 6)
        return {
            "exploratory": True,
            "sample": dict(reference.sample),
            "model": reference.model,
            "data": public_data(reference.data),
            "runs": {name: item.run.run_id for name, item in sorted(configs.items())},
            "metrics": metrics,
            "pairs": {name: value for name, value in sorted(pair_data.items())},
            "token_ratio_ag_e2_over_ag": ratios,
            "selected_variant": chosen,
        }

    @staticmethod
    def markdown(report: Mapping[str, Any]) -> str:
        lines = [
            "# Ajuste de restricciones heredadas (006)",
            "",
            "Exploratorio; sin veredicto.",
            "",
            f"Muestra `{report['sample'].get('path')}` (SHA-256 `{report['sample'].get('sha256')}`); "
            f"modelo `{report['model']}`; nivel `{report['data'].get('level') or 'original'}` "
            f"(tables SHA-256 `{report['data'].get('tables_sha256', '')}`).",
            "",
            "| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | entrada/turno | salida/turno | llamadas/turno | "
            "latencia s/turno | USD/turno | aplicación % | fallo % | sobra % | omite % | unión % |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for name, x in report["metrics"].items():
            lines.append(
                f"| {name} | {x['ex_t2_pct']:.2f} | {x['qm_t2_pct']:.2f} | {x['im_pct']:.2f} | "
                f"{x['input_tokens_per_turn']:.2f} | {x['output_tokens_per_turn']:.2f} | {x['calls_per_turn']:.2f} | "
                f"{x['latency_s_per_turn']:.4f} | {x['cost_per_turn_usd']:.6f} | {x['application_rate_pct']:.2f} | "
                f"{x['failure_rate_pct']:.2f} | {x['heritage_over_pct']:.2f} | {x['heritage_under_pct']:.2f} | "
                f"{x['heritage_union_pct']:.2f} |"
            )
        lines += ["", "## EX por posición", ""]
        for name, x in report["metrics"].items():
            positions = ", ".join(f"{p}: {v['pct']:.2f} % (n={v['n']})" for p, v in x["ex_by_turn"].items())
            lines.append(f"- {name}: {positions}")
        lines += ["", "## Pares", ""]
        for name, x in report["pairs"].items():
            d = x["delta_ex"]
            lines.append(
                f"- {name}: ΔEX t ≥ 2 {d['diff_pp']:+.2f} pp (IC 95 % {d['low_pp']:+.2f}; {d['high_pp']:+.2f}); "
                f"n={d['n_dialogues']}; `{x['without']}` → `{x['with']}`."
            )
        if report["token_ratio_ag_e2_over_ag"]:
            lines += [
                "",
                "Razón de tokens de entrada Ag+E2 + módulo / Ag + módulo: "
                + ", ".join(f"{k} {v:.4f}" for k, v in report["token_ratio_ag_e2_over_ag"].items())
                + ".",
            ]
        chosen = report["selected_variant"]
        choice = (
            f"Variante elegida: {chosen['variant']} ({chosen['config']})."
            if chosen
            else "Variante elegida: pendiente de Ag+E2."
        )
        lines += ["", choice]
        return "\n".join(lines) + "\n"


class InheritPower:
    """Gate size for a two percentage point target, based on the paired tuning SE."""

    def __init__(self, resamples: int = 10_000, seed: int = 2026) -> None:
        self.bootstrap = PairedBootstrap(resamples=resamples, seed=seed)
        self.calculator = PowerCalculator(target_pp=2.0, factor=2.80, min_n=200)

    def build(self, base: RunData, module: RunData, capacity: int = 1018) -> dict[str, Any]:
        validate_pair(base, module)
        if base.run.config != "A-min-estado-col":
            raise ValueError("la potencia requiere un par Ag+E2")
        interval = self.bootstrap.interval(paired(by_dialogue(base.records), by_dialogue(module.records), Metric.EX))
        result = self.calculator.n_for(interval.se_pp, interval.n_dialogues, capacity)
        table = [
            {"n": n, "mdd_pp": round(self.calculator.mdd(interval.se_pp, interval.n_dialogues, n), 4)}
            for n in range(min(self.calculator.min_n, capacity), capacity + 1)
        ]
        return {
            "runs": {"without": base.run.run_id, "with": module.run.run_id},
            "tuning_delta_ex": interval.to_dict(),
            "se_aj_pp": round(interval.se_pp, 4),
            "n_aj": interval.n_dialogues,
            "target_pp": self.calculator.target_pp,
            "factor": self.calculator.factor,
            "capacity": capacity,
            "table": table,
            "recommended_n": result.n,
            "required_n": result.required_n,
            "mdd_at_recommended_pp": round(result.mdd_pp, 4),
            "feasible": result.feasible,
            "recomendacion": "decision_autora" if interval.diff_pp <= 0 else "ejecutar_compuerta",
        }
