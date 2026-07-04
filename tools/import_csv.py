#!/usr/bin/env python3
"""
import_csv.py — Bulk-import work-items into the model from a CSV file,
driven by a mapping YAML that the model-importer persona prepares.

Transactional: builds all entities and relationships in memory, merges
with the existing model, runs the full validator on the merged result.
If validation fails, writes nothing and exits non-zero. If it passes,
writes all the files and reports.

The mapping file declares:
  - which CSV to read
  - which entity type each row becomes (target_entity_type)
  - which folder under model/ receives the files (target_folder)
  - how to construct each entity's id (id.from_template + slug_source)
  - which CSV column maps to which entity field (field_mapping)
  - fixed values added to every entity (fixed_values)
  - optionally, relationships to generate from foreign-key columns

See examples/capabilities.import-mapping.yaml for a worked example.

Usage:
    python tools/import_csv.py --mapping <mapping-file>
    python tools/import_csv.py --mapping <mapping-file> --dry-run

--dry-run: run through validation but do not write any files.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    print("Error: PyYAML is required. Install with: pip install pyyaml", file=sys.stderr)
    sys.exit(2)

# Import validator machinery. Assumes we're run from repo root so
# 'tools' is on sys.path via being the invocation dir.
sys.path.insert(0, str(Path(__file__).parent))
from validate import load_model, run_all_rules  # noqa: E402


# ---------------------------------------------------------------------------
# Mapping and CSV loading
# ---------------------------------------------------------------------------

def load_mapping(path: Path) -> dict:
    with path.open() as f:
        m = yaml.safe_load(f)
    if not isinstance(m, dict):
        raise ValueError(f"Mapping file {path} did not parse to a dict")
    for req in ("csv_file", "target_entity_type", "target_folder", "id", "field_mapping"):
        if req not in m:
            raise ValueError(f"Mapping file missing required key: {req}")
    if "from_template" not in m["id"] or "slug_source" not in m["id"]:
        raise ValueError("mapping.id requires from_template and slug_source")
    return m


def read_csv_rows(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------
# Slug generation
# ---------------------------------------------------------------------------

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    """Lower, replace non-alphanumeric runs with '-', strip edges."""
    s = _SLUG_RE.sub("-", text.strip().lower()).strip("-")
    return s or "item"


# ---------------------------------------------------------------------------
# Entity construction
# ---------------------------------------------------------------------------

TARGET_ENTITY_TO_FOLDER_KEY = {
    "Component":              "components",
    "Capability":             "capabilities",
    "Interface":              "interfaces",
    "Process":                "processes",
    "StakeholderRequirement": "stakeholder_requirements",
    "SystemRequirement":      "system_requirements",
    "Relationship":           "relationships",
}


def build_entity_from_row(row: dict, mapping: dict, today: str) -> dict:
    """Turn one CSV row into an entity dict, ready to write as YAML."""
    slug_source = mapping["id"]["slug_source"]
    if slug_source not in row:
        raise ValueError(f"slug_source column '{slug_source}' not in CSV headers")
    slug = slugify(row[slug_source])
    ent_id = mapping["id"]["from_template"].format(slug=slug)

    entity: dict[str, Any] = {"id": ent_id}

    # Fixed values first (so field_mapping can override if needed)
    for k, v in mapping.get("fixed_values", {}).items():
        entity[k] = _deepcopy_with_dates(v, today)

    # Field mapping: entity_field <- csv_column
    for entity_field, csv_col in mapping["field_mapping"].items():
        if csv_col in row and row[csv_col] not in (None, ""):
            entity[entity_field] = row[csv_col]

    # Ensure provenance has both date fields if a provenance block was templated
    prov = entity.get("provenance")
    if isinstance(prov, dict):
        prov.setdefault("created", today)
        prov.setdefault("last_modified", today)

    return entity


def _deepcopy_with_dates(value, today):
    """Recursive deep copy replacing sentinel string 'TODAY' with today's date."""
    if isinstance(value, dict):
        return {k: _deepcopy_with_dates(v, today) for k, v in value.items()}
    if isinstance(value, list):
        return [_deepcopy_with_dates(v, today) for v in value]
    if value == "TODAY":
        return today
    return value


