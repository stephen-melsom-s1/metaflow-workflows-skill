# Flow anatomy

## FlowSpec and @step

A flow is a class subclassing `FlowSpec`. Steps are methods decorated with
`@step`. The set of `self.next()` calls across the steps defines the execution
graph.

```python
from metaflow import FlowSpec, step

class LinearFlow(FlowSpec):

    @step
    def start(self):
        self.x = 1
        self.next(self.a)

    @step
    def a(self):
        self.x += 1
        self.next(self.end)

    @step
    def end(self):
        print(self.x)   # 2

if __name__ == "__main__":
    LinearFlow()
```

### Required structure

- **`start`** is the single entry point. Execution always begins here.
- **`end`** is the single terminal step. It must not call `self.next()`.
- Every other step must call `self.next(...)` exactly once to declare its
  successor(s).
- The graph must be connected and acyclic in its static form (loops are
  expressed via conditional transitions, not by re-entering an earlier step
  arbitrarily — see data-passing.md).

### Why steps matter

Each step is:
- an **atomic checkpoint** — it succeeds or fails as a unit, and its artifacts
  are persisted on success so a later `resume` can start from it;
- the **unit of retry, resourcing, and scheduling** — decorators like `@retry`,
  `@resources`, `@kubernetes` apply per step;
- the **unit of parallelism** — branches and `foreach` fan out at step
  boundaries.

Keep steps coherent and not too long-running. A useful rule of thumb: a step
should be small enough that re-running it on failure is cheap, but meaningful
enough to be worth a checkpoint.

## The CLI

```bash
python flow.py show          # print the graph + step docstrings; no execution
python flow.py run           # run end-to-end locally
python flow.py run --help    # list all Parameters and run options
python flow.py run --max-workers 4   # cap local parallelism for branches/foreach
```

### Resuming

`resume` reuses the artifacts of already-successful steps and re-executes from
the point of failure (or a chosen step). This is the fast iteration loop: a step
fails, you fix the code, you `resume`.

```bash
python flow.py resume                     # resume the most recent run from its failed step
python flow.py resume --origin-run-id 42  # resume a specific prior run
python flow.py resume <step_name>         # resume starting at a named step
```

Notes:
- Parameters cannot be changed on `resume` — runs are meant to be reproducible.
  If you need different parameters, start a fresh `run`.
- After a successful `resume` confirms the fix, do a clean full `run` to verify
  the flow end-to-end.

## Running on remote compute

The same flow runs locally or on a cluster — only the decorators/flags change.
Add `@kubernetes` / `@batch` to steps, or apply them at the command line for the
whole flow with `--with`:

```bash
python flow.py run --with kubernetes
python flow.py run --with 'kubernetes:cpu=4,memory=16000'
```

See decorators.md for resource and compute decorators, and client-and-deploy.md
for production deployment.
