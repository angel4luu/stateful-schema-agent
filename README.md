# stateful-schema-agent

A training-free conversational Text-to-SQL agent that keeps an **explicit state of the database schema** across turns,
together with the multi-turn evaluation harness used to measure it.

In a conversation, each question depends on the previous ones. Sending the full schema to the model on every turn is
expensive when the database has many tables. This agent remembers which tables and columns are in use, sends only that
part of the schema, and falls back to the full schema when the part is not enough.

This is the artifact of the undergraduate thesis of Angela Lucia Jara Espinoza (Universidad Nacional Mayor de San
Marcos, Lima, Peru). Detailed documentation and code messages are in Spanish.

> **Work in progress.** These are development results on *train* splits. The final evaluation on the SParC *dev* split
> has not been run yet.

## Results so far

Agent with schema state against the same agent with the full schema, on databases enlarged to about 100 tables
(`gemini-2.5-flash-lite`). EX is execution accuracy on turns 2 and later; the interval is a 95 % bootstrap interval. Each gate was
pre-registered: input tokens had to fall by at least 30 % and EX could not drop by more than 2 points.

| Data | Dialogues | State version | Input tokens | EX difference (points) | Gate |
|---|---|---|---|---|---|
| SParC train, enlarged | 829 | `A-min-estado` | −61 % | -1.31 [-3.28, +0.66] | failed |
| CoSQL train, enlarged | 900 | `A-min-estado-col` (revised) | −49 % | +1.14 [-0.27, +2.55] | passed |

The first version saved tokens, but its accuracy interval crossed the 2-point limit. The second was revised after that
failure and tested on new dialogues under a new pre-registration. CoSQL's dialogues were collected separately, but they
use the same databases as SParC, so this does not show that the result holds on unseen schemas. Both datasets have been
public since 2019, so the model may have seen them in training.

Full reports: [SParC gate](artefacto/resultados/compuerta/s4_s4_confirmation_s2026_n829_gemini-2.5-flash-lite/informe.md),
[CoSQL gate](artefacto/resultados/exploracion/r21/compuerta.json). Pre-registrations:
[SParC](artefacto/specs/005-esquemas-grandes/preregistro.md),
[CoSQL](artefacto/specs/005-esquemas-grandes/preregistro_r21.md).

## Quick start

You need Linux, Python 3.12 and [uv](https://docs.astral.sh/uv/). No GPU.

```bash
cd artefacto
uv sync
uv run pytest        # simulated model: no API key, no cost; tests that need the datasets are skipped
uv run arnes --help
uv run arnes ui      # local interface at http://127.0.0.1:8000
```

To run an evaluation:

1. Download [SParC](https://yale-lily.github.io/sparc) and extract it to `datos_externos/sparc/extraido/sparc/`, in the
   root of this repository.
2. Try the whole path with `--model simulado`, which is free.
3. For the real model, copy `.env.example` to `.env` and add your Gemini API key. Every run needs a spending limit.

All commands are in [`artefacto/README.md`](artefacto/README.md) (Spanish).

## Layout

| Folder | Contents |
|---|---|
| `artefacto/src/schema_agent/` | Agent, schema state, evaluation harness, command line and local interface |
| `artefacto/config/` | Frozen parameters and model prices |
| `artefacto/tests/` | Unit, integration and browser tests |
| `artefacto/specs/` | Specification, plan, decisions and pre-registrations of each iteration |
| `artefacto/resultados/` | Run summaries, samples, gate reports and exploratory analyses |

## Limits of this copy

- It is a snapshot of a private working repository. Commit IDs cited in the documents belong to that repository, and
  some documents name files that are not published here.
- Full run logs are not included, so the interface starts empty and its comparison page (`/compare`) returns 404.
  Analyses that read `runs/` need you to run the evaluation first.

## Licence

[MIT](LICENSE) for the project's own work. Third-party material: [THIRD_PARTY.md](THIRD_PARTY.md).
