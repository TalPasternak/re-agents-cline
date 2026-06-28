# Output

Generated artifacts. Content is gitignored.

`tools/generate_sss.py` writes:

- `<specified-system-id>-sss.md` — the rendered SSS
- `generation-report.md` — what was rendered, skipped, and unused

If the model fails validation, the generator writes only the report and
no SSS.
