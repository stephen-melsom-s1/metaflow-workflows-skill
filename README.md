# metaflow-workflows skill

An [Agent Skill](https://skills.sh) for authoring, refactoring, and debugging
[Metaflow](https://metaflow.org) workflows — Python `FlowSpec` flows.

It teaches an agent how a well-structured flow looks, how data moves between
steps via artifacts, how to configure flows (`Parameter` / `Config` /
`IncludeFile`), the common step- and flow-level decorators, the Client API, and
deployment to Argo Workflows / AWS Step Functions. It ships three runnable,
verified template flows (linear, branching, config-driven).

## Install

```bash
npx skills add stephen-melsom-s1/metaflow-workflows-skill
```

## Layout

```
skills/metaflow-workflows/
  SKILL.md                       # entry point: mental model, checklist, decision guides
  references/                    # load-on-demand depth
    flow-anatomy.md
    data-passing.md
    parameters-and-config.md
    decorators.md
    client-and-deploy.md
  templates/                     # copy-and-adapt starting points (run on Metaflow 2.19+)
    linear_flow.py
    branching_flow.py
    config_flow.py
```

## License

MIT
