# Work-Item Model

The canonical source of truth for the requirements model. Files are
YAML; one entity (or relationship, or use case, or domain doc) per file.

## Layout

```
model/
  components/                    one YAML per Component
  capabilities/                  one YAML per Capability
  interfaces/                    one YAML per Interface
  processes/                     one YAML per Process
  stakeholder-requirements/      one YAML per StakeholderRequirement
  system-requirements/           one YAML per SystemRequirement
  relationships/                 one YAML per Relationship
  use-cases/                     Markdown narratives (not metamodel)
  domain/                        UML class diagrams + glossary (Markdown)
```

## ID conventions

Stable slug-style IDs, prefixed by kind:

| Prefix | Entity |
|---|---|
| `c-` | Component |
| `cap-` | Capability |
| `if-` | Interface |
| `proc-` | Process |
| `str-` | StakeholderRequirement |
| `sr-` | SystemRequirement |
| `rel-` | Relationship |
| `uc-` | use case |

## Schema

See `docs/design-principles.md` §3.3 for the full metamodel. The
validator (`tools/validate.py`) enforces the eight semantic rules plus
schema constraints.

## Provenance

Every entity and relationship carries a provenance block:

```yaml
provenance:
  activity: context | first-level | use-case | process | conceptual | import
  mode: plan | act
  rationale: <one line>
  created: <YYYY-MM-DD>
  last_modified: <YYYY-MM-DD>
```

This is how cross-activity side effects are surfaced — see
`docs/design-principles.md` §4.5.

## What is *not* in this folder

- **Specified-system declarations** — they live in `systems/`. The
  boundary between "inside the system" and "outside" is not in the
  work-item model.
- **Generated documents** — they live in `output/` and are produced
  by `tools/generate_sss.py`.
