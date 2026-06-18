# Decorators

Decorators attach behavior to a step or to the whole flow. Step decorators sit
above `@step`; flow decorators sit above the class.

## Decorator stacking

`@step` must be the **innermost** decorator on a step (closest to the `def`).
Other step decorators stack above it in any order — they configure independent
concerns (resources, retries, environment), so order rarely matters
semantically. A typical stack:

```python
@resources(cpu=2, memory=4096)
@retry(times=2)
@catch(var="error")
@step
def process(self):
    ...
```

You can also apply decorators flow-wide at the command line with `--with`,
which is how production deploys commonly add retries/compute without editing
code (see "CLI overrides" below).

## Failure handling (step-level)

```python
from metaflow import retry, catch, timeout, step

@retry(times=3, minutes_between_retries=2)   # re-run on failure (max 4 times)
@step
def flaky(self): ...

@catch(var="error", print_exception=True)    # catch exception, keep going
@step
def risky(self):
    # on failure, self.error holds the exception and the step completes
    ...

@timeout(minutes=30)                          # seconds=/minutes=/hours=
@step
def bounded(self): ...
```

- `@retry` is for **transient/infra** failures (network, rate limits,
  preemption). It surfaces only the last attempt's artifacts.
- `@catch` lets the flow continue past a failed step; pair with `@retry` to
  catch only after retries are exhausted. Downstream steps inspect `self.error`.
- `@timeout` bounds runaway steps; the resulting exception can be caught by
  `@catch`.

## Resources and compute (step-level)

```python
from metaflow import resources, kubernetes, batch, step

@resources(cpu=4, memory=16000, gpu=1)   # portable request; honored by the backend
@step
def heavy(self): ...

@kubernetes(cpu=4, memory=16000)         # run this step on Kubernetes
@step
def on_k8s(self): ...

@batch(cpu=2, memory=8000)               # run this step on AWS Batch
@step
def on_batch(self): ...
```

`memory` is in MB. `@resources` is backend-agnostic — the same step runs
locally or, when a compute decorator/flag is active, on the cluster with those
requests.

## Dependencies (step- and flow-level)

```python
from metaflow import pypi, conda, pypi_base, conda_base, step

@pypi(packages={"pandas": "2.2.0", "scikit-learn": "1.5.0"}, python="3.12")
@step
def model(self): ...

# Flow-level base environment for every step:
@pypi_base(packages={"pandas": "2.2.0"}, python="3.12")
class MyFlow(FlowSpec):
    ...
```

- `@pypi` / `@conda` create isolated, reproducible per-step environments. Pin
  exact versions.
- `@pypi_base` / `@conda_base` set a flow-wide base; step-level `@pypi`/`@conda`
  augment it.
- Deploy/run with `--environment=pypi` (or `=conda`) to activate resolution.

## Environment and secrets (step-level)

```python
from metaflow import environment, secrets, step

@environment(vars={"TZ": "UTC", "LOG_LEVEL": "INFO"})
@step
def configured(self): ...

@secrets(sources=["my/secret/path"])   # inject secret keys as env vars
@step
def authed(self):
    import os
    token = os.environ["API_TOKEN"]    # provided by the secret
    ...
```

`@secrets` pulls from the configured secrets backend (e.g. AWS Secrets Manager)
and exposes the secret's keys as environment variables for that step only.

## Visualization (step-level)

```python
from metaflow import card, current, step
from metaflow.cards import Table

@card                                  # auto-generates an HTML report for the step
@step
def report(self):
    current.card.append(Table.from_dict({"metric": ["acc"], "value": [0.95]}))
    self.next(self.end)
```

Cards are safe in production — a card failure won't fail the step. View with
`python flow.py card view <step>`.

## Flow-level decorators

```python
from metaflow import FlowSpec, project, schedule, trigger, trigger_on_finish

@project(name="fraud")                 # namespace/group runs under a project
@schedule(cron="0 8 * * *")            # or daily=True / weekly=True
@trigger(event="new_data")             # start when a named event fires
class MyFlow(FlowSpec):
    ...
```

- `@project(name=...)` groups a flow's runs into an isolated namespace — useful
  when several related flows share a project and you deploy dev/staging/prod
  variants. See client-and-deploy.md for how namespaces affect the Client API.
- `@schedule` defines a production schedule (applied when you deploy with
  `argo-workflows create` / `step-functions create`).
- `@trigger(event=...)` / `@trigger_on_finish(flow=...)` start a deployed flow
  on an external event or when another flow finishes — the basis for
  event-driven pipelines.

## CLI overrides at deploy/run time

Any decorator can be layered on for the whole flow from the command line with
`--with`, without editing the class. This is the common way to add retries and
compute in a deploy step:

```bash
python flow.py --with retry --environment=pypi argo-workflows create
python flow.py run --with 'kubernetes:cpu=4,memory=16000'
```
