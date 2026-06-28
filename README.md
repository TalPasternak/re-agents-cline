# RE-Agents (Cline edition)

An AI-agent-assisted methodology for software requirements engineering,
implemented as a set of [Cline](https://cline.bot) personas. An analyst
converses with the personas to build a structured requirements model and
generates a System/Subsystem Specification (SSS) from it.

## Quick orientation

- **For the design** — `docs/design-principles.md`.
- **For day-to-day work** — `.clinerules` is auto-loaded by Cline in
  every session; `personas/` contains the six activity-specific
  persona files.
- **For the model on disk** — `model/` is the canonical source of truth.
  `systems/` declares the specified-system(s) for which an SSS is
  generated.
- **For tooling** — `tools/validate.py` checks the model against the
  semantic rules; `tools/generate_sss.py` renders the SSS.

## Working with the project in Cline

Open this folder in VS Code with the Cline extension. Open a Cline panel
and start a fresh session for each persona-based activity:

```
Please adopt the context-identifier persona. Read .clinerules,
then personas/context-identifier.md, then the current state of
model/components/ and model/interfaces/. Summarise what you understand
about the project state, then await my input.
```

Use **Plan mode** for clarification and option-offering work. Switch to
**Act mode** to commit changes. Approve each file write individually
while you're iterating; auto-approval can come later.

## Project history

This project is the **Cline-native rebuild** of an earlier Claude Code
PoC (`https://github.com/TalPasternak/re-agents-poc`). The PoC validated
the methodology; the rebuild adapts it to a different runtime
environment with a sharper metamodel based on standard SE practice
(MIL-STD-498 / EIA-632 family).