def build_relationships_from_row(
    row: dict, entity: dict, mapping: dict, rel_id_counter: dict, today: str
) -> list[dict]:
    """Build zero or more relationship dicts implied by this row.

    Column values used as relationship endpoints (source_from_column /
    target_from_column) are slugified by default, so that a parent-column
    holding human-readable text like "Manage Orders" resolves to the
    entity id built via the same slug rules ("cap-manage-orders").
    Opt out with `slugify_target: false` or `slugify_source: false` when
    the CSV holds exact IDs.
    """
    out: list[dict] = []
    for rel_spec in mapping.get("relationships", []):
        rtype = rel_spec["relationship_type"]
        # Determine source
        if rel_spec.get("source") == "this":
            src = entity["id"]
        elif "source_from_column" in rel_spec:
            col_val = row.get(rel_spec["source_from_column"], "").strip()
            if not col_val and rel_spec.get("skip_if_blank", True):
                continue
            if rel_spec.get("slugify_source", True):
                col_val = slugify(col_val)
            src = _prefix(col_val, rel_spec.get("source_prefix", ""))
        else:
            raise ValueError(f"Relationship {rtype}: neither source nor source_from_column set")
        # Determine target
        if rel_spec.get("target") == "this":
            tgt = entity["id"]
        elif "target_from_column" in rel_spec:
            col_val = row.get(rel_spec["target_from_column"], "").strip()
            if not col_val and rel_spec.get("skip_if_blank", True):
                continue
            if rel_spec.get("slugify_target", True):
                col_val = slugify(col_val)
            tgt = _prefix(col_val, rel_spec.get("target_prefix", ""))
        else:
            raise ValueError(f"Relationship {rtype}: neither target nor target_from_column set")

        rel_id_counter[rtype] = rel_id_counter.get(rtype, 0) + 1
        rid = f"rel-{rtype.lower().replace('_', '-')}-{entity['id']}-{rel_id_counter[rtype]}"
        rel = {
            "id": rid,
            "relationship_type": rtype,
            "source_id": src,
            "target_id": tgt,
            "provenance": {
                "activity": "import",
                "mode": "act",
                "rationale": f"Auto-generated from CSV row for {entity['id']}",
                "created": today,
                "last_modified": today,
            },
        }
        out.append(rel)
    return out


def _prefix(value: str, pfx: str) -> str:
    if not pfx:
        return value
    if value.startswith(pfx):
        return value
    return pfx + value


# ---------------------------------------------------------------------------
# Merging with existing model
# ---------------------------------------------------------------------------

def merge_into_model(model: dict, new_entities: list[dict], new_relationships: list[dict],
                     target_folder_key: str) -> tuple[dict, set[str]]:
    """Return (merged_model, id_collisions). Does not mutate the original model."""
    merged = {k: list(v) for k, v in model.items()}
    existing_ids: set[str] = set()
    for entities in merged.values():
        for e in entities:
            eid = e.get("id")
            if eid:
                existing_ids.add(eid)

    collisions: set[str] = set()
    for e in new_entities:
        if e["id"] in existing_ids:
            collisions.add(e["id"])
        else:
            existing_ids.add(e["id"])
            merged[target_folder_key].append(e)
    for r in new_relationships:
        if r["id"] in existing_ids:
            collisions.add(r["id"])
        else:
            existing_ids.add(r["id"])
            merged["relationships"].append(r)
    return merged, collisions


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------

