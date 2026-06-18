#!/usr/bin/env python3
"""Minimal linear Metaflow flow: start -> process -> end, with a Parameter.

Run:        python linear_flow.py run
            python linear_flow.py run --multiplier 3
Inspect:    python linear_flow.py show
"""
from metaflow import FlowSpec, Parameter, step


class LinearFlow(FlowSpec):
    """A three-step linear flow demonstrating artifacts and a Parameter."""

    multiplier = Parameter(
        "multiplier",
        help="Factor applied to the summed input data.",
        default=2,
        type=int,
    )

    @step
    def start(self):
        """Entry point: produce the input artifact."""
        # Any attribute assigned to self is persisted and readable downstream.
        self.numbers = [1, 2, 3, 4, 5]
        self.next(self.process)

    @step
    def process(self):
        """Transform the artifact from `start`, using the Parameter."""
        self.result = sum(self.numbers) * self.multiplier
        self.next(self.end)

    @step
    def end(self):
        """Terminal step: no self.next()."""
        print(f"result = {self.result}")


if __name__ == "__main__":
    LinearFlow()
