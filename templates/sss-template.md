# {{specified_system.name}} — System/Subsystem Specification

> Generated from the work-item model on {{generation.date}}.
> Specified-system: `{{specified_system.id}}`.

{{specified_system.description}}

## 1. System Context

The system being specified consists of the following components. All
other components in the work-item model are external relative to this
specified-system; `Human` components are external by definition.

### 1.1 Components inside the specified-system

{{components: where=id in specified_system.included_components, group_by=component_type}}

### 1.2 External entities

{{components: where=id not in specified_system.included_components or component_type=Human, group_by=component_type}}

### 1.3 Interfaces

Interfaces touching the specified-system boundary (i.e. connecting an
included component to an external one) are listed first; fully internal
interfaces and fully external interfaces follow.

{{interfaces}}

### 1.4 Context diagram

{{diagram: context, specified_system=<this>}}

## 2. Capabilities

The capabilities of the components inside the specified-system,
organised hierarchically.

{{capability-tree: where=root_implemented_by in specified_system.included_components}}

### Capability diagram

{{diagram: capability-hierarchy, specified_system=<this>}}

## 3. Stakeholder Requirements

Requirements as originally expressed by stakeholders, before
IEEE-29148 transformation.

{{stakeholder-requirements}}

## 4. System Requirements

System requirements derived from process analysis, grouped by the
capability they realise. Each shows the stakeholder requirement(s) it
refers to.

{{system-requirements: group_by=realising_capability}}

## 5. Use Cases

The use cases authored against this specified-system, in full.

{{use-cases: where=specified_system_id=<this>}}

## 6. Processes

Each process below realises one or more use cases. Mermaid sequence
diagrams are reproduced verbatim from the model.

{{processes: where=specified_system_id=<this>, with=embedded-mermaid}}

## 7. Conceptual Domain Model

The domain vocabulary the system operates on. Class diagrams and
glossary are reproduced from `model/domain/`.

{{domain-model}}

## 8. Traceability

A matrix linking system requirements to the stakeholder requirements
they refer to and the capabilities that realise them.

{{traceability-matrix: rows=system-requirement, cols=stakeholder-requirement+capability}}

---

<!--
Placeholders use {{...}} syntax. They are resolved by tools/generate_sss.py
against the model and the chosen specified-system file. Sections with no
content render as "*(no entries)*" unless the placeholder is followed by
{{omit-if-empty}}, in which case the entire section is omitted.

See docs/design-principles.md for the relationship between this template
and the work-item model.
-->
