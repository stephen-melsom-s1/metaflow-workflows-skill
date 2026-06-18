---
name: metaflow-workflows
description: >-
  Use this skill for any task involving Metaflow — Python data/ML pipelines
  built as FlowSpec classes with @step methods. Reach for it when the user wants
  to: write, scaffold, or design a Metaflow flow or pipeline; convert a plain
  Python or ETL script into a structured flow with start/process/end steps; fan
  out over a list of items and aggregate results (foreach, branch, join); pass
  data between steps; set per-step resources, GPUs, retries, or other step
  decorators; pull from or write to data sources within a flow; schedule or
  deploy to Argo or Step Functions; resume or rerun a failed flow from a
  specific step; debug step, join, or artifact errors; or read artifacts and
  results from past runs via the Client API. Trigger whenever "Metaflow,"
  "FlowSpec," `metaflow run/resume`, or these flow-building, fan-out, resume, or
  artifact concepts appear — even if no specific decorator is named. Do not
  trigger for other orchestrators (Prefect, Airflow, Argo CD) or generic Python
  parallelism unrelated to Metaflow.
---

# Building Metaflow Workflows

Metaflow is a Python framework for building and running data/ML workflows. This
skill captures how to structure a flow, move data through it, configure it, and
ship it to production.

## Mental model

Metaflow is **dataflow programming**. A flow is a directed graph of *steps*; the
graph defines order, and data flows forward along the edges.

- A **flow** is a class that subclasses `FlowSpec`.
- A **step** is a method decorated with `@step`. Each step is an atomic
  checkpoint — it either succeeds whole or fails whole, and its results are
  persisted so you can resume from it.
- **Artifacts** are the data channel: any instance variable you assign
  (`self.x = ...`) is automatically persisted and becomes readable as `self.x`
  in every step that runs after it. You don't serialize, save, or thread state
  manually — assigning to `self` *is* the data passing mechanism.
- The graph is built by each step calling `self.next(...)` to name its
  successor(s).

Keep this distinction in mind: the *flow class* is orchestration (the graph,
config, decorators); the real *business logic* should live in plain importable
modules that steps call into. A flow that inlines hundreds of lines of logic is
hard to test and read — push that into `lib/`-style modules and keep steps thin.

## Anatomy at a glance

```python
from metaflow import FlowSpec, Parameter, step

class MyFlow(FlowSpec):
    alpha = Parameter("alpha", help="A tunable", default=0.5)

    @step
    def start(self):            # REQUIRED entry point
        self.data = [1, 2, 3]
        self.next(self.process)

    @step
    def process(self):
        self.total = sum(self.data) * self.alpha   # reads start's artifact
        self.next(self.end)

    @step
    def end(self):              # REQUIRED terminal step; no self.next()
        print(self.total)

if __name__ == "__main__":
    MyFlow()
```

Rules that always hold:
- Exactly one `start` and one `end` step are required.
- Every step except `end` must call `self.next(...)`.
- `end` (and join steps) are the only steps that don't transition onward.
- The `if __name__ == "__main__": MyFlow()` footer makes the file runnable.

Run it: `python myflow.py run`. Inspect the graph without executing:
`python myflow.py show`. See all params: `python myflow.py run --help`.

## Authoring checklist

When writing or reviewing a flow, work through these:

1. **Steps small but meaningful.** A step is a checkpoint and a unit of retry,
   resourcing, and resume. Aim for steps that do one coherent thing. Splitting
   too finely adds overhead; bundling too much makes failures expensive to retry.
2. **Initialize artifacts in `start`.** If later steps may be skipped on a
   short-circuit path (early exit to `end`, conditional branches), set every
   such artifact to a sane default (`0`, `[]`, `None`) in `start`. This
   guarantees the artifact always exists in the datastore regardless of path,
   so `end` / monitoring code never hits `AttributeError`. This is a common
   production pattern.
3. **Keep logic in importable modules.** Steps should orchestrate; put parsing,
   transforms, API clients, and SQL in separate modules and import them inside
   the step (local imports keep flow module-load fast and let `@pypi`/`@conda`
   environments resolve cleanly). Metaflow auto-packages files in the flow's
   directory and subdirectories.
4. **Pin dependency versions** in `@pypi`/`@conda` for reproducibility.
5. **Prefer `resume` while iterating.** When a step fails, fix the code and run
   `python myflow.py resume` — it reuses successful steps' artifacts and re-runs
   from the failure, instead of recomputing everything.
6. **Accumulate soft failures rather than crashing** when processing many
   items. A common pattern is `self.failures = []` in `start`, append
   `{id, step, reason}` dicts as items fail, and report the tally in `end`.
   Reserve hard exceptions (and `@retry`) for infrastructure failures.

## Decision guides

**Parameter vs Config vs IncludeFile** — how to feed values into a flow:

| Use            | When                                                                  |
|----------------|-----------------------------------------------------------------------|
| `Parameter`    | A value a user/orchestrator sets per run from the CLI or trigger UI.  |
| `Config`       | A structured config object resolved at deploy time; can also set Parameter defaults and feed decorator arguments. Best for env-specific (dev/staging/prod) settings. |
| `IncludeFile`  | You need the *contents* of a local file (data, template, model) baked into the run. |

**static branch vs foreach vs conditional** — how to fan out / choose paths:

| Use            | When                                                                  |
|----------------|-----------------------------------------------------------------------|
| static branch  | A fixed, known set of parallel steps (`self.next(a, b)`), joined later.|
| `foreach`      | Data-driven parallelism: run the same step once per item in a list.   |
| conditional    | Pick exactly one of several successors based on a value; no join needed (`self.next({...}, condition="attr")`). |

**@pypi vs @conda vs custom image** — how to provide dependencies:

| Use            | When                                                                  |
|----------------|-----------------------------------------------------------------------|
| `@pypi`        | Pure-Python PyPI packages; pin exact versions.                        |
| `@conda`       | Non-Python/system deps (CUDA, compiled scientific libs), GPU stacks.  |
| custom image   | Heavy system-level setup, browsers, large precompiled binaries.       |

## Reference files

Read the relevant file for depth when the task touches it:

- `references/flow-anatomy.md` — FlowSpec, `@step`, start/end rules, linear
  transitions, and the `run` / `show` / `resume` CLI.
- `references/data-passing.md` — artifacts, static branches & joins, `foreach`,
  conditional transitions, `merge_artifacts`, and the join/branch gotchas.
- `references/parameters-and-config.md` — `Parameter`, `Config` (+ parsers and
  `config_expr`), `IncludeFile`, and how they interact with `resume`.
- `references/decorators.md` — step-level and flow-level decorators, decorator
  stacking order, and `--with` CLI overrides at deploy time.
- `references/client-and-deploy.md` — Client API (`Flow`/`Run`/`Step`/`Task`),
  the `current` singleton, namespaces via `@project`, and deploying/scheduling
  on Argo Workflows or Step Functions.

## Templates

Copy and adapt these runnable starting points:

- `templates/linear_flow.py` — minimal start → process → end with a Parameter.
- `templates/branching_flow.py` — static branch + join, `foreach` + join, and a
  conditional transition, all in one annotated file.
- `templates/config_flow.py` — `Config` driven by a JSON parser, feeding both a
  Parameter default and a decorator argument via `config_expr`.

Validate any template or new flow with `python flow.py show` — it builds and
checks the graph (start/end present, transitions resolve, joins well-formed)
without executing any step.
