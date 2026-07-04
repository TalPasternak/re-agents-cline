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

## `import_csv.py`

Bulk-imports work-items from a CSV file, driven by a mapping YAML the
model-importer persona prepares. Transactional: builds the merged
model in memory, runs the full validator, and writes nothing if
validation fails.

```bash
python tools/import_csv.py --mapping examples/capabilities.import-mapping.yaml
python tools/import_csv.py --mapping <path> --dry-run   # validate only
```

Exit code 0 = all files written and validated, 1 = validation failed
(no writes), 2 = mapping error.

See `examples/capabilities.import-mapping.yaml` for the mapping file
format. Key features:

- One CSV = one entity type per import run.
- Optional `relationships:` block generates foreign-key relationships
  (e.g. `SUB_CAPABILITY_OF` from a `parent` column) with slugification
  by default.
- ID collisions with existing entries halt the import.
- Provenance (`activity: import`) added to every created entry.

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
