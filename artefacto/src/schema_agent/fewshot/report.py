# ruff: noqa: E501
"""Exploratory fewshot tuning report and power from stored turn records (007, US2)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from schema_agent.fewshot.errors import selection_error, value_error
from schema_agent.gate.measures import Metric, by_dialogue, cost_per_turn, dialogue_ratio, paired, pct
from schema_agent.gate.report import RunData
from schema_agent.gate.stats import PairedBootstrap, PowerCalculator
from schema_agent.models import TurnRecord
from schema_agent.scale.ratio import token_ratio, turn_input_tokens

VARIANTS = {"ej1": "V1", "ej2": "V2", "ej3": "V3"}


def _keys(records: Sequence[TurnRecord]) -> list[tuple[int, int]]:
    keys = [(r.dialogue_index, r.turn) for r in records]
    if len(keys) != len(set(keys)):
        raise ValueError("una ejecución tiene turnos duplicados")
    return sorted(keys)


def validate_pair(base: RunData, module: RunData) -> tuple[str, str]:
    """Validate an 007 variant or values pair and return (kind, variant)."""
    b, m = base.run, module.run
    if b.state != "completed" or m.state != "completed":
        raise ValueError("las dos ejecuciones deben estar completas")
    arms = ("A-min-estado-col", "A-min")
    kind = "variant"
    suffix = ""
    for arm in arms:
        if b.config == arm and m.config.startswith(arm + "-"):
            suffix = m.config.removeprefix(arm + "-")
            break
        if b.config.startswith(arm + "-") and m.config == b.config + "v":
            suffix = b.config.removeprefix(arm + "-")
            kind = "values"
            break
    if kind == "values":
        if suffix not in VARIANTS:
            raise ValueError("par de valores inválido")
        variant = VARIANTS[suffix]
    else:
        if suffix.endswith("v"):
            suffix = suffix[:-1]
        if suffix not in VARIANTS:
            raise ValueError("el par debe ser del mismo brazo y variante")
        variant = VARIANTS[suffix]
    if b.sample != m.sample:
        raise ValueError("las ejecuciones usan muestras distintas")
    if (b.model, b.model_version) != (m.model, m.model_version):
        raise ValueError("las ejecuciones usan modelos distintos")
    if public_data(b.data) != public_data(m.data):
        raise ValueError("las ejecuciones usan raíces de datos distintas")
    if _keys(base.records) != _keys(module.records):
        raise ValueError("las ejecuciones no tienen los mismos (diálogo, turno)")
    return kind, variant


def public_data(data: Mapping[str, Any]) -> dict[str, Any]:
    """Datos de la raíz sin la ruta local (los informes van a `resultados/`; test_no_secrets)."""
    return {k: v for k, v in data.items() if k != "root"}


def _percentage(hits: int, total: int) -> float:
    return round(100.0 * hits / total, 4) if total else 0.0


def _metrics(records: Sequence[TurnRecord], con_subesquema: bool) -> dict[str, Any]:
    grouped = by_dialogue(records)
    n = len(records)
    later = [r for r in records if r.turn >= 2]
    positions = {str(i): [r for r in records if r.turn == i] for i in range(1, 5)}
    positions["≥5"] = [r for r in records if r.turn >= 5]
    calls = [c for r in records for c in r.output.llm_calls]
    details = [r.output.details.get("fewshot") or {} for r in records]
    stages: dict[str, int] = {}
    for detail in details:
        for fix in detail.get("value_fixes") or []:
            if fix.get("status") == "replaced":
                stage = str(fix.get("stage"))
                stages[stage] = stages.get(stage, 0) + 1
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
        "latency_s_per_turn": round(
            (sum(c.latency_s for c in calls) + sum(d.get("latency_ms", 0) / 1000 for d in details)) / n, 6
        )
        if n
        else 0.0,
        "cost_per_turn_usd": round(cost_per_turn(records), 8),
        "selection_error_pct": _percentage(sum(selection_error(r, con_subesquema) for r in later), len(later)),
        "value_error_pct": _percentage(sum(value_error(r) for r in later), len(later)),
        "replaced_literals_by_stage": dict(sorted(stages.items())),
        "short_retrievals": sum(bool((d.get("retrieval") or {}).get("short")) for d in details),
    }


class FewshotTuningReport:
    """Build the exploratory report from paired complete runs; no model or database access."""

    def __init__(self, resamples: int = 10_000, seed: int = 2026) -> None:
        self.bootstrap = PairedBootstrap(resamples=resamples, seed=seed)

    def build(self, runs: Sequence[tuple[RunData, RunData]]) -> dict[str, Any]:
        if not runs:
            raise ValueError("se necesita al menos un par de ejecuciones")
        seen: set[tuple[str, str, str]] = set()
        configs: dict[str, RunData] = {}
        pair_data: dict[str, dict[str, Any]] = {}
        reference = runs[0][0].run
        for base, module in runs:
            kind, variant = validate_pair(base, module)
            arm = "A-min-estado-col" if base.run.config.startswith("A-min-estado-col") else "A-min"
            key = (arm, kind, variant)
            if key in seen:
                raise ValueError("par repetido")
            seen.add(key)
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
            interval = self.bootstrap.interval(
                paired(by_dialogue(base.records), by_dialogue(module.records), Metric.EX)
            )
            pair_data[f"{arm}:{kind}:{variant}"] = {
                "without": base.run.run_id,
                "with": module.run.run_id,
                "kind": kind,
                "variant": variant,
                "delta_ex": interval.to_dict(),
            }
        metrics = {
            name: _metrics(item.records, name.startswith("A-min-estado-col")) for name, item in sorted(configs.items())
        }
        e2 = [
            name
            for name in configs
            if name.startswith("A-min-estado-col-ej")
            and not name.endswith("v")
            and any(p["kind"] == "variant" and p["with"] == configs[name].run.run_id for p in pair_data.values())
        ]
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
        values_decision = "sin_medir"
        if chosen:
            value_pair = pair_data.get(f"A-min-estado-col:values:{chosen['variant']}")
            if value_pair:
                values_decision = "entra" if value_pair["delta_ex"]["diff_pp"] >= 0 else "no_entra"
        ratios: dict[str, float] = {}
        for suffix in VARIANTS:
            ag, e2name = f"A-min-{suffix}", f"A-min-estado-col-{suffix}"
            if ag in configs and e2name in configs:
                ratios[suffix] = round(token_ratio(configs[ag].records, configs[e2name].records), 6)
        return {
            "exploratory": True,
            "sample": dict(reference.sample),
            "model": reference.model,
            "data": public_data(reference.data),
            "runs": {name: item.run.run_id for name, item in sorted(configs.items())},
            "metrics": metrics,
            "pairs": dict(sorted(pair_data.items())),
            "token_ratio_ag_e2_over_ag": ratios,
            "selected_variant": chosen,
            "values_decision": values_decision,
        }

    @staticmethod
    def markdown(report: Mapping[str, Any]) -> str:
        lines = [
            "# Ajuste de ejemplos resueltos (007)",
            "",
            "Exploratorio; sin veredicto.",
            "",
            f"Muestra `{report['sample'].get('path')}` (SHA-256 `{report['sample'].get('sha256')}`); modelo `{report['model']}`; nivel `{report['data'].get('level') or 'original'}` (tables SHA-256 `{report['data'].get('tables_sha256', '')}`).",
            "",
            "| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | entrada/turno | salida/turno | llamadas/turno | latencia s/turno | USD/turno | selección % | valores % | literales sustituidos | recuperaciones cortas |",
            "|---|" + "---:|" * 12,
        ]
        for name, x in report["metrics"].items():
            lines.append(
                f"| {name} | {x['ex_t2_pct']:.2f} | {x['qm_t2_pct']:.2f} | {x['im_pct']:.2f} | {x['input_tokens_per_turn']:.2f} | {x['output_tokens_per_turn']:.2f} | {x['calls_per_turn']:.2f} | {x['latency_s_per_turn']:.4f} | {x['cost_per_turn_usd']:.6f} | {x['selection_error_pct']:.2f} | {x['value_error_pct']:.2f} | {sum(x['replaced_literals_by_stage'].values())} | {x['short_retrievals']} |"
            )
        lines += ["", "## Literales sustituidos por etapa", ""]
        for name, x in report["metrics"].items():
            lines.append(f"- {name}: {x['replaced_literals_by_stage']}.")
        lines += ["", "## EX por posición", ""]
        for name, x in report["metrics"].items():
            positions = ", ".join(f"{p}: {v['pct']:.2f} % (n={v['n']})" for p, v in x["ex_by_turn"].items())
            lines.append(f"- {name}: {positions}")
        lines += ["", "## Pares", ""]
        for name, x in report["pairs"].items():
            d = x["delta_ex"]
            lines.append(
                f"- {name} ({x['kind']}): ΔEX t ≥ 2 {d['diff_pp']:+.2f} pp (IC 95 % {d['low_pp']:+.2f}; {d['high_pp']:+.2f}); n={d['n_dialogues']}; `{x['without']}` → `{x['with']}`."
            )
        if report["token_ratio_ag_e2_over_ag"]:
            lines += [
                "",
                "Razón de tokens de entrada Ag+E2 / Ag: "
                + ", ".join(f"{k} {v:.4f}" for k, v in report["token_ratio_ag_e2_over_ag"].items())
                + ".",
            ]
        chosen = report["selected_variant"]
        lines += [
            "",
            f"Variante elegida: {chosen['variant']} ({chosen['config']})."
            if chosen
            else "Variante elegida: pendiente de Ag+E2.",
            f"Búsqueda de valores: {report['values_decision']}.",
        ]
        return "\n".join(lines) + "\n"


class FewshotPower:
    """Gate size for a two percentage point target, based on the paired tuning SE."""

    def __init__(self, resamples: int = 10_000, seed: int = 2026) -> None:
        self.bootstrap = PairedBootstrap(resamples=resamples, seed=seed)
        self.calculator = PowerCalculator(target_pp=2.0, factor=2.80, min_n=200)

    def build(self, base: RunData, module: RunData, capacity: int = 1018) -> dict[str, Any]:
        kind, _ = validate_pair(base, module)
        if kind != "variant" or base.run.config != "A-min-estado-col":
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
