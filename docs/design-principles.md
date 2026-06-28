# Design Principles

This document anchors the **RE-Agents Cline project**: a tool for using AI
agents to facilitate software requirements engineering. It captures what
the project is, what we learned from the prior Claude Code proof-of-concept,
and the architectural choices flowing from those lessons.

It is the single document you should read first when joining the project or
returning to it after a gap. Everything else in the repo elaborates on or
implements what is stated here.

## 1. What this project is

The project guides a human analyst through a structured requirements
engineering process for a software (or software-intensive) system. The
analyst converses with AI agent personas, each responsible for a specific
activity. Together they build:

- A **work-item model** — typed entities (components, capabilities,
  interfaces, processes, requirements) with explicit relationships and
  semantic rules. The work-item model is **boundary-neutral**: it
  catalogues things that exist without committing to which of them
  constitute "the system" in any particular document.
- A **conceptual domain model** — the vocabulary the system operates on,
  initially as UML class diagrams, with the modelling paradigm potentially
  evolving.
- A set of **use-case narratives** — prose descriptions that drive process
  analysis and persist into the final deliverable.
- One or more **specified-system files** — declarations of which
  components together constitute "the system" for a particular
  specification effort. A project may have several; different
  specified-systems produce different documents from the same work-item
  model.

The deliverable is a **System/Subsystem Specification (SSS)** — a Markdown
document with embedded Mermaid diagrams, generated from the model by a
deterministic tool, for a chosen specified-system.

## 2. Lessons from the Claude Code PoC

The earlier proof-of-concept on Claude Code subagents validated the
methodology and surfaced several lessons that shape the current design.
They are listed roughly in decreasing order of impact.

### 2.1 The metamodel is the spine

The most valuable artifact from the PoC is the metamodel itself —
entity types, relationship taxonomy, semantic rules. It is testable,
language-independent, and the agents are wrappers around it. In the new
project, the metamodel should be *more* central, not less: it lives as a
canonical specification with a runnable validator, and every persona
defers to it.

### 2.2 The boundary is a view, not a property

A late but important correction from the PoC: the system boundary —
which components count as internal vs. external — is **not** part of the
work-item model. It is a *projection* applied to the model when authoring
a specific document or specifying a use case. The same work-item model
can yield different documents under different boundaries.

The artifact on disk is therefore not called a "boundary" — it is a
**specified-system**, a named collection of components that together
constitute "the system" for some purpose. The boundary is the implicit
line between those components and everything else.

This realisation reframes what `System` and `Sub-system` component
types mean: they are now labels indicating *level of decomposition*,
not commitments about boundary inclusion. A project may contain
multiple `System` components; the specified-system file determines
which ones (and their decompositions) constitute "the system" for any
particular SSS. The "exactly one SYSTEM" rule and the per-process scope
component are gone.

### 2.3 Agent isolation was load-bearing

The PoC's clean separation of activities into separate subagents (each
with its own context, prompt, scope) was what made the design work.
Without it, one agent has to know everything; the prompt bloats; context
contaminates between activities.

Cline does not provide subagent isolation natively. We compensate with
**session discipline**: one persona per session, with the on-disk model
as the handoff between sessions. This makes the isolation explicit and
manual, but it preserves the benefit.

### 2.4 "Don't invent" is the hardest rule to enforce

The recurring failure mode in conversational agents is filling gaps with
plausible-sounding content. The PoC defended against this through
prompt-level rules (interaction modes, the metamodel skill, provenance
metadata). These help but aren't sufficient.

Cline offers a real defence: **per-action approval**. Each model write
needs the analyst's nod before it lands. We use this. Auto-approval is
turned off during PoC iteration. Slower sessions; far fewer hallucinated
entities.

### 2.5 The four interaction modes map naturally to Plan/Act

The four modes (user input, agent clarification, agent options, user
suggestion) were going to be enforced through prompts. In Cline:

- Modes 2 (clarification) and 3 (options) → **Plan mode** (Cline gathers
  context and proposes; nothing written)
- Modes 1 (input) and 4 (suggestion) → **Act mode** (Cline executes
  approved writes)

The Plan/Act distinction is more concrete than the four-mode taxonomy was,
and the personas should embrace it as the primary interaction structure.

### 2.6 Mermaid lives on the model, not in the generator

For Process work-items, the Mermaid source is stored in the model
(`Process.mermaid_code`). The generator embeds it verbatim. This was
decided after considering generating Mermaid from the relationship graph
at render time, which would have constrained how the analyst could tell
the story of a process. Carried over unchanged.

Because each process is authored for a specific specified-system, its
mermaid source bakes in choices that depend on that context (e.g.
whether to collapse internal components into one participant, which
externals to show). If the specified-system changes, the process needs
re-authoring.

### 2.7 Provenance metadata is worth its cost

