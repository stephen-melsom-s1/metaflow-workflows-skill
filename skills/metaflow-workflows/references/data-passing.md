# Data passing: artifacts, branches, foreach, joins

## Artifacts — the forward data channel

Any instance variable assigned in a step (`self.x = ...`) is an **artifact**:
automatically serialized, persisted in the datastore, and available as `self.x`
in every step that runs afterward. There is no separate save/load step.

```python
@step
def start(self):
    self.config = {"lr": 0.01}
    self.rows = load_rows()
    self.next(self.train)

@step
def train(self):
    print(self.config["lr"])     # read prior artifact
    self.model = fit(self.rows)  # new artifact, visible downstream
    self.next(self.end)
```

Artifacts are also how you inspect a run afterward via the Client API
(`run.data.model`) — see client-and-deploy.md.

## Static branches and joins

To run a fixed set of steps in parallel, pass several successors to
`self.next`. The branches must reconverge at a **join** step, whose signature
takes `inputs`.

```python
@step
def start(self):
    self.x = 10
    self.next(self.branch_a, self.branch_b)   # fan out

@step
def branch_a(self):
    self.result = self.x * 2
    self.next(self.join)

@step
def branch_b(self):
    self.result = self.x + 5
    self.next(self.join)

@step
def join(self, inputs):
    # Reach into each incoming branch by step name:
    self.total = inputs.branch_a.result + inputs.branch_b.result
    self.next(self.end)
```

## foreach — data-driven parallelism

`foreach="attr"` runs the next step once per element of the list named by
`attr`. Inside the fanned-out step, `self.input` is the current element and
`self.index` is its position. A join collects all the parallel tasks.

```python
@step
def start(self):
    self.items = ["a", "b", "c"]
    self.next(self.process, foreach="items")

@step
def process(self):
    self.out = self.input.upper()   # self.input = current item
    self.next(self.join)

@step
def join(self, inputs):
    self.results = [task.out for task in inputs]   # iterate all branches
    self.next(self.end)
```

`inputs` is iterable over the parallel tasks (and also supports name access in
the static-branch case). Use list/dict comprehensions over `inputs` to gather
per-branch artifacts.

## merge_artifacts — propagating unchanged artifacts through a join

At a join, artifacts set *before* the branches flow in via `inputs`, but they
are not automatically re-attached to `self`. `self.merge_artifacts(inputs)`
copies through all **unambiguous** artifacts (those with a single consistent
value across the incoming branches) so you don't have to reassign each by hand.
It's a method on `FlowSpec` — call it as `self.merge_artifacts(...)`, not a
top-level import.

```python
@step
def join(self, inputs):
    self.merge_artifacts(inputs)                 # propagate everything unambiguous
    # or scope it:
    self.merge_artifacts(inputs, include=["config"])
    self.merge_artifacts(inputs, exclude=["result"])
    self.total = sum(i.result for i in inputs)   # resolve the ambiguous one
    self.next(self.end)
```

### The join gotcha

If the *same* artifact was modified to *different* values in different branches,
it is **ambiguous** at the join. `self.merge_artifacts` will raise rather than guess,
and reading `self.that_artifact` directly is unreliable. Always disambiguate
explicitly by reading from `inputs.<branch>.<artifact>` (or by excluding it from
the merge and computing the resolved value yourself). Treat artifacts as
immutable across a branch: don't mutate a shared object in two branches and
expect a sensible merged value.

## Conditional transitions — choose one path, no join

To pick exactly one successor based on an artifact's value, pass a mapping plus
`condition=` to `self.next`. Only the matched branch runs, so **no join step is
needed** — the branches can each flow straight to `end`.

```python
@step
def route(self):
    self.needs_retry = self.sparse_count > 0
    self.next(
        {True: self.broaden_search, False: self.finalize},
        condition="needs_retry",
    )
```

The mapping keys are matched against the value of the named attribute. This is
the idiomatic way to express either/or routing and simple loops (map a value
back to an earlier step) without the bookkeeping of a static branch + join.
