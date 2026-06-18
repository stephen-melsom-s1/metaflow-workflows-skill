# Client API, the current singleton, and deployment

## The Client API — inspect past runs

The Client API reads any persisted run's artifacts and metadata. The object
hierarchy is `Flow → Run → Step → Task`, and `.data` exposes artifacts.

```python
from metaflow import Flow

flow = Flow("MyFlow")
run = flow.latest_run                 # or flow.latest_successful_run
print(run.id, run.successful, run.finished_at)

# Artifacts of the run (read from the end/most-recent task):
model = run.data.model
config = run.data.config

# Drill into a specific step/task:
task = run["train"].task
acc = task.data.accuracy

# Iterate history:
for r in flow:
    if r.successful and "production" in r.tags:
        print(r.id, r.created_at)
```

Tagging helps organize runs operationally:

```python
run.add_tag("blessed")
run.replace_tag("candidate", "blessed")
```

This is the right tool for notebooks, post-run analysis, downloading an
artifact, or wiring one flow's output into another's inputs.

## The current singleton — runtime context inside a step

Inside a running step, `current` exposes identifiers about the in-flight
execution. Useful for logging, idempotency keys, and building event payloads.

```python
from metaflow import current, step

@step
def trigger_downstream(self):
    print(current.flow_name)    # "MyFlow"
    print(current.run_id)       # e.g. "42" or an Argo run id
    print(current.step_name)    # "trigger_downstream"
    print(current.task_id)
    print(current.retry_count)  # 0 on first attempt, >0 on retries
    print(current.pathspec)     # "MyFlow/42/trigger_downstream/0"
    print(current.namespace)
    self.next(self.end)
```

A common production use is stamping `current.run_id` into emitted records/events
so downstream systems can correlate and deduplicate.

## Namespaces and @project

The Client API is scoped by **namespace**. By default that's the user who ran
the flow, so `Flow("MyFlow").latest_run` returns *your* latest run. `@project`
places runs in a project namespace, and production deployments run in a shared
namespace. To read across namespaces:

```python
from metaflow import namespace, Flow

namespace(None)                       # see all namespaces
run = Flow("MyFlow").latest_run
namespace("production:my_project")    # scope to a specific project namespace
```

## Deployment — Argo Workflows and Step Functions

A flow runs unchanged locally; deployment registers it with a production
orchestrator. Argo Workflows (on Kubernetes) is the common target; AWS Step
Functions is the AWS-native alternative.

```bash
# Create / update the deployed workflow on Argo:
python flow.py --environment=pypi argo-workflows create
python flow.py --environment=pypi argo-workflows create --update

# Operate it:
python flow.py argo-workflows trigger          # kick off a run
python flow.py argo-workflows list-runs
python flow.py argo-workflows status <run-id>

# AWS Step Functions equivalent:
python flow.py step-functions create
```

- `@schedule` on the flow becomes the production schedule at `create` time.
- `@trigger` / `@trigger_on_finish` wire event- and flow-completion triggers.
- A typical deploy command layers in retries and the dependency environment:
  `python flow.py --with retry --environment=pypi argo-workflows create`.

### Programmatic deployment — Deployer

For deploying/triggering from Python (e.g. CI, an orchestration script):

```python
from metaflow import Deployer

deployed = Deployer("flow.py").argo_workflows().create()
triggered = deployed.trigger(alpha=0.05)
# triggered.run is None until the run's first task starts; poll if you need it.
```