Every entity records which activity and which interaction mode produced
or last modified it. This was invaluable during design conversations and
remains so. Continued in the new project.

### 2.8 Level-of-analysis is not the same as the metamodel

The original framing "only the SYSTEM has capabilities" was a
level-of-analysis rule masquerading as a metamodel rule. The metamodel
permits any Component to be `IMPLEMENTED_BY` a capability. Top-level
analysis typically attaches capabilities to high-abstraction components
(`System`, `Sub-system`); lower-level analysis attaches more specific
capabilities to more concrete components (`CSCI`, `Functional`).
Combined with lesson 2.2 (boundary as view), this means capabilities
live on whichever components own them, regardless of which components
are inside any particular specified-system.

### 2.9 Use cases are scaffolding, not metamodel entities

Use cases are narratives — they drive process analysis but are not
typed entities with relationships and rules. They live as Markdown,
they're persistent, and they appear in the generated SSS alongside the
Process work-items they motivated. Each use case is authored against
a specific specified-system (because cross-boundary framing requires
knowing what's inside vs. outside).

### 2.10 ConOps is consumed-and-discarded

The Concept of Operations is an analyst input that gets transformed into
model entries (work-items, sometimes use cases). The ConOps itself is
not a project artifact. This applies to other documents the analyst
brings to a session — interview transcripts, prior SRSs, regulatory
documents. The import persona handles these.

### 2.11 The domain model is a separate parallel model

Domain modelling (UML class diagrams initially) does *not* extend the
work-item metamodel. The work-item model captures what the system does
and what is required. The domain model captures the vocabulary the
system operates on. They are sibling models in the same project, kept
consistent by analyst attention rather than by typed cross-references.

## 3. Conceptual model

### 3.1 The activities

Six activities make up the methodology, each with a corresponding agent
persona. They are not strictly sequential — the analyst chooses which
to run when, and later activities may surface gaps that require revisiting
earlier ones.

| # | Activity | Persona file | Output |
|---|---|---|---|
| 1 | Identify system context | `personas/context-identifier.md` | Components and the interfaces between them (no boundary commitment) |
| 2 | First-level analysis | `personas/first-level-analyst.md` | Capabilities linked to components |
| 3 | Specify use cases | `personas/use-case-specifier.md` | Use-case Markdown narratives, scoped to a specified-system |
| 4 | Analyze process | `personas/process-analyst.md` | Processes (with Mermaid), interfaces, system requirements linked to capabilities and stakeholder requirements — all scoped to the use case's specified-system |
| 5 | Create conceptual domain model | `personas/conceptual-modeler.md` | UML class diagrams + glossary, consistent with requirements |
| 6 | Import model | `personas/model-importer.md` | Candidate work-items extracted from analyst-supplied documents |

Plus one mechanical tool, not a persona:

| Tool | Location | Purpose |
|---|---|---|
| Generate document | `tools/generate_sss.py` | Take a specified-system + the work-item model + the use cases, render an SSS as Markdown + Mermaid |

Specifying a specified-system is not a persona. It's a manual file-editing
task — the analyst lists which components are inside the system for a
given specification effort. A template in `systems/TEMPLATE.yaml` shows
the format.

### 3.2 Data flow between activities

The activities feed one another through the model on disk. Inputs from
outside the project (analyst-supplied) are marked with †. The
specified-system, although a project artifact, is shown here as a
top-level scoping input because it parameterises several activities.

```
ConOps †          ─→  Context-identifier   ─→  Components, Interfaces
                                                    │
                                                    ▼
                                               First-level analyst    ─→  Capabilities linked to components

Specified-system          ┐
Components & interfaces   │
Capabilities              ├─→  Use-case specifier    ─→  Use-case narratives
Stakeholder requirements† │                              (scoped to specified-system)
ConOps †                  ┘

Specified-system            ┐
Use cases                   │
Capabilities                ├─→  Process analyst   ─→  Processes (with Mermaid)
Stakeholder requirements †  │                          Interfaces (added as needed)
                            ┘                          System requirements
                                                       (all scoped to the use case's
                                                        specified-system)

ConOps †                    ┐
Components & capabilities   │
Requirements (both kinds)   ├─→  Conceptual modeler  ─→  Domain model + glossary
                            ┘

External documents †        ─→  Model importer       ─→  Candidate work-items (any type)

Specified-system            ┐
Work-item model             ├─→  Generate SSS tool   ─→  SSS document
Use cases                   ┘
```

### 3.3 The metamodel

Two parallel models live in the project: the **work-item model**
(structured, typed, validated, boundary-neutral) and the **domain model**
(currently UML class diagrams, possibly other paradigms later). Plus a
separate set of **specified-system files** that scope subsets of the
work-item model for document generation.

#### Work-item model

**Six entity types:**

- **Component** — has a required primary type and an optional
  software-kind:
  - `component_type` (required, closed list): `System`, `Sub-system`,
    `Human`, `Functional`, `CSCI`, `HWCI`. Names the level of
    abstraction or category. The taxonomy follows established SE
    practice (MIL-STD-498 / EIA-632 family). `Human` represents human
    roles and is always external to any specified-system; the others
    may be inside or outside.
  - `software_kind` (optional): `Gateway`, `Data Store`, `Service`,
    `UI`. Only valid when `component_type` is `System`, `Sub-system`,
    `Functional`, or `CSCI`. Categorises the software role the
    component plays. Orthogonal to the primary type.

  Forms a `SUB_COMPONENT_OF` hierarchy.
- **Capability** — what a component is capable of doing; forms a
  `SUB_CAPABILITY_OF` hierarchy
- **Interface** — connects 2+ Components via `connected_component_ids`
- **Process** — an interaction sequence; carries `diagram_type`,
  `mermaid_code`, and `specified_system_id` (the specified-system the
  process was authored against)
- **StakeholderRequirement** — analyst-supplied; in stakeholder language
- **SystemRequirement** — derived during process analysis; IEEE 29148
  phrasing ("the system shall …")

**Nine relationship types**, each with strict source/target type pairs:

| Relationship | Source | Target | Meaning |
|---|---|---|---|
| `SUB_COMPONENT_OF` | Component | Component | Child of |
| `SUB_CAPABILITY_OF` | Capability | Capability | Child of |
| `REFINES` | SystemReq / StakeholderReq | same kind | Finer-grained version (within-kind only) |
| `IMPLEMENTED_BY` | Capability | Component | Root capability owned by component |
| `REALIZED_BY` | SystemRequirement | Capability | Requirement realised by leaf capability |
| `ACTIVATES` | Process | Capability | Process exercises capability |
| `CONNECTS_TO` | Interface | Component | Interface attaches to component |
| `REFERS_TO` | SystemRequirement | StakeholderRequirement | System req traces to stakeholder req |

**Seven semantic rules** the validator enforces (one fewer than the PoC
metamodel; the participant-derivation rule weakens, as explained below):

1. No cycles in the component hierarchy.
2. No cycles in the capability hierarchy.
3. Every capability belongs (via its root) to a component.
4. Every system requirement belongs (via capability → root → component)
   to a component.
5. A system requirement attached to a sub-component must `REFINES` some
   system requirement attached to its parent.
6. Only leaf capabilities may be `REALIZED_BY` requirements.
7. Only root capabilities may be `IMPLEMENTED_BY` components.

Plus: every process activates ≥ 1 capability, and every component named
in any `Process.mermaid_code` exists in the model.

What was previously **Rule 8** — that sequence-diagram participants
exactly match a derived participant set — does not survive the boundary
correction. With no per-process scope component, there is no canonical
derivation; the analyst's authoring choice (whether to collapse the
specified-system into one participant or show its components separately)
is a stylistic decision, not a metamodel constraint. The weaker
"all named components exist in the model" rule above replaces it.

