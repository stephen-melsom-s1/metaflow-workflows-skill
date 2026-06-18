#!/usr/bin/env python3
"""Branching patterns in one flow: static branch + join, foreach + join, and a
conditional transition (no join needed).

Graph:
    start
      |-- even_branch --|
      |-- odd_branch  --|--> collect (join) --> prepare (foreach split)
                                                    |--> fan_out (per item)
                                                            |--> reduce (join)
                                                                   |--> route --(condition)--> big | small --> end

Run:      python branching_flow.py run
Inspect:  python branching_flow.py show
"""
from metaflow import FlowSpec, step


class BranchingFlow(FlowSpec):
    """Demonstrates static branches, foreach, and conditional routing."""

    @step
    def start(self):
        self.values = [1, 2, 3, 4, 5, 6]
        # Static branch: two named successors run in parallel.
        self.next(self.even_branch, self.odd_branch)

    @step
    def even_branch(self):
        self.subtotal = sum(v for v in self.values if v % 2 == 0)
        self.next(self.collect)

    @step
    def odd_branch(self):
        self.subtotal = sum(v for v in self.values if v % 2 == 1)
        self.next(self.collect)

    @step
    def collect(self, inputs):
        """Join the static branches. `subtotal` differs per branch, so it is
        ambiguous — read it explicitly from each input rather than via self.

        A step cannot be both a join (takes `inputs`) and a foreach split, so
        the fan-out happens in the separate `prepare` step below."""
        self.total = inputs.even_branch.subtotal + inputs.odd_branch.subtotal
        # Propagate any unambiguous artifacts (e.g. `values`) back onto self.
        self.merge_artifacts(inputs, exclude=["subtotal"])
        self.next(self.prepare)

    @step
    def prepare(self):
        """Build the work list and fan out over it."""
        self.items = list(range(self.total % 4 + 2))
        self.next(self.fan_out, foreach="items")

    @step
    def fan_out(self):
        """Runs once per element of `items`. self.input is the current item."""
        self.squared = self.input * self.input
        self.next(self.reduce)

    @step
    def reduce(self, inputs):
        """Join the foreach: iterate all parallel tasks to gather results."""
        self.sum_of_squares = sum(task.squared for task in inputs)
        self.next(self.route)

    @step
    def route(self):
        """Conditional transition: exactly one successor runs, so no join."""
        self.is_big = self.sum_of_squares >= 10
        self.next({True: self.big, False: self.small}, condition="is_big")

    @step
    def big(self):
        self.label = "big"
        self.next(self.end)

    @step
    def small(self):
        self.label = "small"
        self.next(self.end)

    @step
    def end(self):
        print(f"sum_of_squares={self.sum_of_squares} label={self.label}")


if __name__ == "__main__":
    BranchingFlow()
