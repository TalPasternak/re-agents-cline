# Tools

Python scripts the personas can invoke during sessions.

## `validate.py`

Runs the eight semantic checks defined in `docs/design-principles.md`
§3.3. Loads all YAML under `model/` and reports violations.

```bash
python tools/validate.py
```

Exit code 0 = clean, 1 = errors found. Personas should run this after
every set of writes during an Act-mode burst.

Requires: PyYAML (`pip install pyyaml`).

## `generate_sss.py`

**Currently a stub.** Will render the SSS from the work-item model
plus a chosen specified-system. When implemented:

```bash
python tools/generate_sss.py systems/ecommerce-platform.yaml
```

Writes `output/<specified-system-id>-sss.md` and
`output/generation-report.md`.

## Requirements

```bash
pip install pyyaml
```

That's the only third-party dependency for the current implementation.
The generator (when built) may add Jinja2 or similar template
rendering. Keep dependencies minimal — easier to deploy in restricted
environments.
