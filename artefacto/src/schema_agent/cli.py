"""Orden `arnes` (contracts/cli.md)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from schema_agent.paths import ARTEFACTO


def cmd_fewshot_bank(args, embedder=None) -> int:
    """Prepare the example and sample vectors under a separate explicit budget."""
    import json

    from schema_agent.data.sparc import load_dialogues
    from schema_agent.fewshot.bank import ExampleBank
    from schema_agent.fewshot.retrieval import TASK, ExampleRetriever
    from schema_agent.fewshot.types import FewshotVariant
    from schema_agent.llm.client import BudgetExceeded, cost_usd
    from schema_agent.paths import RUNS
    from schema_agent.posthoc.embeddings import BATCH, DIMENSIONS, MODEL, CachedEmbedder, gemini_call

    if args.budget_usd < 0:
        print("error: --budget-usd must be nonnegative", file=sys.stderr)
        return 2
    samples = [Path(path) for path in args.sample]
    bank = ExampleBank.default()  # R1: only the tuning sample is excluded; --sample only adds questions
    texts: list[str] = []
    for variant in (FewshotVariant.V1, FewshotVariant.V3):
        # The embedder is used only to enumerate texts here; no vectors are requested.
        retriever = ExampleRetriever(bank, embedder, variant)  # type: ignore[arg-type]
        texts.extend(retriever.texts())
    for sample in samples:
        data = json.loads(sample.read_text(encoding="utf-8"))
        indices = {int(row["index"]) for row in data["dialogues"]}
        for dialogue in load_dialogues(data.get("split", "train"), args.data_root):
            if dialogue.index not in indices:
                continue
            for i, question in enumerate(dialogue.questions):
                texts.append(question)
                if i:
                    texts.append(f"{dialogue.questions[i - 1]} | {question}")
    texts = list(dict.fromkeys(texts))
    cache_path = RUNS / "cache" / "ejemplos.jsonl"
    keys: set[str] = set()
    if cache_path.exists():
        keys = {json.loads(line)["key"] for line in cache_path.read_text(encoding="utf-8").splitlines()}
    missing = [t for t in texts if CachedEmbedder._key(t, TASK) not in keys]
    upper = sum(
        cost_usd(MODEL, sum(len(t) // 2 + 1 for t in missing[i : i + BATCH]), 0) for i in range(0, len(missing), BATCH)
    )
    print(
        f"bank: {bank.dialogue_count} dialogues, {len(bank.items)} turns, {bank.database_count} databases; "
        f"sha256 {bank.sha256}"
    )
    print(f"vectors: {len(texts)} texts, {len(missing)} missing; upper cost ${upper:.6f} (dimension {DIMENSIONS})")
    if not missing:
        return 0
    if upper > args.budget_usd:
        print("error: upper cost exceeds --budget-usd", file=sys.stderr)
        return 2
    if not args.yes and input("Compute missing vectors? [y/N] ").strip().lower() not in ("y", "yes"):
        return 1
    try:
        worker = embedder if embedder is not None else CachedEmbedder(gemini_call(), cache_path, args.budget_usd)
        worker.embed(texts, TASK)
    except BudgetExceeded as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def cmd_groups(args) -> int:
    from schema_agent.data.groups import Group, read_groups, write_or_check_groups
    from schema_agent.data.sample import SampleMismatch

    try:
        path, created = write_or_check_groups(args.seed)
    except SampleMismatch as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    g = read_groups(path)
    print(f"grupos {'escritos' if created else 'comprobados (idénticos)'}: {path.relative_to(path.parents[2])}")
    for group in Group:
        c = g.capacity[group]
        print(f"  {group.value}: {len(g.groups[group])} bases, {c['n4plus']} diálogos de ≥ 4 turnos, {c['n3']} de 3")
    return 0


RESCUE_ROOT = ARTEFACTO.parent / "datos_externos" / "sparc_ampliado_rescate"
DEV_ROOT = ARTEFACTO.parent / "datos_externos" / "sparc_ampliado_dev"
COSQL_SOURCE = ARTEFACTO.parent / "datos_externos" / "cosql" / "raiz"
COSQL_ROOT = ARTEFACTO.parent / "datos_externos" / "cosql_ampliado"


def cmd_enlarge(args) -> int:
    """Construye (o solo comprueba) la raíz de un nivel para las bases de los grupos de ajuste y confirmación y
    comprueba el SQL de referencia de todos sus diálogos de train (005, FR-001–FR-003; contracts/cli.md)."""
    import json
    import shutil

    from schema_agent.data.sparc import load_dialogues
    from schema_agent.paths import RESULTADOS
    from schema_agent.runlog.store import atomic_write
    from schema_agent.scale.enlarge import SchemaEnlarger, pool_from_groups
    from schema_agent.scale.goldcheck import GoldCheck
    from schema_agent.scale.levels import data_root

    pool = pool_from_groups()
    targets, root, out = pool, data_root(args.level), RESULTADOS / "ampliacion" / args.level
    if args.targets == "rescue":
        # Exploración tras la compuerta: bases del grupo de rescate (no vistas), con distracciones de las mismas bases
        # fuente, en una raíz aparte; la raíz del registro previo no se toca.
        groups = json.loads((RESULTADOS / "muestras" / "s2_grupos_s2026.json").read_text(encoding="utf-8"))["groups"]
        targets = tuple(sorted(groups["rescue"]))
        root = RESCUE_ROOT / args.level
        out = RESULTADOS / "ampliacion" / f"rescate_{args.level}"
    split = "train"
    if args.targets == "dev":
        # Confirmación final de A-min-estado-col (R20): bases de SParC dev, con distracciones de las mismas bases
        # fuente de train, en una raíz aparte; la raíz del registro previo no se toca.
        split = "dev"
        targets = tuple(sorted({d.db_id for d in load_dialogues("dev")}))
        root = DEV_ROOT / args.level
        out = RESULTADOS / "ampliacion" / f"dev_{args.level}"
    source = None
    if args.targets == "cosql":
        # Gate de A-min-estado-col en datos independientes (R21): CoSQL train (CC BY-SA 4.0), mismas bases que SParC
        # train y mismas bases fuente; raíz aparte.
        source = COSQL_SOURCE
        targets = tuple(sorted({d.db_id for d in load_dialogues("train", source)}))
        root = COSQL_ROOT / args.level
        out = RESULTADOS / "ampliacion" / f"cosql_{args.level}"
    try:
        if args.check_only:
            manifest = json.loads((root / "manifiesto.json").read_text(encoding="utf-8"))
        else:
            manifest = SchemaEnlarger(source, out_base=root.parent).build(args.level, targets)
    except (ValueError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    dbs = manifest["dbs"]
    print(
        f"nivel {args.level}: {len(dbs)} bases · {sum(len(d['added']) for d in dbs)} tablas de distracción · "
        f"{sum(len(d['truncated']) for d in dbs)} truncadas a {manifest['row_cap']} filas"
    )
    wanted = set(targets)
    dialogues = [d for d in load_dialogues(split, source) if d.db_id in wanted]
    report = GoldCheck(source, root).run(args.level, dialogues)
    out.mkdir(parents=True, exist_ok=True)
    atomic_write(out / "manifiesto.json", json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
    atomic_write(out / "comprobacion.json", json.dumps(report.to_dict(), indent=1) + "\n")
    print(
        f"comprobación: {report.turns_checked} turnos de {report.dialogues} diálogos · diferencias "
        f"{report.mismatches} · errores en la original {report.errors_original}, en la ampliada "
        f"{report.errors_enlarged}"
    )
    if report.mismatches:
        if not args.check_only:
            shutil.rmtree(root)  # una raíz con diferencias no se deja (contracts/ampliacion.md, garantía 4)
        print("error: el SQL de referencia cambia de resultado en la base ampliada", file=sys.stderr)
        return 1
    return 0


def cmd_sample(args) -> int:
    from schema_agent.data.sample import SampleMismatch, write_or_check, write_or_check_group

    if args.group and args.split != "train":
        print("error: los grupos de S2 solo existen en train", file=sys.stderr)
        return 2
    if args.exclude and not args.group:
        print("error: --exclude exige --group (muestra de un grupo de bases)", file=sys.stderr)
        return 2
    try:
        if args.group:
            path, created = write_or_check_group(args.group, args.n, args.seed, exclude=args.exclude)
        else:
            path, created = write_or_check(args.split, args.n, args.seed)
    except (SampleMismatch, FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    from schema_agent.data.sample import read_sample

    s = read_sample(path)
    turns = sum(d["n_turns"] for d in s.dialogues)
    verb = "escrita" if created else "comprobada (idéntica)"
    print(f"muestra {verb}: {path.relative_to(path.parents[2])}")
    print(
        f"  {len(s.dialogues)} diálogos, {len({d['db_id'] for d in s.dialogues})} bases, {turns} turnos; "
        f"{s.split}.json sha256 {s.source_sha256[:12]}…"
    )
    return 0


def cmd_models(args) -> int:
    from schema_agent.llm.client import MissingApiKey

    print("simulado\t(local, sin clave; solo pruebas e interfaz)")
    try:
        from schema_agent.llm.gemini import list_models

        models = list_models()
    except MissingApiKey as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # error del proveedor; la clave nunca se imprime  # noqa: BLE001
        print(f"error al listar los modelos: {type(e).__name__}: {e}", file=sys.stderr)
        return 3
    for m in sorted(models, key=lambda m: m["name"]):
        print(
            f"{m['name']}\tversión {m['version']}\tentrada {m['input_token_limit']}\t"
            f"salida {m['output_token_limit']}\trazonamiento {m['thinking']}"
        )
    return 0


def _print_summary(summary, run, store) -> None:
    def pct(sc):
        return f"{sc.pct:5.1f} % ({sc.correct}/{sc.total})"

    print(f"\nejecución {run.run_id} · {run.config} · {run.model} ({run.model_version}) · estado {run.state}")
    print(f"  QM {pct(summary.qm)}   IM {pct(summary.im)}   EX {pct(summary.ex)}")
    print("  grupo de turno   QM        EX        n")
    for g, v in summary.by_turn_group.items():
        if v["n_turns"]:
            print(f"  {g:>14}   {v['qm']['pct']:5.1f} %   {v['ex']['pct']:5.1f} %   {v['n_turns']}")
    c = summary.cost
    print(f"  coste {c['usd']:.6f} USD · tokens entrada {c['input_tokens']}, salida {c['output_tokens']}")
    print(f"  incidencias {summary.counts}")
    print(f"  resumen: {store.summary_path.relative_to(store.summary_path.parents[2])}")


def _root(args) -> tuple[Path | None, dict[str, str]]:
    """Raíz de datos de `--level` o `--data-root` (005, R2) y su registro para `run.json`; sin opción, la copia de
    SParC por defecto y registro vacío."""
    from schema_agent.harness.runner import data_record
    from schema_agent.scale.levels import Level, data_root

    level = getattr(args, "level", None)
    if level and level != Level.original:
        root = data_root(level)
        if not (root / "tables.json").is_file():
            raise FileNotFoundError(f"no existe la raíz del nivel {level} ({root}); constrúyala con arnes enlarge")
        return root, data_record(level, root)
    if getattr(args, "data_root", None):
        root = Path(args.data_root)
        if not (root / "tables.json").is_file():
            raise FileNotFoundError(f"la raíz {root} no tiene tables.json")
        return root, data_record(None, root)
    return None, {}


def _root_flag(args) -> str:
    if getattr(args, "level", None):
        return f" --level {args.level}"
    return f" --data-root {args.data_root}" if getattr(args, "data_root", None) else ""


def _setup(args):
    """Muestra, diálogos, cliente y configuración comunes a `estimate` y `run`."""
    from schema_agent.harness.context import load_context

    root, _ = _root(args)
    return load_context(args.config, args.sample, args.model, root)


def _print_estimate(e, budget: float | None = None) -> None:
    print(
        f"estimación: {e.turns} turnos · entrada {e.input_tokens} tokens (contados; máx. {e.max_input_tokens} por "
        f"turno, ventana {e.context_window}) · salida ≈ {e.output_tokens} tokens"
    )
    if e.mean_tables:
        print(f"  esquema completo por turno: {e.mean_tables:.1f} tablas y {e.mean_columns:.1f} columnas de media")
    print(
        f"  coste estimado {e.usd:.6f} USD · cota superior {e.upper_usd:.6f} USD "
        f"(máx. {e.max_output_tokens} tokens de salida por turno)"
    )
    if e.with_correction_usd is not None:
        print(
            f"  con una corrección en cada turno {e.with_correction_usd:.6f} USD "
            f"(+{e.correction_input_tokens} tokens de entrada); la cota superior cuenta dos llamadas por turno"
        )
    if e.approximated_history:
        print("  aproximación: la entrada usa el SQL de referencia en lugar del historial predicho")
    if budget is not None:
        print(
            f"  límite de gasto {budget:.6f} USD"
            + ("" if e.upper_usd <= budget else " · la cota superior lo supera: la ejecución se detendrá si se alcanza")
        )


def _errors():
    from schema_agent.data.sample import SampleMismatch
    from schema_agent.llm.client import MissingApiKey, UnknownPrice

    return (SampleMismatch, FileNotFoundError, MissingApiKey, UnknownPrice, KeyError)


def cmd_estimate(args) -> int:
    from schema_agent.harness.estimate import estimate

    try:
        _, dialogues, client, config = _setup(args)
        e = estimate(config, client, dialogues, _root(args)[0])
    except _errors() as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    _print_estimate(e)
    return 0


def cmd_run(args) -> int:
    from schema_agent.runlog.lock import LockBusy

    if args.budget_usd <= 0:
        print("error: --budget-usd debe ser mayor que 0", file=sys.stderr)
        return 2
    lock_ctx = _LockContext()
    try:
        return _run(args, lock_ctx)
    except LockBusy as e:
        print(f"error: {e}", file=sys.stderr)
        return 4
    finally:
        lock_ctx.release()


class _LockContext:
    """Toma el bloqueo `runs/.lock` (FR-018) y lo libera al terminar, pase lo que pase."""

    def __init__(self):
        self.run_id: str | None = None

    def acquire(self, run_id: str) -> None:
        from schema_agent.runlog.lock import acquire

        acquire(run_id)
        self.run_id = run_id

    def release(self) -> None:
        from schema_agent.runlog.lock import release

        if self.run_id:
            release(self.run_id)


def _run(args, lock_ctx) -> int:
    from schema_agent.data.sparc import sha256_file
    from schema_agent.harness.estimate import estimate
    from schema_agent.harness.runner import (
        PreregError,
        RunStopped,
        allocate_run_id,
        check_prereg,
        new_run,
        resume_mismatches,
        run_dialogues,
    )
    from schema_agent.metrics.official import OfficialMetrics
    from schema_agent.runlog.store import RunStore

    try:  # antes de crear el cliente o la ejecución: sin registro previo válido no hay llamadas (R11)
        prereg = check_prereg(args.prereg, ARTEFACTO.parent) if args.prereg else {}
    except PreregError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if prereg:
        print(f"registro previo {prereg['path']} · commit {prereg['commit'][:12]} · sha256 {prereg['sha256'][:12]}")
    try:
        sample, dialogues, client, config = _setup(args)
        root, data = _root(args)
        if args.run_id:
            store = RunStore(args.run_id)
            if not store.exists():
                raise FileNotFoundError(f"no existe la ejecución {args.run_id}")
            run = store.read_run()
            if run.state in ("completed", "cancelled"):
                print(f"error: la ejecución {args.run_id} ya está en estado {run.state}", file=sys.stderr)
                return 2
            mismatches = resume_mismatches(run, config, client, sha256_file(args.sample), prereg, data)
            if mismatches:
                print(
                    "error: la ejecución no puede reanudarse con otra configuración, modelo, prompt, decodificación, "
                    "muestra o registro previo:\n  " + "\n  ".join(mismatches),
                    file=sys.stderr,
                )
                return 2
            lock_ctx.acquire(run.run_id)
            run.budget_usd = args.budget_usd  # se puede subir el límite al reanudar (FR-013)
            print(
                f"reanudando {run.run_id} desde el estado {run.state}: {store.count_turns()} turnos registrados, "
                f"gastado {run.spent_usd:.6f} USD, nuevo límite {run.budget_usd:.6f} USD"
            )
        else:
            run_id = args.new_run_id or allocate_run_id(config.name, sample.split, sample.seed)
            store = RunStore(run_id)
            if store.exists():
                print(f"error: la ejecución {run_id} ya existe", file=sys.stderr)
                return 2
            sample_ref = {
                "path": Path(args.sample).name,
                "sha256": sha256_file(args.sample),
                "split": sample.split,
                "seed": sample.seed,
            }
            lock_ctx.acquire(run_id)
            run = new_run(run_id, config, client, sample_ref, budget_usd=args.budget_usd, prereg=prereg, data=data)
            store.write_run(run)  # visible de inmediato (estado planned) mientras se estima
            est = estimate(config, client, dialogues, root)
            _print_estimate(est, args.budget_usd)
            run.estimated_cost_usd, run.estimated_cost_upper_usd = est.usd, est.upper_usd
            store.write_run(run)
            if not args.yes:
                try:
                    ok = input("¿Ejecutar? [s/N] ").strip().lower() in ("s", "si", "sí", "y", "yes")
                except (EOFError, KeyboardInterrupt):
                    ok = False
                if not ok:
                    run.transition("cancelled")
                    store.write_run(run)
                    print(f"cancelada: {run_id}")
                    return 1
    except _errors() as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    total = sum(d.n_turns for d in dialogues)
    done = [store.count_turns()]  # contador en memoria: no se relee turns.jsonl en cada turno

    def progress(rec):
        done[0] += 1
        n = done[0]
        print(
            f"\r  turno {n}/{total} · diálogo {rec.dialogue_index} t{rec.turn} · QM {rec.qm} EX {rec.ex}   ",
            end="",
            flush=True,
        )

    try:
        summary = run_dialogues(
            config, dialogues, store, run, OfficialMetrics(root), sparc_root=root, on_turn=progress, client=client
        )
    except RunStopped as e:
        print(
            f"\nejecución detenida ({e.state}): {e.reason}\n"
            f"gastado {run.spent_usd:.6f} USD de {run.budget_usd:.6f} USD; {store.count_turns()}/{total} turnos\n"
            f"para reanudar: uv run arnes run --config {run.config} --sample {args.sample} --model {run.model}"
            f"{_root_flag(args)} "
            f"--budget-usd <nuevo límite> --run-id {run.run_id}",
            file=sys.stderr,
        )
        return 3
    except KeyboardInterrupt:
        print(f"\ninterrumpida; reanudar con --run-id {run.run_id}", file=sys.stderr)
        return 130
    print()
    _print_summary(summary, run, store)
    return 0


def cmd_check_gold(args) -> int:
    from schema_agent.data.sample import SampleMismatch, read_sample, sample_dialogues
    from schema_agent.metrics.official import OfficialMetrics, aggregate

    try:
        root, _ = _root(args)
        dialogues = sample_dialogues(read_sample(args.sample, root), root)
    except (SampleMismatch, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    m = OfficialMetrics(root)
    turns, problems = [], []
    for d in dialogues:
        for t, g in enumerate(d.gold_sql, start=1):
            s = m.score_turn(d.db_id, g, g)
            turns.append(
                {"dialogue_index": d.index, "turn": t, "qm": s.qm, "ex": s.ex, "qm_parse_failed": s.qm_parse_failed}
            )
            if s.gold_error or not (s.qm and s.ex):
                problems.append(
                    f"  {d.db_id} #{d.index} turno {t} (QM {s.qm}, EX {s.ex}) {s.gold_error or ''}\n    {g}"
                )
    a = aggregate(turns)
    print("referencias como predicciones (código oficial test-suite-sql-eval e97acc5):")
    for k in ("qm", "im", "ex"):
        sc = a[k]
        print(f"  {k.upper()} {sc.pct:5.1f} % ({sc.correct}/{sc.total})")
    if problems:
        print("consultas de referencia que no puntúan 100 %:\n" + "\n".join(problems), file=sys.stderr)
        return 1
    return 0


def cmd_parser_check(args) -> int:
    import json

    from schema_agent.data.schema import get_schema
    from schema_agent.data.sparc import load_dialogues, sha256_file, split_path
    from schema_agent.gate.parser_check import THRESHOLD_PCT, ParserCheck
    from schema_agent.runlog.store import atomic_write

    r = ParserCheck.run(load_dialogues(args.split), get_schema, sha256_file(split_path(args.split)))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(out, json.dumps(r.to_dict(), ensure_ascii=False, indent=2) + "\n")
    verdict = "supera" if r.passed else "NO supera"
    print(f"{r.parsed}/{r.total} referencias de {r.split} analizadas ({r.pct:.2f} %)")
    print(f"  {verdict} el umbral de {THRESHOLD_PCT:g} % (SC-002)")
    print(f"  {len(r.failures)} fallos; informe en {out}")
    return 0 if r.passed else 1


GROUP_FILE_NAME = {"tuning": "ajuste", "confirmation": "confirmacion", "rescue": "rescate"}


def _load_runs(run_ids: list[str]) -> dict:
    from schema_agent.gate.report import RunData
    from schema_agent.runlog.store import RunStore

    out = {}
    for run_id in run_ids:
        store = RunStore(run_id)
        if not store.exists():
            raise FileNotFoundError(f"no existe la ejecución {run_id}")
        run = store.read_run()
        if run.config in out:
            raise ValueError(f"hay dos ejecuciones de {run.config}")
        out[run.config] = RunData(run, tuple(store.read_turns()))
    return out


def _gate_summary(d: dict) -> list[str]:
    def mark(ok: bool) -> str:
        return "superado" if ok else "NO superado"

    g1, g2, g3, g4 = d["g1"], d["g2"], d["g3"], d["g4"]
    iv = g2["interval"]
    cost = g4["cost_per_turn_usd"]
    lines = [
        f"compuerta: {d['gate']}" + (f" (falla: {', '.join(d['failed'])})" if d["failed"] else ""),
        f"  G1(a) {g1['a']['pct']:.2f} % (umbral 100 %) · {mark(g1['a']['passed'])}",
        f"  G1(b) {g1['b']['pct']:.2f} % ({g1['b']['complete']}/{g1['b']['turns']}; umbral 95 %)"
        f" · {mark(g1['b']['passed'])}",
        f"  G2 EX t≥2 C-min − A0 = {iv['diff_pp']:+.2f} pp [{iv['low_pp']:+.2f}, {iv['high_pp']:+.2f}]"
        f" ({g2['cmin_pct']:.2f} % frente a {g2['a0_pct']:.2f} %; umbral +3 pp y sin 0) · {mark(g2['passed'])}",
        f"  G3 IM {g3['im']['diff_pp']:+.2f} pp; grupos "
        + ", ".join(f"{k}: {v['diff_pp']:+.2f}" for k, v in g3["by_turn_group"].items())
        + f" · {mark(g3['passed'])}",
        f"  G4 coste/turno C-min {cost['c']:.6f} · B2-min {cost['b2']:.6f} · A0 {cost['a0']:.6f} USD"
        f" ({cost['c_vs_a0_pct']:+.2f} % frente a A0) · {mark(g4['passed'])}",
        f"  procedencia del estado {d['provenance']['pct']:.2f} %"
        f" ({d['provenance']['matched']}/{d['provenance']['turns']} turnos de B2-min y C-min)",
    ]
    for label, comp in d["secondary"].items():
        ex = comp["ex"]
        lines.append(f"  secundario {label}: EX {ex['diff_pp']:+.2f} pp [{ex['low_pp']:+.2f}, {ex['high_pp']:+.2f}]")
    if not d["decision_valid"]:
        lines.append("  AVISO: ejecuciones sin registro previo; el informe no vale para decidir la compuerta")
    return lines


def _gate_runs(args) -> int:
    import json

    from schema_agent.data.sample import SampleMismatch, read_sample, sample_dialogues
    from schema_agent.data.schema import get_schema
    from schema_agent.data.sparc import sha256_file
    from schema_agent.gate.report import GateError, GateEvaluator
    from schema_agent.paths import MUESTRAS
    from schema_agent.runlog.store import atomic_write
    from schema_agent.state.params import StateParams

    try:
        runs = _load_runs(args.runs)
        robustness = _load_runs(args.robustness) if args.robustness else None
        first = next(iter(runs.values())).run
        sample_path = MUESTRAS / first.sample["path"]
        sample = read_sample(sample_path)
        if sha256_file(sample_path) != first.sample.get("sha256"):
            raise GateError("la muestra guardada no coincide con la huella registrada en las ejecuciones")
        params = StateParams.load()
        evaluator = GateEvaluator(get_schema, params.theta, params_sha256=params.sha256)
        report = evaluator.evaluate(runs, sample_dialogues(sample), robustness)
    except (FileNotFoundError, ValueError, GateError, SampleMismatch) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    d = report.to_dict()
    gate_id = args.id or f"{Path(first.sample['path']).stem}_{first.model}"
    out_dir = Path(args.out) if args.out else ARTEFACTO / "resultados" / "compuerta" / gate_id
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(out_dir / "informe.json", json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    lines = _gate_summary(d)
    atomic_write(out_dir / "resumen.txt", "\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"  informe en {out_dir}")
    return 0


def cmd_factorial(args) -> int:
    """Informe del diseño 2 × 2 de 004 desde los registros de A0, C-min, A-min y A-min-estado (sin llamar al modelo)."""
    import json

    from schema_agent.data.schema import get_schema
    from schema_agent.factorial.report import FactorialError, FactorialEstimator, summary_markdown
    from schema_agent.gate.report import RunData
    from schema_agent.metrics.official import OfficialMetrics
    from schema_agent.models import TurnRecord
    from schema_agent.paths import RUNS
    from schema_agent.runlog.store import RunStore, atomic_write
    from schema_agent.state.params import StateParams

    runs_dir = Path(args.runs_dir) if args.runs_dir else RUNS
    metrics = OfficialMetrics()

    def first_ex(r: TurnRecord) -> bool:
        first_sql = r.output.details["agentic"]["first"]["sql"]
        return bool(metrics.score_turn(r.db_id, first_sql, r.gold_sql).ex)

    try:
        runs = []
        for run_id in args.runs:
            store = RunStore(run_id, runs_dir)
            if not store.exists():
                raise FileNotFoundError(f"no existe la ejecución {run_id}")
            runs.append(RunData(store.read_run(), tuple(store.read_turns())))
        params = StateParams.load()
        estimator = FactorialEstimator(get_schema, params.theta, params.sha256, first_ex)
        d = estimator.estimate(runs).to_dict()
    except (FileNotFoundError, ValueError, FactorialError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    first = runs[0].run
    report_id = args.id or f"{Path(first.sample['path']).stem}_{first.model}"
    out_dir = Path(args.out) if args.out else ARTEFACTO / "resultados" / "factorial" / report_id
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(out_dir / "informe.json", json.dumps(d, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    summary = summary_markdown(d)
    atomic_write(out_dir / "informe.md", summary)
    print(summary, end="")
    print(f"informe en {out_dir}")
    return 0


def cmd_recall_replay(args) -> int:
    """G1(b) y tamaño de la entrada con otros parámetros del estado desde una ejecución registrada (005, sin modelo)."""
    import json
    from dataclasses import replace
    from functools import partial

    from schema_agent.data.schema import get_schema
    from schema_agent.gate.tuning import TuningError
    from schema_agent.llm.client import BudgetExceeded
    from schema_agent.llm.fake import FakeClient
    from schema_agent.paths import RUNS
    from schema_agent.posthoc.embeddings import DIMENSIONS, MODEL, CachedEmbedder, EmbeddingCandidates, gemini_call
    from schema_agent.posthoc.replay import replay_recall
    from schema_agent.runlog.store import RunStore, atomic_write
    from schema_agent.state.params import StateParams

    runs_dir = Path(args.runs_dir) if args.runs_dir else RUNS
    try:
        root, _ = _root(args)
        schema_of = partial(get_schema, root=root)
        store = RunStore(args.run, runs_dir)
        if not store.exists():
            raise FileNotFoundError(f"no existe la ejecución {args.run}")
        records = store.read_turns()
        base = StateParams.load()
        out = {"run": args.run, "posthoc": True, "variants": {}}
        source = embedder = None
        if args.embed:
            if args.budget_usd is None:
                raise ValueError("--embed necesita --budget-usd")
            embedder = CachedEmbedder(gemini_call(), runs_dir / "embeddings.jsonl", args.budget_usd)
            source = EmbeddingCandidates(embedder)
            out["embed"] = {"model": MODEL, "dimensions": DIMENSIONS, "query": args.embed}
        for spec in args.variant:
            d, k = (int(x) for x in spec.split(":"))
            params = replace(base, neighbour_depth=d, candidates_k=k)
            result = replay_recall(
                records, schema_of, params, FakeClient(model="simulado"), source, args.embed == "history"
            )
            out["variants"][spec] = result
            print(
                f"d={d} K={k}: G1(b) {result['recall_pct']:.2f} % ({result['incomplete']}/{result['turns']} "
                f"incompletos) · {result['tables_per_turn']:.2f} tablas y "
                f"{result['prompt_chars_per_turn']:.0f} caracteres por turno"
            )
        if embedder is not None:
            out["embed"] |= {"texts_sent": embedder.texts_sent, "usd_upper": round(embedder.spent_usd, 6)}
            print(f"embeddings: {embedder.texts_sent} textos nuevos, cota {embedder.spent_usd:.4f} USD")
    except (FileNotFoundError, ValueError, TuningError, BudgetExceeded) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return 0


def cmd_loss_analysis(args) -> int:
    """Análisis posterior de turnos perdidos entre A-min y A-min-estado (005, tras la compuerta; sin veredicto)."""
    import json
    from functools import partial

    from schema_agent.data.schema import get_schema
    from schema_agent.gate.tuning import TuningError, table_recall_from_records
    from schema_agent.paths import RUNS
    from schema_agent.posthoc.losses import LossAnalysis, summary_markdown
    from schema_agent.runlog.store import RunStore, atomic_write
    from schema_agent.scale.ratio import TokenRatioBootstrap
    from schema_agent.state.elements import SqlElementExtractor

    runs_dir = Path(args.runs_dir) if args.runs_dir else RUNS
    try:
        root, _ = _root(args)
        schema_of = partial(get_schema, root=root)
        records = []
        for run_id in args.runs:
            store = RunStore(run_id, runs_dir)
            if not store.exists():
                raise FileNotFoundError(f"no existe la ejecución {run_id}")
            records.append(store.read_turns())
        a, b = records
        recall = table_recall_from_records(b, schema_of)
        incomplete = {(i.dialogue_index, i.turn): i.tables for i in recall.incomplete}
        gold = {(r.dialogue_index, r.turn): r for r in b}

        def earlier_tables(key: tuple[int, int]) -> set[str]:
            d, t = key
            ex = SqlElementExtractor(schema_of(gold[key].db_id))
            out: set[str] = set()
            for u in range(1, t):
                try:
                    out |= set(ex.extract(gold[(d, u)].gold_sql).tables)
                except Exception:  # noqa: BLE001 — una referencia no analizable no aporta tablas
                    continue
            return out

        d = LossAnalysis(incomplete, earlier_tables).analyze(a, b).to_dict()
        # Razón de tokens y ΔEX t ≥ 2 con el mismo bootstrap pareado que la compuerta (descriptivo, sin veredicto).
        d["token_ratio"] = TokenRatioBootstrap().estimate(a, b).to_dict()
    except (FileNotFoundError, ValueError, TuningError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(out_dir / "perdidas.json", json.dumps(d, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    summary = summary_markdown(d)
    atomic_write(out_dir / "perdidas.md", summary)
    print(summary, end="")
    print(f"informe en {out_dir}")
    return 0


def cmd_scale_report(args) -> int:
    """Informe de ajuste por nivel de ampliación (005, FR-008–FR-010) desde los registros, sin llamar al modelo."""
    import json
    from functools import partial

    from schema_agent.data.schema import get_schema
    from schema_agent.factorial.report import FactorialError, FactorialEstimator
    from schema_agent.gate.report import RunData
    from schema_agent.metrics.official import OfficialMetrics
    from schema_agent.models import TurnRecord
    from schema_agent.paths import RUNS
    from schema_agent.runlog.store import RunStore, atomic_write
    from schema_agent.scale.report import ScaleError, ScaleEstimator, summary_markdown
    from schema_agent.state.params import StateParams

    runs_dir = Path(args.runs_dir) if args.runs_dir else RUNS
    try:
        root, _ = _root(args)
        schema_of = partial(get_schema, root=root)
        metrics = OfficialMetrics(root)

        def first_ex(r: TurnRecord) -> bool:
            first_sql = r.output.details["agentic"]["first"]["sql"]
            return bool(metrics.score_turn(r.db_id, first_sql, r.gold_sql).ex)

        runs = []
        for run_id in args.runs:
            store = RunStore(run_id, runs_dir)
            if not store.exists():
                raise FileNotFoundError(f"no existe la ejecución {run_id}")
            runs.append(RunData(store.read_run(), tuple(store.read_turns())))
        params = StateParams.load()
        factorial = FactorialEstimator(schema_of, params.theta, params.sha256, first_ex)
        d = ScaleEstimator(lambda rs: factorial.estimate(rs).to_dict(), schema_of).estimate(args.level, runs).to_dict()
    except (FileNotFoundError, ValueError, FactorialError, ScaleError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    first = runs[0].run
    report_id = args.id or f"{args.level}_{Path(first.sample['path']).stem}_{first.model}"
    out_dir = Path(args.out) if args.out else ARTEFACTO / "resultados" / "escala" / report_id
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(out_dir / "informe.json", json.dumps(d, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    summary = summary_markdown(d)
    atomic_write(out_dir / "informe.md", summary)
    print(summary, end="")
    print(f"informe en {out_dir}")
    return 0


def _inherit_pair_data(args):
    """Load stored runs for the read-only inheritance analysis commands."""
    from schema_agent.data.sparc import sha256_file
    from schema_agent.gate.report import RunData
    from schema_agent.paths import RUNS
    from schema_agent.runlog.store import RunStore
    from schema_agent.scale.levels import data_root

    runs_dir = Path(args.runs_dir) if args.runs_dir else RUNS
    level = getattr(args, "level", None)
    requested_root = getattr(args, "data_root", None)
    pairs = []
    for without, with_module in args.pair:
        loaded = []
        for run_id in (without, with_module):
            store = RunStore(run_id, runs_dir)
            if not store.exists():
                raise FileNotFoundError(f"no existe la ejecución {run_id}")
            item = RunData(store.read_run(), tuple(store.read_turns()))
            if level and item.run.data.get("level") != level:
                raise ValueError(f"{run_id} no es del nivel {level}")
            # La raíz se identifica por la huella de su tables.json, no por la ruta (el repositorio cambió de
            # carpeta tras las ejecuciones de 005; revisión de US2).
            root = Path(requested_root) if requested_root else (data_root(level) if level else None)
            if root is not None and item.run.data.get("tables_sha256") != sha256_file(root / "tables.json"):
                raise ValueError(f"{run_id} usa otra raíz de datos")
            loaded.append(item)
        pairs.append((loaded[0], loaded[1]))
    return pairs


def cmd_inherit_report(args) -> int:
    """Exploratory tuning report from stored runs; never calls the model."""
    import json

    from schema_agent.inherit.report import TuningReport
    from schema_agent.runlog.store import atomic_write

    try:
        report = TuningReport()
        data = report.build(_inherit_pair_data(args))
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    atomic_write(out / "informe.json", json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    summary = report.markdown(data)
    atomic_write(out / "informe.md", summary)
    print(summary, end="")
    print(f"informe en {out}")
    return 0


def cmd_inherit_power(args) -> int:
    """Gate size from stored Ag+E2 tuning runs; never calls the model."""
    import json

    from schema_agent.inherit.report import InheritPower
    from schema_agent.runlog.store import atomic_write

    try:
        pairs = _inherit_pair_data(args)
        if len(pairs) != 1:
            raise ValueError("inherit-power exige exactamente un par Ag+E2")
        data = InheritPower().build(*pairs[0], capacity=args.capacity)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(out, json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(f"potencia en {out}: n={data['recommended_n']}, MDD={data['mdd_at_recommended_pp']:.2f} pp")
    return 0


def cmd_fewshot_report(args) -> int:
    """Exploratory fewshot report from stored runs; never calls the model."""
    import json

    from schema_agent.fewshot.report import FewshotTuningReport
    from schema_agent.runlog.store import atomic_write

    try:
        report = FewshotTuningReport()
        data = report.build(_inherit_pair_data(args))
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    atomic_write(out / "informe.json", json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    summary = report.markdown(data)
    atomic_write(out / "informe.md", summary)
    print(summary, end="")
    print(f"informe en {out}")
    return 0


def cmd_fewshot_power(args) -> int:
    """Gate size from stored Ag+E2 fewshot tuning runs; never calls the model."""
    import json

    from schema_agent.fewshot.report import FewshotPower
    from schema_agent.runlog.store import atomic_write

    try:
        pairs = _inherit_pair_data(args)
        if len(pairs) != 1:
            raise ValueError("fewshot-power exige exactamente un par Ag+E2")
        data = FewshotPower().build(*pairs[0], capacity=args.capacity)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(out, json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(f"potencia en {out}: n={data['recommended_n']}, MDD={data['mdd_at_recommended_pp']:.2f} pp")
    return 0


def cmd_efficiency_gate(args) -> int:
    """Compuerta de eficiencia de 005 en n100 (FR-012–FR-014), sin llamar al modelo y sin segunda ronda."""
    import json
    from functools import partial

    from schema_agent.data.schema import get_schema
    from schema_agent.factorial.report import state_provenance
    from schema_agent.gate.report import RunData
    from schema_agent.gate.tuning import TuningError, table_recall_from_records
    from schema_agent.harness.runner import PreregError, check_prereg
    from schema_agent.paths import RUNS
    from schema_agent.runlog.store import RunStore, atomic_write
    from schema_agent.scale.gate import LEVEL, EfficiencyError, EfficiencyGate, summary_markdown
    from schema_agent.scale.levels import data_root
    from schema_agent.state.params import StateParams

    runs_dir = Path(args.runs_dir) if args.runs_dir else RUNS
    try:
        prereg = check_prereg(args.prereg, ARTEFACTO.parent)
        runs = []
        for run_id in args.runs:
            store = RunStore(run_id, runs_dir)
            if not store.exists():
                raise FileNotFoundError(f"no existe la ejecución {run_id}")
            runs.append(RunData(store.read_run(), tuple(store.read_turns())))
        schema_of = partial(get_schema, root=data_root(LEVEL))
        params = StateParams.load()
        for d in runs:
            if d.run.config == "A-min-estado" and d.run.params_sha256 != params.sha256:
                raise EfficiencyError(f"{d.run.run_id} usa otros parámetros del estado que config/estado.toml")
        gate = EfficiencyGate(
            recall=lambda recs: table_recall_from_records(recs, schema_of).pct,
            provenance=lambda recs: state_provenance(recs, schema_of, params.theta)["pct"],
        )
        d = gate.evaluate(runs, prereg).to_dict()
    except (PreregError, FileNotFoundError, ValueError, EfficiencyError, TuningError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    first = runs[0].run
    report_id = args.id or f"s4_{Path(first.sample['path']).stem}_{first.model}"
    out_dir = Path(args.out) if args.out else ARTEFACTO / "resultados" / "compuerta" / report_id
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(out_dir / "informe.json", json.dumps(d, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    summary = summary_markdown(d)
    atomic_write(out_dir / "informe.md", summary)
    print(summary, end="")
    print(f"informe en {out_dir}")
    return 0


def _power_efficiency(args) -> int:
    """Potencia de la compuerta de eficiencia (005, R7) con la variabilidad del ajuste en n100 y la capacidad restante
    del grupo de confirmación."""
    import json

    from schema_agent.data.groups import Group
    from schema_agent.data.sample import SampleMismatch, group_capacity
    from schema_agent.paths import MUESTRAS, RUNS
    from schema_agent.runlog.store import RunStore, atomic_write
    from schema_agent.scale.gate import LEVEL, EfficiencyThresholds
    from schema_agent.scale.power import EfficiencyPower
    from schema_agent.scale.ratio import TokenRatioBootstrap

    if not args.runs or len(args.runs) != 2:
        print("error: --metric token-ratio-ex exige --runs <A-min> <A-min-estado>", file=sys.stderr)
        return 2
    runs_dir = Path(args.runs_dir) if args.runs_dir else RUNS
    exclude = Path(args.exclude) if args.exclude else MUESTRAS / "s2_confirmation_s2026_n364.json"
    try:
        stores = [RunStore(r, runs_dir) for r in args.runs]
        for st, name in zip(stores, ("A-min", "A-min-estado"), strict=True):
            if not st.exists():
                raise FileNotFoundError(f"no existe la ejecución {st.run_id}")
            run = st.read_run()
            if run.config != name or run.state != "completed" or run.data.get("level") != LEVEL:
                raise ValueError(f"{st.run_id}: se esperaba {name} completada en {LEVEL}")
        est = TokenRatioBootstrap().estimate(stores[0].read_turns(), stores[1].read_turns())
        capacity = group_capacity(Group.CONFIRMATION, args.seed, exclude)
        thresholds = EfficiencyThresholds(min_reduction=args.min_reduction, delta_pp=args.delta)
        power = EfficiencyPower(thresholds)
        grid = [225, 300, 400, 500, 600, 700, 800, capacity]
        rows = power.table(est, grid, capacity)
    except (OSError, ValueError, SampleMismatch) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    best = power.recommend(rows)
    report = {
        "metric": "token-ratio-ex",
        "runs": {"A-min": args.runs[0], "A-min-estado": args.runs[1]},
        "level": LEVEL,
        "tuning": est.to_dict(),
        "thresholds": thresholds.to_dict(),
        "capacity": {"remaining": capacity, "excluded_sample": exclude.name},
        "table": [r.to_dict() for r in rows],
        "recommended": best.to_dict(),
        "target_power": 0.80,
    }
    out = Path(args.out) if args.out else ARTEFACTO / "resultados" / "compuerta" / "potencia_s4.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(out, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        f"ajuste {LEVEL}: razón {est.ratio:.4f} (SE {est.ratio_se:.4f}) · ΔEX t ≥ 2 {est.ex.diff_pp:+.2f} pp "
        f"(SE {est.ex.se_pp:.3f}) con {est.n_dialogues} diálogos; capacidad restante {capacity}"
    )
    print("     n  potencia  P(razón)  P(ΔEX)  P(ΔEX | diferencia 0)")
    for r in rows:
        print(f"  {r.n:4d}  {r.power:8.3f}  {r.power_ratio:8.3f}  {r.power_ex:6.3f}  {r.power_ex_null:8.3f}")
    note = "" if best.power >= 0.80 else " (< 80 %: decide la autora)"
    print(f"n recomendado (R7): {best.n} · potencia {best.power:.3f}{note}")
    print(f"  informe en {out}")
    return 0


def cmd_gate(args) -> int:
    import json

    from schema_agent.context.candidates import LexicalCandidates
    from schema_agent.context.views import RestrictedSchemaView
    from schema_agent.data.sample import SampleMismatch, read_sample, sample_dialogues
    from schema_agent.data.schema import get_schema
    from schema_agent.data.sparc import sha256_file
    from schema_agent.gate.g1 import MechanismCheck
    from schema_agent.runlog.store import atomic_write
    from schema_agent.state.params import StateParams

    if not args.g1_only:
        if not args.runs:
            print("error: indique --runs <A0> <B1-min> <B2-min> <C-min> o --g1-only --sample", file=sys.stderr)
            return 2
        return _gate_runs(args)
    if not args.sample:
        print("error: --g1-only exige --sample", file=sys.stderr)
        return 2
    try:
        sample = read_sample(args.sample)
    except (SampleMismatch, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    dialogues = sample_dialogues(sample)
    params = StateParams.load()
    check = MechanismCheck(get_schema, params.theta)
    g1a = check.correctness(dialogues)
    view = RestrictedSchemaView(LexicalCandidates(), params.neighbour_depth, params.candidates_k, params.fallback)
    recall = check.restricted_recall(dialogues, view)
    dependency = check.reference_dependency(dialogues)
    sample_path = Path(args.sample).resolve()
    report = {
        "sample": {
            "path": str(sample_path.relative_to(ARTEFACTO)) if sample_path.is_relative_to(ARTEFACTO) else args.sample,
            "sha256": sha256_file(sample_path),
            "group": sample.group,
            "dialogues": len(dialogues),
            "turns": sum(d.n_turns for d in dialogues),
        },
        "params": params.to_dict(),
        "g1a": {**g1a.to_dict(), "threshold_pct": 100.0, "passed": g1a.pct == 100.0},
        "table_recall_reference_history": {
            **recall.to_dict(),
            "note": "diagnóstico con el historial de referencia; G1(b) se mide con el subesquema registrado de C-min",
        },
        "reference_dependency": {
            **dependency.to_dict(),
            "note": "elementos heredados de t ≥ 2 en SQL_{t−1} o solo antes; distancia t − u del último uso (para θ)",
        },
    }
    name = GROUP_FILE_NAME.get(sample.group, sample_path.stem)
    out = Path(args.out) if args.out else ARTEFACTO / "resultados" / "compuerta" / f"g1_{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(out, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"G1(a) {g1a.pct:.2f} % ({g1a.present}/{g1a.expected} elementos esperados en el estado; θ = {params.theta})")
    print(
        f"  recuerdo de tablas con el historial de referencia: {recall.pct:.2f} % ({recall.complete}/{recall.turns}"
        " turnos t ≥ 2; diagnóstico)"
    )
    print(
        f"  dependencia: {dependency.earlier_only}/{dependency.inherited} elementos heredados solo anteriores a t−1"
        f" ({dependency.earlier_only_turns}/{dependency.turns} turnos);"
        f" distancias {dict(sorted(dependency.distances.items()))}"
    )
    print(f"  informe en {out}")
    return 0 if g1a.pct == 100.0 else 1


def cmd_metrics(args) -> int:
    from schema_agent.metrics.official import OfficialMetrics
    from schema_agent.metrics.recompute import recompute
    from schema_agent.runlog.store import RunStore

    store = RunStore(args.run_id)
    if not store.exists():
        print(f"error: no existe la ejecución {args.run_id}", file=sys.stderr)
        return 2
    run = store.read_run()  # la raíz de datos registrada (005): las métricas se recalculan en la misma
    result = recompute(store, OfficialMetrics(run.data.get("root") or None))
    s = result.summary
    print(f"recalculado desde turns.jsonl ({s.qm.total} turnos, sin llamar al modelo):")
    for k in ("qm", "im", "ex"):
        sc = getattr(s, k)
        print(f"  {k.upper()} {sc.pct:5.1f} % ({sc.correct}/{sc.total})")
    if result.differences:
        print(f"{len(result.differences)} diferencias con el resumen registrado:", file=sys.stderr)
        for d in result.differences:
            print(f"  {d}", file=sys.stderr)
        return 1
    print("idéntico al resumen registrado")
    return 0


def cmd_power(args) -> int:
    """n de la confirmación por potencia (R7, FR-014): SE_aj por bootstrap pareado de EX t ≥ 2 (C-min − A0) en el
    ajuste congelado; con `--metric token-ratio-ex`, la potencia de la compuerta de eficiencia de 005."""
    import json

    if args.metric == "token-ratio-ex":
        return _power_efficiency(args)
    if not (args.a0 and args.cmin and args.capacity):
        print("error: --a0, --cmin y --capacity son obligatorios con --metric ex", file=sys.stderr)
        return 2

    from schema_agent.data.groups import Group, read_groups
    from schema_agent.data.sample import SampleMismatch
    from schema_agent.gate.measures import Metric, by_dialogue, paired, pct
    from schema_agent.gate.stats import PairedBootstrap, PowerCalculator
    from schema_agent.runlog.store import RunStore, atomic_write

    stores = {"A0": RunStore(args.a0), "C-min": RunStore(args.cmin)}
    try:
        for name, st in stores.items():
            if not st.exists():
                raise FileNotFoundError(f"no existe la ejecución {st.run_id}")
            run = st.read_run()
            if run.config != name or run.state != "completed":
                raise ValueError(f"{st.run_id}: se esperaba {name} completada (es {run.config}, {run.state})")
        groups = read_groups(Path(args.capacity))
    except (OSError, ValueError, SampleMismatch) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    a, c = (by_dialogue(stores[k].read_turns()) for k in ("A0", "C-min"))
    pairs = paired(a, c, Metric.EX)
    interval = PairedBootstrap().interval(pairs)
    cap = groups.capacity[Group.CONFIRMATION]
    capacity = cap["n4plus"] + cap["n3"]
    try:
        result = PowerCalculator().n_for(interval.se_pp, interval.n_dialogues, capacity)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    report = {
        "runs": {"A0": args.a0, "C-min": args.cmin},
        "ex_t2_pct": {"A0": round(pct(p for p, _ in pairs), 4), "C-min": round(pct(q for _, q in pairs), 4)},
        "tuning_interval": interval.to_dict(),
        "power": result.to_dict(),
        "capacity_by_length": dict(cap),
        "groups": Path(args.capacity).name,
    }
    out = Path(args.out) if args.out else ARTEFACTO / "resultados" / "compuerta" / "potencia.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(out, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        f"SE_aj {interval.se_pp:.3f} pp con n_aj = {interval.n_dialogues} diálogos"
        f" (C-min − A0 = {interval.diff_pp:+.2f} pp)"
    )
    print(
        f"n = {result.n} (necesario {result.required_n}; capacidad {capacity}); diferencia mínima detectable "
        f"{result.mdd_pp:.2f} pp{'' if result.feasible else ' · NO alcanza 3 pp con la capacidad del grupo'}"
    )
    print(f"  informe en {out}")
    return 0


def cmd_tuning_criterion(args) -> int:
    """Criterio de una iteración de ajuste (FR-013, R15): EX t ≥ 2 de B2-min (etapa B) o de C-min con G1(b) (etapa C).
    Con --iteration y --annotation-commit, la registra en resultados/ajuste/iteraciones.json."""
    import json

    from schema_agent.data.schema import get_schema
    from schema_agent.gate.tuning import (
        ITERATIONS_PATH,
        GitAnnotationChecker,
        IterationLog,
        Stage,
        TuningCriterion,
        TuningError,
        TuningIteration,
        table_recall_from_records,
    )
    from schema_agent.runlog.store import RunStore

    measured = {"B": "B2-min", "C": "C-min"}[args.stage]
    try:
        runs = []
        for run_id in args.runs:
            store = RunStore(run_id)
            if not store.exists():
                raise TuningError(f"no existe la ejecución {run_id}")
            runs.append((store.read_run(), store))
        chosen = [(r, st) for r, st in runs if r.config == measured]
        if len(chosen) != 1:
            raise TuningError(f"--runs debe incluir exactamente una ejecución de {measured} (hay {len(chosen)})")
        run, store = chosen[0]
        if run.state != "completed":
            raise TuningError(f"la ejecución {run.run_id} no está completa (estado {run.state})")
        records = store.read_turns()
        criterion = TuningCriterion()
        if args.stage == "B":
            value = criterion.for_b(records, args.reference)
            recall = None
        else:
            recall = table_recall_from_records(records, get_schema)
            value = criterion.for_c(records, args.reference, round(recall.pct, 4))
        report = {
            "stage": args.stage,
            "measured_run": run.run_id,
            "config": run.config,
            "params_sha256": run.params_sha256,
            "criterion": value.to_dict(),
        }
        if recall is not None:
            report["g1b"] = recall.to_dict()
        if args.iteration:
            if not args.annotation_commit and args.reference is not None:
                raise TuningError("--iteration exige --annotation-commit (salvo en las líneas base)")
            stage = Stage.BASELINE if args.reference is None else Stage(args.stage)
            iteration = TuningIteration(
                id=args.iteration,
                stage=stage,
                annotation_commit=args.annotation_commit or "",
                run_ids=tuple(args.runs),
                value=round(value.value, 4),
                reference=args.reference,
                valid=value.valid,
                kept=value.kept,
            )
            first_start = min(r.started_at for r, _ in runs)
            IterationLog(ITERATIONS_PATH, GitAnnotationChecker(ARTEFACTO.parent)).add(iteration, first_start)
            shown = (
                ITERATIONS_PATH.relative_to(ARTEFACTO) if ITERATIONS_PATH.is_relative_to(ARTEFACTO) else ITERATIONS_PATH
            )
            report["recorded"] = str(shown)
    except TuningError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_ui(args) -> int:
    import uvicorn

    from schema_agent.ui.app import create_app

    print(f"interfaz en http://127.0.0.1:{args.port} (Ctrl+C para cerrar; las ejecuciones lanzadas siguen)")
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port, log_level="warning")  # solo local (FR-016)
    return 0


def cmd_ehrseqsql_import(args) -> int:
    """Raíz con el formato de SParC, muestra y procedencia de EHR-SeqSQL (005, US4, T040–T041); datos fuera del repo."""
    import json
    from datetime import date

    from schema_agent.data.sample import write_sample
    from schema_agent.external.ehrseqsql import import_ehrseqsql
    from schema_agent.paths import MUESTRAS, RESULTADOS
    from schema_agent.runlog.store import atomic_write

    try:
        res = import_ehrseqsql(
            args.src,
            args.out,
            split=args.split,
            n=args.n,
            seed=args.seed,
            retrieved_at=args.retrieved_at or date.today().isoformat(),
        )
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    sample_path = MUESTRAS / f"ehrseqsql_{args.split}_s{args.seed}_n{args.n}.json"
    write_sample(res.sample, sample_path)
    prov = RESULTADOS / "ehrseqsql" / "procedencia.json"
    prov.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(prov, json.dumps(res.provenance, ensure_ascii=False, indent=2) + "\n")
    p = res.provenance
    turns = sum(d["n_turns"] for d in res.sample.dialogues)
    print(
        f"raíz escrita en {args.out}: {p['interactions_eligible']} de {p['interactions_split']} interacciones de "
        f"«{args.split}» elegibles; {p['excluded_turns']} turnos sin SQL excluidos"
    )
    print(f"muestra: {sample_path.name} ({res.sample.n} interacciones, {turns} turnos)")
    print(f"procedencia: {prov.relative_to(RESULTADOS.parent)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="arnes", description="Arnés de evaluación multiturno (SParC).")
    sub = p.add_subparsers(dest="cmd", required=True)

    fb = sub.add_parser("fewshot-bank", help="prepare and cache example vectors (007)")
    fb.add_argument("--sample", action="append", required=True, help="tuning sample to exclude and embed")
    fb.add_argument("--budget-usd", type=float, required=True)
    fb.add_argument("--data-root", type=Path, default=None, help="root of the sample's dialogues (CoSQL gate)")
    fb.add_argument("--yes", action="store_true")
    fb.set_defaults(func=cmd_fewshot_bank)

    s = sub.add_parser("sample", help="escribe o comprueba la muestra de diálogos")
    s.add_argument("--split", choices=["train", "dev"], default="train")
    s.add_argument("--n", type=int, default=20)
    s.add_argument("--seed", type=int, default=2026)
    s.add_argument("--group", choices=["tuning", "confirmation", "rescue"], help="muestra de un grupo de bases (S2)")
    s.add_argument("--exclude", help="muestra cuyos diálogos se dejan fuera (005, R7); escribe s4_<grupo>_…")
    s.set_defaults(func=cmd_sample)

    en = sub.add_parser("enlarge", help="construye y comprueba una raíz con el esquema ampliado (005)")
    en.add_argument("--level", choices=["n20", "n50", "n100"], required=True)
    en.add_argument("--check-only", action="store_true", help="solo comprueba una raíz ya construida")
    en.add_argument(
        "--targets",
        choices=["pool", "rescue", "dev", "cosql"],
        default="pool",
        help="bases a ampliar (raíz aparte salvo pool): pool (por defecto), rescue, dev (R20) o cosql (R21)",
    )
    en.set_defaults(func=cmd_enlarge)

    gr = sub.add_parser("groups", help="escribe o comprueba los grupos de bases de train (S2)")
    gr.add_argument("--seed", type=int, default=2026)
    gr.set_defaults(func=cmd_groups)

    def data_opts(sp):
        from schema_agent.scale.levels import Level

        grp = sp.add_mutually_exclusive_group()
        grp.add_argument("--level", choices=[lv.value for lv in Level], help="nivel de ampliación del esquema (005)")
        grp.add_argument("--data-root", help="raíz de datos con el formato de SParC (p. ej., EHR-SeqSQL adaptado)")

    def common(sp):
        sp.add_argument("--config", required=True)
        sp.add_argument("--sample", required=True)
        sp.add_argument("--model", required=True)
        data_opts(sp)

    e = sub.add_parser("estimate", help="coste estimado y cota superior")
    common(e)
    e.set_defaults(func=cmd_estimate)

    r = sub.add_parser("run", help="ejecuta (o reanuda) una evaluación")
    common(r)
    r.add_argument("--budget-usd", type=float, required=True)
    r.add_argument("--yes", action="store_true")
    r.add_argument("--run-id", help="reanuda esta ejecución")
    r.add_argument("--new-run-id", help=argparse.SUPPRESS)  # la interfaz fija el id antes de lanzar
    r.add_argument("--prereg", help="registro previo versionado y sin cambios (specs/003-mvp-estado/preregistro.md)")
    r.set_defaults(func=cmd_run)

    m = sub.add_parser("metrics", help="recalcula las métricas de una ejecución")
    m.add_argument("--run-id", required=True)
    m.set_defaults(func=cmd_metrics)

    g = sub.add_parser("check-gold", help="las referencias como predicciones deben dar 100 %%")
    g.add_argument("--sample", required=True)
    data_opts(g)
    g.set_defaults(func=cmd_check_gold)

    pc = sub.add_parser("parser-check", help="el analizador del estado debe analizar ≥ 99 %% de las referencias")
    pc.add_argument("--split", choices=["train"], required=True)  # nunca dev
    pc.add_argument("--out", default=str(ARTEFACTO / "resultados" / "compuerta" / "analizador_train.json"))
    pc.set_defaults(func=cmd_parser_check)

    ga = sub.add_parser("gate", help="análisis de la compuerta sin llamar al modelo (G1–G4)")
    ga.add_argument("--g1-only", action="store_true", help="solo G1(a) sobre una muestra, sin ejecuciones")
    ga.add_argument("--sample", help="muestra de diálogos (con --g1-only)")
    ga.add_argument("--runs", nargs="+", help="ejecuciones de A0, B1-min, B2-min y C-min")
    ga.add_argument("--robustness", nargs="+", help="las cuatro ejecuciones con el segundo modelo (sin veredicto)")
    ga.add_argument("--id", help="carpeta del informe en resultados/compuerta/ (por defecto, muestra y modelo)")
    ga.add_argument("--out", help="ruta del informe (por defecto, resultados/compuerta/)")
    ga.set_defaults(func=cmd_gate)

    fa = sub.add_parser("factorial", help="informe del diseño 2 × 2 de S3 sin llamar al modelo (004)")
    fa.add_argument("--runs", nargs=4, required=True, help="A0, C-min, A-min y A-min-estado, en ese orden")
    fa.add_argument("--id", help="carpeta del informe en resultados/factorial/ (por defecto, muestra y modelo)")
    fa.add_argument("--out", help="carpeta del informe (por defecto, resultados/factorial/<id>)")
    fa.add_argument("--runs-dir", help=argparse.SUPPRESS)  # solo pruebas
    fa.set_defaults(func=cmd_factorial)

    sr = sub.add_parser("scale-report", help="informe de ajuste por nivel de ampliación sin llamar al modelo (005)")
    sr.add_argument("--level", required=True, choices=["n20", "n50", "n100"], help="nivel de ampliación")
    sr.add_argument("--runs", nargs=4, required=True, help="A0, C-min, A-min y A-min-estado, en ese orden")
    sr.add_argument("--id", help="carpeta del informe en resultados/escala/ (por defecto, nivel, muestra y modelo)")
    sr.add_argument("--out", help="carpeta del informe (por defecto, resultados/escala/<id>)")
    sr.add_argument("--runs-dir", help=argparse.SUPPRESS)  # solo pruebas
    sr.set_defaults(func=cmd_scale_report)

    ir = sub.add_parser("inherit-report", help="informe exploratorio de restricciones heredadas sin modelo (006)")
    ir.add_argument("--pair", nargs=2, action="append", required=True, metavar=("SIN", "CON"))
    data_opts(ir)
    ir.add_argument("--out", required=True, help="carpeta para informe.json e informe.md")
    ir.add_argument("--runs-dir", help=argparse.SUPPRESS)
    ir.set_defaults(func=cmd_inherit_report)

    ip = sub.add_parser("inherit-power", help="potencia de la compuerta de restricciones sin modelo (006)")
    ip.add_argument("--pair", nargs=2, action="append", required=True, metavar=("SIN_E2", "CON_E2"))
    ip.add_argument("--capacity", type=int, default=1018)
    ip.add_argument("--out", required=True, help="archivo potencia.json")
    ip.add_argument("--runs-dir", help=argparse.SUPPRESS)
    ip.set_defaults(func=cmd_inherit_power)

    fr = sub.add_parser("fewshot-report", help="informe exploratorio de ejemplos sin modelo (007)")
    fr.add_argument("--pair", nargs=2, action="append", required=True, metavar=("SIN", "CON"))
    data_opts(fr)
    fr.add_argument("--out", required=True, help="carpeta para informe.json e informe.md")
    fr.add_argument("--runs-dir", help=argparse.SUPPRESS)
    fr.set_defaults(func=cmd_fewshot_report)

    fp = sub.add_parser("fewshot-power", help="potencia de la compuerta de ejemplos sin modelo (007)")
    fp.add_argument("--pair", nargs=2, action="append", required=True, metavar=("SIN_E2", "CON_E2"))
    fp.add_argument("--capacity", type=int, default=1018)
    fp.add_argument("--out", required=True, help="archivo potencia.json")
    fp.add_argument("--runs-dir", help=argparse.SUPPRESS)
    fp.set_defaults(func=cmd_fewshot_power)

    la = sub.add_parser(
        "loss-analysis", help="análisis posterior de turnos perdidos A-min / A-min-estado (005, sin veredicto)"
    )
    la.add_argument("--runs", nargs=2, required=True, help="A-min y A-min-estado, en ese orden")
    la_root = la.add_mutually_exclusive_group()
    la_root.add_argument("--level", choices=["n20", "n50", "n100"], help="nivel de ampliación")
    la_root.add_argument("--data-root", help=argparse.SUPPRESS)
    la.add_argument("--out", required=True, help="carpeta del informe")
    la.add_argument("--runs-dir", help=argparse.SUPPRESS)  # solo pruebas
    la.set_defaults(func=cmd_loss_analysis)

    rr = sub.add_parser("recall-replay", help="G1(b) con otros parámetros del estado, sin modelo (005, sin veredicto)")
    rr.add_argument("--run", required=True, help="ejecución de A-min-estado")
    rr.add_argument("--variant", nargs="+", required=True, help="profundidad:candidatas, p. ej. 1:3 2:5")
    rr_root = rr.add_mutually_exclusive_group()
    rr_root.add_argument("--level", choices=["n20", "n50", "n100"], help="nivel de ampliación")
    rr_root.add_argument("--data-root", help=argparse.SUPPRESS)
    rr.add_argument("--out", required=True, help="archivo JSON de salida")
    rr.add_argument("--embed", choices=["question", "history"], help="candidatas por embeddings (R15; usa la API)")
    rr.add_argument("--budget-usd", type=float, help="límite de gasto en USD (obligatorio con --embed)")
    rr.add_argument("--runs-dir", help=argparse.SUPPRESS)  # solo pruebas
    rr.set_defaults(func=cmd_recall_replay)

    pw = sub.add_parser("power", help="potencia de la confirmación (S2: EX C-min − A0; 005: razón de tokens y ΔEX)")
    pw.add_argument("--metric", choices=["ex", "token-ratio-ex"], default="ex", help="ex (S2) o token-ratio-ex (005)")
    pw.add_argument("--a0", help="ejecución de A0 del ajuste congelado (ex)")
    pw.add_argument("--cmin", help="ejecución de C-min del ajuste congelado (ex)")
    pw.add_argument("--capacity", help="archivo de grupos (resultados/muestras/s2_grupos_s2026.json) (ex)")
    pw.add_argument("--runs", nargs="+", help="A-min y A-min-estado del ajuste en n100 (token-ratio-ex)")
    pw.add_argument("--delta", type=float, default=2.0, help="margen de no inferioridad de ΔEX en pp (token-ratio-ex)")
    pw.add_argument("--min-reduction", type=float, default=0.30, help="reducción mínima de tokens (token-ratio-ex)")
    pw.add_argument("--exclude", help="muestra excluida para la capacidad (por defecto, s2_confirmation_s2026_n364)")
    pw.add_argument("--seed", type=int, default=2026)
    pw.add_argument("--runs-dir", help=argparse.SUPPRESS)  # solo pruebas
    pw.add_argument("--out", help=argparse.SUPPRESS)
    pw.set_defaults(func=cmd_power)

    eg = sub.add_parser("efficiency-gate", help="compuerta de eficiencia de 005 en n100 sin llamar al modelo")
    eg.add_argument("--runs", nargs=2, required=True, help="A-min y A-min-estado de la confirmación, en ese orden")
    eg.add_argument("--prereg", required=True, help="registro previo versionado y sin cambios")
    eg.add_argument("--id", help="carpeta del informe en resultados/compuerta/ (por defecto, s4_<muestra>_<modelo>)")
    eg.add_argument("--out", help="carpeta del informe")
    eg.add_argument("--runs-dir", help=argparse.SUPPRESS)  # solo pruebas
    eg.set_defaults(func=cmd_efficiency_gate)

    tc = sub.add_parser("tuning-criterion", help="criterio de una iteración de ajuste (EX t ≥ 2; G1(b) en C)")
    tc.add_argument("--runs", nargs="+", required=True, help="ejecuciones de la iteración (incluye B2-min o C-min)")
    tc.add_argument("--stage", choices=["B", "C"], required=True, help="B mide B2-min; C mide C-min con G1(b)")
    tc.add_argument("--reference", type=float, help="EX t ≥ 2 de referencia; sin ella, línea base sin decisión")
    tc.add_argument("--iteration", help="identificador para registrarla (0, B1…B3, C0, C1, C2)")
    tc.add_argument("--annotation-commit", help="commit con «Iteración <id>» en research.md")
    tc.set_defaults(func=cmd_tuning_criterion)

    eh = sub.add_parser("ehrseqsql-import", help="adapta EHR-SeqSQL al formato de SParC y escribe la muestra (005)")
    eh.add_argument("--src", required=True, help="carpeta con data.json y mimic_iii.sqlite (descarga)")
    eh.add_argument("--out", required=True, help="raíz de datos a escribir (fuera del repositorio)")
    eh.add_argument("--split", choices=["test", "train"], default="test")
    eh.add_argument("--n", type=int, default=150)
    eh.add_argument("--seed", type=int, default=2026)
    eh.add_argument("--retrieved-at", help="fecha de descarga (por defecto, hoy)")
    eh.set_defaults(func=cmd_ehrseqsql_import)

    mo = sub.add_parser("models", help="modelos disponibles para la clave")
    mo.set_defaults(func=cmd_models)

    u = sub.add_parser("ui", help="interfaz local en 127.0.0.1")
    u.add_argument("--port", type=int, default=8000)
    u.set_defaults(func=cmd_ui)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
