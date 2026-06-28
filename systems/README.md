# Specified Systems

Each file in this folder declares one **specified-system** — a named
collection of components that together constitute "the system" for a
particular specification effort.

The same underlying work-item model in `model/` can yield different
SSS documents under different specified-systems. For example, a project
might have:

- `ecommerce-platform.yaml` — the full customer-facing platform
- `payment-service.yaml` — just the payment subsystem, with the rest
  of the platform external
- `mobile-app-only.yaml` — just the mobile clients, with the backend
  external

Each generates its own SSS via `tools/generate_sss.py <system-file>`.

## Creating a specified-system

Copy `TEMPLATE.yaml` to `systems/<your-id>.yaml` and fill in.

This is a **manual file edit**, not a Cline persona task. The analyst
decides which components form the system. (A persona could *help*
suggest a boundary, but the decision is the analyst's.)

## Cline persona dependencies

These personas require a specified-system to operate:

- `use-case-specifier` — use cases describe cross-boundary interactions
- `process-analyst` — processes are authored for a specific
  specified-system (recorded in `Process.specified_system_id`)
- `tools/generate_sss.py` — the generator needs a specified-system to
  decide what's internal and what's external in the rendered document

These personas do **not** depend on a specified-system:

- `context-identifier`, `first-level-analyst`, `conceptual-modeler`,
  `model-importer` — all operate on the boundary-neutral work-item
  model.

## Changing a specified-system

If you change which components are included in a specified-system after
use cases and processes have been authored against it, those artifacts
may become invalid (interactions that were cross-boundary may no longer
be). Re-author affected use cases and processes. The validator will
flag mismatches.

`Human` components are always external regardless of inclusion in any
specified-system.