def write_entities(entities: list[dict], target_dir: Path) -> list[Path]:
    """Write each entity as a YAML file. Returns paths written."""
    written = []
    for e in entities:
        path = target_dir / f"{e['id']}.yaml"
        with path.open("w") as f:
            yaml.safe_dump(e, f, sort_keys=False, allow_unicode=True)
        written.append(path)
    return written


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--mapping", type=Path, required=True,
                        help="Path to the mapping YAML file")
    parser.add_argument("--model-root", type=Path, default=Path("model"),
                        help="Path to model/ directory (default: ./model)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate but do not write any files")
    args = parser.parse_args()

    if not args.mapping.is_file():
        print(f"Error: mapping file {args.mapping} not found", file=sys.stderr)
        sys.exit(2)

    # Load and validate the mapping
    try:
        mapping = load_mapping(args.mapping)
    except ValueError as e:
        print(f"Error parsing mapping: {e}", file=sys.stderr)
        sys.exit(2)

    csv_path = Path(mapping["csv_file"])
    if not csv_path.is_absolute():
        csv_path = args.mapping.parent / csv_path if not csv_path.exists() else csv_path
    if not csv_path.is_file():
        print(f"Error: CSV file {csv_path} not found", file=sys.stderr)
        sys.exit(2)

    target_type = mapping["target_entity_type"]
    if target_type not in TARGET_ENTITY_TO_FOLDER_KEY:
        print(f"Error: target_entity_type {target_type!r} not recognised", file=sys.stderr)
        sys.exit(2)
    folder_key = TARGET_ENTITY_TO_FOLDER_KEY[target_type]
    target_dir = args.model_root.parent / mapping["target_folder"] \
        if not Path(mapping["target_folder"]).is_absolute() \
        else Path(mapping["target_folder"])
    # Actually the target_folder is usually relative to repo root
    target_dir = Path(mapping["target_folder"])
    if not target_dir.is_dir():
        print(f"Error: target folder {target_dir} does not exist", file=sys.stderr)
        sys.exit(2)

    # Read the CSV and build entities/relationships in memory
    rows = read_csv_rows(csv_path)
    if not rows:
        print(f"Warning: CSV {csv_path} has no data rows. Nothing to do.")
        sys.exit(0)

    today = date.today().isoformat()
    entities: list[dict] = []
    relationships: list[dict] = []
    rel_id_counter: dict[str, int] = {}
    try:
        for i, row in enumerate(rows, start=2):  # start=2 because header is line 1
            entity = build_entity_from_row(row, mapping, today)
            entities.append(entity)
            relationships.extend(build_relationships_from_row(
                row, entity, mapping, rel_id_counter, today
            ))
    except (ValueError, KeyError) as e:
        print(f"Error processing CSV row {i}: {e}", file=sys.stderr)
        sys.exit(2)

    print("=" * 60)
    print(f"CSV import preview: {args.mapping}")
    print("=" * 60)
    print(f"  CSV rows read:            {len(rows)}")
    print(f"  Entities to be created:   {len(entities)}  ({target_type})")
    print(f"  Relationships to create:  {len(relationships)}")
    print()

    # Load existing model, merge, validate
    existing_model = load_model(args.model_root)
    merged, collisions = merge_into_model(
        existing_model, entities, relationships, folder_key
    )
    if collisions:
        print("Import would produce ID collisions with existing entries:")
        for cid in sorted(collisions):
            print(f"  - {cid}")
        print("\nNo files written.")
        sys.exit(1)

    report = run_all_rules(merged)
    if not report.ok():
        print(f"VALIDATION FAILED — {len(report.errors)} error(s) in the merged model:")
        for rule, msg in report.errors:
            print(f"  [{rule}] {msg}")
        print("\nNo files written. Fix the mapping or the source CSV and retry.")
        sys.exit(1)

    if args.dry_run:
        print("Dry run: validation passed. No files written.")
        sys.exit(0)

    # Write everything
    entity_paths = write_entities(entities, target_dir)
    rel_paths = write_entities(relationships, args.model_root / "relationships")

    print(f"Wrote {len(entity_paths)} entity file(s) to {target_dir}")
    print(f"Wrote {len(rel_paths)} relationship file(s) to {args.model_root / 'relationships'}")
    print()
    print("VALIDATION PASSED — all writes committed.")
    sys.exit(0)


if __name__ == "__main__":
    main()