#### Domain model

A folder of UML class diagrams expressed as Mermaid `classDiagram`
blocks, with a glossary alongside. The conceptual modeller persona
maintains consistency between the domain model and the work-item
model's requirements — when a requirement uses terminology, that
terminology should appear in the glossary, and any concept the
requirements depend on should appear in some diagram.

The modelling paradigm may change in future (BPMN, ontologies, etc.).
The principle stays: a human-readable representation in the repo,
consistent with the requirements, separate from the work-item model.

#### Specified-system files

Each file in `systems/` declares one specified-system: a name, a short
description, and the list of components that constitute the system for
a particular specification effort. Example sketch:

```yaml
id: ecommerce-platform
name: E-commerce Platform
description: The customer-facing ordering system, exclusive of payment processing.
included_components:
  - c-storefront
  - c-cart
  - c-order-manager
  - c-inventory-service
```

Components not listed are external relative to this specified-system.
`Human` components are always external regardless of inclusion.

A project may contain multiple specified-system files. Each generates a
different document from the same underlying work-item model.

Specified-systems are referenced by `id` from:
- Use case files (via the file's frontmatter)
- `Process.specified_system_id`
- The generator's invocation (`tools/generate_sss.py systems/ecommerce-platform.yaml ...`)

A change to a specified-system invalidates the use cases and processes
authored against it (they may no longer make sense as cross-boundary
interactions). Re-authoring is required.

## 4. Architectural choices for the Cline build

### 4.1 One persona per session

Each persona is intended to occupy a single Cline session. The session
begins with a load sequence ("read `.clinerules`, read the persona file,
read the current state of the relevant `model/` folders, read the
relevant `systems/<name>.yaml` if applicable"). The session ends when
the persona's work is done.

Chaining personas in one session is permitted but discouraged: it costs
tokens, invites context drift, and complicates recovery from agent
errors. The on-disk model is the handoff between sessions; the
conversation is not.

### 4.2 Plan mode for elicitation, Act mode for writing

The four interaction modes from the PoC collapse into two Cline modes:

- **Plan mode**: the persona asks clarification questions (mode 2) and
  offers options (mode 3). No files are written. The analyst reviews,
  pushes back, refines.
- **Act mode**: the persona executes — writes YAML, edits files. Each
  write is approved by the analyst per Cline's per-action gate.

Most sessions follow the pattern: extended time in Plan mode to align
on the change, then Act mode to commit it.

### 4.3 The validator is callable

The work-item model validator (`tools/validate.py`, descended from the
Python parent's `SemanticValidator`) is a script the personas can call
during sessions to check their work. It validates work-item model rules
(boundary-neutral) and does not require a specified-system input. This
replaces the prior approach of trying to enforce rules from a Markdown
skill file.

### 4.4 Specified-systems scope the document, not the work

Activities that produce work-items operate on the boundary-neutral
work-item model. Activities that produce *narrative artifacts* (use
cases, processes' Mermaid) need a specified-system, because their
content is meaningful only relative to a chosen boundary. Document
generation also needs a specified-system.

When a persona requires a specified-system at session start, it reads
the relevant `systems/<name>.yaml` to know what's inside and what's
outside for the current session's purposes.

### 4.5 Cross-activity side effects are surfaced, not hidden

Some activities legitimately introduce entities owned by other
activities — for example, process analysis may introduce new Components
or Interfaces. When this happens, the entity's `provenance` records
which activity introduced it ("introduced during process X"), and the
context-identifier persona surfaces such entries on its next run for
review.

This makes flexibility safe by making it visible: the activity that
produced the side effect cannot quietly forget it.

### 4.6 Personas read from the model; the generator reads from the model

The generator is read-only with respect to the model and the
specified-system. It validates first, refuses to render if validation
fails, and produces a generation report alongside the SSS noting any
unused entities or model gaps. Determinism is required: same model,
same specified-system, byte-identical output.

### 4.7 Provenance on every write

Every entity and relationship carries a provenance block:

```yaml
provenance:
  activity: context | first-level | use-case | process | conceptual | import
  mode: plan | act
  rationale: <one line>
  created: <ISO-8601 date>
  last_modified: <ISO-8601 date>
```

The activity field names the persona that produced the entry, even if
the entry is owned by a different activity in principle.

### 4.8 No CLAUDE.md, no .claude/

The new project does not include `CLAUDE.md` or `.claude/agents/*.md`,
because Cline does not auto-load them. The Cline-native equivalent —
`.clinerules` at the repo root — auto-loads on every session and
contains the same kind of project-orientation content.

The PoC repo's `.claude/` directory and `CLAUDE.md` remain a useful
historical reference (the old repo, not this one), but they are not
mirrored here. Migration is design-level, not file-level.

## 5. What is deliberately not in scope

- **Multi-user collaboration.** A single analyst at a time. If two
  people need to work concurrently, they do so through git, not through
  the agents.
- **Real-time persistence across long-running sessions.** Each session
  is bounded; the model on disk is the persistence layer.
- **Authentication, deployment, hosting.** This is a methodology and a
  set of agent personas, not a deployable service.
- **Non-functional requirement frameworks.** Non-functional requirements
  are captured as `requirement_type: NON_FUNCTIONAL`, but the project
  does not impose a specific NFR taxonomy (FURPS, ISO/IEC 25010, etc.).
  This may be revisited.
- **Alternative modelling paradigms for the domain model.** UML class
  diagrams only, for now. The structure permits substitution later.
- **Automatic adaptation when a specified-system changes.** If the set
  of components in a specified-system changes after use cases or
  processes have been authored against it, those use cases and
  processes are flagged invalid and must be re-authored. The tool does
  not attempt to transform existing artifacts.

## 6. Open questions

- How the model importer should handle ambiguity between candidate
  entity types when extracting from a document.
- Whether the conceptual modeller's glossary should be a single
  Markdown file or per-concept files.
- Whether to use `Logical` or `Functional` as the kept type name for
  the abstract-component category. These were originally listed as two
  values but are interchangeable in this metamodel; this draft uses
  `Functional` for concreteness. Trivial to flip if `Logical` is
  preferred.
- Whether StakeholderRequirements need their own typing (e.g.
  business / functional / regulatory) beyond the existing
  `requirement_type`.
- Whether a specified-system file should list `excluded_components`
  explicitly (a closed-world declaration) in addition to
  `included_components`, or whether "not listed = external" is
  sufficient.

These are deferred until the relevant personas are built and exercised.

---

*This document supersedes the design embedded in the prior Claude Code
PoC. When in doubt about a design choice, refer here first.*
