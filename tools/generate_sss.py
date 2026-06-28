#!/usr/bin/env python3
"""
generate_sss.py — Render the System/Subsystem Specification from the
work-item model, a specified-system file, and templates/sss-template.md.

STATUS: stub. The placeholder-resolution logic is not implemented yet;
this script currently runs the validator and prints what it *would* do.

When implemented, it will:
  1. Load the work-item model (delegating to validate.py's loaders).
  2. Load the specified-system file.
  3. Load templates/sss-template.md.
  4. Validate the model. If validation fails, write
     output/generation-report.md with violations and exit non-zero.
  5. Resolve each {{...}} placeholder in the template against the model
     and specified-system, producing output/<specified_system_id>-sss.md.
  6. Embed Process.mermaid_code verbatim.
  7. Compute the context diagram and capability-tree diagram from the
     relationship graph.
  8. Write output/generation-report.md listing what was rendered,
     skipped, and unused.

Usage (when implemented):
    python tools/generate_sss.py systems/ecommerce-platform.yaml
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument(
        "specified_system",
        type=Path,
        help="Path to the systems/<name>.yaml file to generate for",
    )
    parser.add_argument(
        "--model-root", type=Path, default=Path("model"),
    )
    parser.add_argument(
        "--template", type=Path, default=Path("templates/sss-template.md"),
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("output"),
    )
    args = parser.parse_args()

    print(f"[stub] Would generate SSS for {args.specified_system}")
    print(f"[stub] Using model at {args.model_root}")
    print(f"[stub] Using template at {args.template}")
    print(f"[stub] Writing to {args.output_dir}")
    print()
    print("First, running validation:")
    print()

    result = subprocess.run(
        [sys.executable, "tools/validate.py", "--model-root", str(args.model_root)],
        check=False,
    )
    if result.returncode != 0:
        print("Validation failed. Would write generation-report.md instead of SSS.")
        sys.exit(1)

    print("Validation passed. SSS generation not yet implemented (this is a stub).")
    print("See tools/generate_sss.py header for what this script will do once finished.")


if __name__ == "__main__":
    main()
