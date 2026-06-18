#!/usr/bin/env python3
"""Config-driven flow: a JSON Config parsed/validated at load time, feeding both
a decorator argument (via config_expr) and step logic.

Provide a config file, e.g. config.json:
    {"batch_size": 64, "step_memory": 4096, "greeting": "hello"}

Run:      python config_flow.py --config app config.json run
Inspect:  python config_flow.py --config app config.json show

If no --config is given, the default file below is used.
"""
import json

from metaflow import Config, FlowSpec, config_expr, resources, step


def parse_config(txt: str) -> dict:
    """Validate/normalize raw config text into a dict.

    Swap this for a Pydantic model (AppConfig.model_validate_json(txt)
    .model_dump()) when you want schema enforcement. Here we keep it dependency
    free and just apply defaults.
    """
    raw = json.loads(txt)
    return {
        "batch_size": int(raw.get("batch_size", 32)),
        "step_memory": int(raw.get("step_memory", 2048)),
        "greeting": str(raw.get("greeting", "hi")),
    }


class ConfigFlow(FlowSpec):
    """A flow configured by a parsed Config object."""

    # `app` is the config name; values are read via self.app.<field>.
    app = Config("app", default="config.json", parser=parse_config)

    @resources(memory=config_expr("app.step_memory"))
    @step
    def start(self):
        """Resource request is driven by the config via config_expr."""
        print(f"{self.app['greeting']} — batch_size={self.app.batch_size}")
        self.batches = list(range(0, 100, self.app.batch_size))
        self.next(self.end)

    @step
    def end(self):
        print(f"prepared {len(self.batches)} batches")


if __name__ == "__main__":
    ConfigFlow()
