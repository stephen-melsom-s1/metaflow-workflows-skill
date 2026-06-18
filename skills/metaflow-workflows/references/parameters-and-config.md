# Parameters, Config, and IncludeFile

These three mechanisms feed external values into a flow. They differ in *when*
the value is resolved and *what shape* it has.

## Parameter — per-run inputs

A `Parameter` is a flow-level class attribute settable from the CLI (or a
trigger UI). It's available as `self.<name>` in every step and is persisted as
an artifact.

```python
from metaflow import FlowSpec, Parameter, JSONType, step

class TrainFlow(FlowSpec):
    alpha = Parameter("alpha", help="Learning rate", default=0.01)
    epochs = Parameter("epochs", help="Epochs", type=int, required=True)
    debug = Parameter("debug", default=False, type=bool)
    grid = Parameter("grid", type=JSONType, default='{"k": 3}')  # structured value

    @step
    def start(self):
        print(self.alpha, self.epochs, self.grid["k"])
        self.next(self.end)
```

```bash
python flow.py run --alpha 0.05 --epochs 10 --grid '{"k": 7}'
```

- Type is inferred from `default` when not given (`default=0.01` → float).
- `required=True` with no default forces the caller to supply it.
- Use `JSONType` for dicts/lists passed as JSON strings.
- **Parameters cannot change on `resume`** — to preserve reproducibility, a
  resumed run keeps the original run's parameter values.

## Config — deploy-time structured configuration

`Config` resolves a structured configuration object (typically from a JSON or
YAML file) at *deploy/run-creation* time. It's more powerful than `Parameter`:
its values can set Parameter defaults and feed *decorator arguments*, which
plain Parameters cannot (decorators are evaluated when the flow class is
defined, before any Parameter value exists).

```python
from metaflow import Config, FlowSpec, step

class MyFlow(FlowSpec):
    config = Config("config", default="configs/config_local.json")

    @step
    def start(self):
        # access by attribute or key:
        print(self.config.batch_size, self.config["region"])
        self.next(self.end)
```

```bash
python flow.py --config config configs/config_prod.json run
```

### Parsing/validating a Config

Pass a `parser` to transform raw file text into the config dict. This is the
clean place to validate with a schema (e.g. Pydantic) so a bad config fails
loudly at load time rather than deep inside a step.

```python
from metaflow import Config, FlowSpec, step
from pydantic import BaseModel

class AppConfig(BaseModel):
    batch_size: int = 32
    region: str = "us-west-2"
    cron_schedule: str

def parse_config(txt: str) -> dict:
    return AppConfig.model_validate_json(txt).model_dump()

class MyFlow(FlowSpec):
    config = Config("config", default="configs/config_local.json", parser=parse_config)
```

### config_expr — feed config values into decorators

Because decorators evaluate at class-definition time, you can't write
`@schedule(cron=self.config.cron_schedule)`. Use `config_expr` to defer the
lookup until the config is resolved:

```python
from metaflow import FlowSpec, config_expr, schedule, resources, step

@schedule(cron=config_expr("config.cron_schedule"))
class MyFlow(FlowSpec):

    @resources(memory=config_expr("config.train_memory"))
    @step
    def train(self):
        ...
```

### Parameter vs Config — choosing

- Caller varies it per run, from CLI/UI → **Parameter**.
- Differs by environment (dev/staging/prod), or must configure a decorator, or
  benefits from schema validation at load → **Config**.
- They compose: a Config commonly supplies the *defaults*, and a Parameter
  offers a per-run override.

## IncludeFile — bake a file's contents into the run

`IncludeFile` reads a local file at run time and carries its contents as an
artifact, so remote steps can use it without separate file distribution.

```python
from metaflow import FlowSpec, IncludeFile, step

class FileFlow(FlowSpec):
    seed_data = IncludeFile("seed_data", default="data/seed.csv", is_text=True)
    model_blob = IncludeFile("model_blob", default="model.pkl", is_text=False)

    @step
    def start(self):
        lines = self.seed_data.splitlines()   # str when is_text=True
        self.next(self.end)
```

- `is_text=True` → contents as `str`; `is_text=False` → `bytes`.
- Use for config files, templates, lookup tables, or small model artifacts that
  must travel with the run.
