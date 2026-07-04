#!/usr/bin/env python3
"""
validate.py — Work-item model validator for the RE-Agents Cline project.

Loads all YAML under ./model and runs the eight semantic checks defined in
docs/design-principles.md §3.3:

  1. No cycles in the SUB_COMPONENT_OF hierarchy.
  2. No cycles in the SUB_CAPABILITY_OF hierarchy.
  3. Every capability belongs (via its root) to a component.
  4. Every system requirement belongs (via leaf cap -> root cap -> component).
  5. Sub-component requirements must REFINES a parent-component requirement.
  6. Only leaf capabilities may be REALIZED_BY a system requirement.
  7. Only root capabilities may be IMPLEMENTED_BY a component.
  8. Every component named in any Process.mermaid_code exists in the model.
     Plus: every process activates >=1 capability;
           software_kind only on allowed component_types.

Exits 0 if no violations, 1 otherwise. Writes a human-readable report to
stdout.

Usage:
    python tools/validate.py [--model-root PATH]

Requires: PyYAML.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    print("Error: PyYAML is required. Install with: pip install pyyaml", file=sys.stderr)
    sys.exit(2)


# ---------------------------------------------------------------------------
# Constants from the metamodel
# ---------------------------------------------------------------------------

ALLOWED_COMPONENT_TYPES = {
    "System", "Sub-system", "Human", "Functional", "CSCI", "HWCI",
}
ALLOWED_SOFTWARE_KIND_VALUES = {"Gateway", "Data Store", "Service", "UI"}
SOFTWARE_KIND_ALLOWED_ON = {"System", "Sub-system", "Functional", "CSCI"}

ALLOWED_RELATIONSHIPS = {
    # relationship_type -> (allowed_source_entity_type, allowed_target_entity_type)
    "SUB_COMPONENT_OF":  ("Component",            "Component"),
    "SUB_CAPABILITY_OF": ("Capability",           "Capability"),
    "REFINES":           ("__same_req_kind__",    "__same_req_kind__"),
    "IMPLEMENTED_BY":    ("Capability",           "Component"),
    "REALIZED_BY":       ("SystemRequirement",    "Capability"),
    "ACTIVATES":         ("Process",              "Capability"),
    "CONNECTS_TO":       ("Interface",            "Component"),
    "REFERS_TO":         ("SystemRequirement",    "StakeholderRequirement"),
}


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

def load_yaml_files(directory: Path) -> list[dict]:
    """Load every *.yaml in directory (non-recursively)."""
    out = []
    if not directory.is_dir():
        return out
    for p in sorted(directory.glob("*.yaml")):
        try:
            with p.open() as f:
                data = yaml.safe_load(f)
            if not isinstance(data, dict):
                continue
            data["__source_file__"] = str(p.relative_to(directory.parent.parent))
            out.append(data)
        except yaml.YAMLError as e:
            print(f"  ! YAML parse error in {p}: {e}", file=sys.stderr)
    return out


def load_model(model_root: Path) -> dict[str, list[dict]]:
    """Load everything under model/ into a dict by entity-type folder name."""
    return {
        "components":              load_yaml_files(model_root / "components"),
        "capabilities":            load_yaml_files(model_root / "capabilities"),
        "interfaces":              load_yaml_files(model_root / "interfaces"),
        "processes":               load_yaml_files(model_root / "processes"),
        "stakeholder_requirements": load_yaml_files(model_root / "stakeholder-requirements"),
        "system_requirements":      load_yaml_files(model_root / "system-requirements"),
        "relationships":            load_yaml_files(model_root / "relationships"),
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def index_by_id(entities: list[dict]) -> dict[str, dict]:
    return {e["id"]: e for e in entities if "id" in e}


def find_cycles(adjacency: dict[str, list[str]]) -> list[list[str]]:
    """Tarjan-style DFS cycle finder. Returns list of cycles as node lists."""
    cycles = []
    color = {n: 0 for n in adjacency}  # 0 = white, 1 = grey, 2 = black
    stack: list[str] = []

    def dfs(node: str):
        color[node] = 1
        stack.append(node)
        for nxt in adjacency.get(node, []):
            if color.get(nxt, 0) == 1:
                # found a back-edge; extract the cycle
                idx = stack.index(nxt)
                cycles.append(stack[idx:] + [nxt])
            elif color.get(nxt, 0) == 0:
                dfs(nxt)
        stack.pop()
        color[node] = 2

    for n in list(adjacency):
        if color.get(n, 0) == 0:
            dfs(n)
    return cycles


def relationships_of(relationships: list[dict], rtype: str) -> list[dict]:
    return [r for r in relationships if r.get("relationship_type") == rtype]


def entity_type_of(entity_id: str, model: dict) -> str | None:
    """Determine the metamodel type of an entity by where it lives."""
    type_map = {
        "components":               "Component",
        "capabilities":             "Capability",
        "interfaces":               "Interface",
        "processes":                "Process",
        "stakeholder_requirements": "StakeholderRequirement",
        "system_requirements":      "SystemRequirement",
    }
    for folder, type_name in type_map.items():
        if any(e.get("id") == entity_id for e in model[folder]):
            return type_name
    return None


def parse_mermaid_participants(mermaid_code: str) -> set[str]:
    """Extract participant IDs from sequenceDiagram mermaid code.

    Looks for `participant <id>` and the LHS/RHS of arrow lines like
    `<lhs>->><rhs>: message`. Returns the set of identifier-like tokens.

    IDs follow the slug convention: alphanumeric, optionally separated by
    single hyphens (no trailing hyphen). This prevents the parser from
    consuming a leading hyphen of an arrow into the preceding ID.
    """
    if not mermaid_code:
        return set()

    SLUG = r"[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*"
    ARROW = r"(?:-->>?|->>?|--\)|-\)|--x|-x)"
    arrow_re = re.compile(rf"^({SLUG})\s*{ARROW}\s*({SLUG})\s*:\s*")
    participant_re = re.compile(rf"^participant\s+({SLUG})(?:\s+as\s+.+)?$")

    participants: set[str] = set()
    for line in mermaid_code.splitlines():
        line = line.strip()
        m = participant_re.match(line)
        if m:
            participants.add(m.group(1))
            continue
        m = arrow_re.match(line)
        if m:
            participants.add(m.group(1))
            participants.add(m.group(2))

    return participants


# ---------------------------------------------------------------------------
# Rule implementations
# ---------------------------------------------------------------------------

class ValidationReport:
    def __init__(self):
        self.errors: list[tuple[str, str]] = []   # (rule, message)
        self.warnings: list[tuple[str, str]] = [] # (rule, message)

    def err(self, rule: str, msg: str):
        self.errors.append((rule, msg))

    def warn(self, rule: str, msg: str):
        self.warnings.append((rule, msg))

    def ok(self) -> bool:
        return not self.errors


def rule_schema(model: dict, report: ValidationReport) -> None:
    """Schema-level checks: types are in the closed list, software_kind only
    on allowed types, every required field present."""
    for c in model["components"]:
        cid = c.get("id", "<no-id>")
        ctype = c.get("component_type")
        if ctype not in ALLOWED_COMPONENT_TYPES:
            report.err(
                "schema",
                f"Component {cid}: component_type={ctype!r} not in "
                f"{sorted(ALLOWED_COMPONENT_TYPES)}",
            )
        sk = c.get("software_kind")
        if sk is not None:
            if sk not in ALLOWED_SOFTWARE_KIND_VALUES:
                report.err(
                    "schema",
                    f"Component {cid}: software_kind={sk!r} not in "
                    f"{sorted(ALLOWED_SOFTWARE_KIND_VALUES)}",
                )
            if ctype not in SOFTWARE_KIND_ALLOWED_ON:
                report.err(
                    "schema",
                    f"Component {cid}: software_kind set but component_type="
                    f"{ctype!r} is not in {sorted(SOFTWARE_KIND_ALLOWED_ON)}",
                )

    for iface in model["interfaces"]:
        iid = iface.get("id", "<no-id>")
        conn = iface.get("connected_component_ids", [])
        if not isinstance(conn, list) or len(conn) < 2:
            report.err(
                "schema",
                f"Interface {iid}: connected_component_ids must list >=2 components",
            )

    for r in model["relationships"]:
        rid = r.get("id", "<no-id>")
        rtype = r.get("relationship_type")
        if rtype not in ALLOWED_RELATIONSHIPS:
            report.err(
                "schema",
                f"Relationship {rid}: relationship_type={rtype!r} not in "
                f"{sorted(ALLOWED_RELATIONSHIPS)}",
            )
            continue
        src = r.get("source_id")
        tgt = r.get("target_id")
        src_type = entity_type_of(src, model)
        tgt_type = entity_type_of(tgt, model)
        if src_type is None:
            report.err("schema", f"Relationship {rid}: source_id {src} not found")
            continue
        if tgt_type is None:
            report.err("schema", f"Relationship {rid}: target_id {tgt} not found")
            continue
        expected_src, expected_tgt = ALLOWED_RELATIONSHIPS[rtype]
        if rtype == "REFINES":
            if src_type != tgt_type or src_type not in ("SystemRequirement", "StakeholderRequirement"):
                report.err(
                    "schema",
                    f"Relationship {rid} (REFINES): source and target must both be "
                    f"the same requirement kind; got {src_type} -> {tgt_type}",
                )
        else:
            if src_type != expected_src:
                report.err(
                    "schema",
                    f"Relationship {rid} ({rtype}): source must be {expected_src}, got {src_type}",
                )
            if tgt_type != expected_tgt:
                report.err(
                    "schema",
                    f"Relationship {rid} ({rtype}): target must be {expected_tgt}, got {tgt_type}",
                )


def rule_1_component_cycles(model: dict, report: ValidationReport) -> None:
    """Rule 1: No cycles in SUB_COMPONENT_OF."""
    adj: dict[str, list[str]] = defaultdict(list)
    for r in relationships_of(model["relationships"], "SUB_COMPONENT_OF"):
        adj[r["source_id"]].append(r["target_id"])
    for cycle in find_cycles(dict(adj)):
        report.err("rule-1", f"Component-hierarchy cycle: {' -> '.join(cycle)}")


def rule_2_capability_cycles(model: dict, report: ValidationReport) -> None:
    """Rule 2: No cycles in SUB_CAPABILITY_OF."""
    adj: dict[str, list[str]] = defaultdict(list)
    for r in relationships_of(model["relationships"], "SUB_CAPABILITY_OF"):
        adj[r["source_id"]].append(r["target_id"])
    for cycle in find_cycles(dict(adj)):
        report.err("rule-2", f"Capability-hierarchy cycle: {' -> '.join(cycle)}")


def capability_roots(model: dict) -> dict[str, str]:
    """For each capability id, return the id of its root (top of SUB_CAPABILITY_OF chain).
    Cycles are skipped to avoid infinite loops (caught by rule 2)."""
    parent: dict[str, str] = {}
    for r in relationships_of(model["relationships"], "SUB_CAPABILITY_OF"):
        parent[r["source_id"]] = r["target_id"]
    root_of: dict[str, str] = {}
    for cap in model["capabilities"]:
        cap_id = cap["id"]
        seen, current = set(), cap_id
        while current in parent and current not in seen:
            seen.add(current)
            current = parent[current]
        root_of[cap_id] = current
    return root_of


def rule_3_capability_belongs_to_component(model: dict, report: ValidationReport) -> None:
    """Rule 3: every capability's root must be IMPLEMENTED_BY some component."""
    impl_by = {
        r["source_id"]: r["target_id"]
        for r in relationships_of(model["relationships"], "IMPLEMENTED_BY")
    }
    roots = capability_roots(model)
    for cap in model["capabilities"]:
        root = roots.get(cap["id"])
        if root not in impl_by:
            report.err(
                "rule-3",
                f"Capability {cap['id']}: its root {root} is not IMPLEMENTED_BY any component",
            )


def rule_4_sysreq_belongs_to_component(model: dict, report: ValidationReport) -> None:
    """Rule 4: every system requirement must trace via REALIZED_BY -> capability ->
    root -> IMPLEMENTED_BY -> component."""
    impl_by = {
        r["source_id"]: r["target_id"]
        for r in relationships_of(model["relationships"], "IMPLEMENTED_BY")
    }
    realized_by = {
        r["source_id"]: r["target_id"]
        for r in relationships_of(model["relationships"], "REALIZED_BY")
    }
    roots = capability_roots(model)
    for sr in model["system_requirements"]:
        cap = realized_by.get(sr["id"])
        if cap is None:
            report.err("rule-4", f"SystemRequirement {sr['id']}: no REALIZED_BY link")
            continue
        root = roots.get(cap)
        if root not in impl_by:
            report.err(
                "rule-4",
                f"SystemRequirement {sr['id']}: traces to capability {cap}, "
                f"whose root {root} is not IMPLEMENTED_BY any component",
            )


def rule_5_subcomponent_req_refines_parent(model: dict, report: ValidationReport) -> None:
    """Rule 5: a sysreq attached to a sub-component must REFINES a sysreq
    attached to its parent component."""
    sub_of = {
        r["source_id"]: r["target_id"]
        for r in relationships_of(model["relationships"], "SUB_COMPONENT_OF")
    }
    impl_by = {
        r["source_id"]: r["target_id"]
        for r in relationships_of(model["relationships"], "IMPLEMENTED_BY")
    }
    realized_by = {
        r["source_id"]: r["target_id"]
        for r in relationships_of(model["relationships"], "REALIZED_BY")
    }
    roots = capability_roots(model)
    refines = defaultdict(set)
    for r in relationships_of(model["relationships"], "REFINES"):
        refines[r["source_id"]].add(r["target_id"])

    # Build: component_id -> set of sysreq ids attached to it
    reqs_by_component = defaultdict(set)
    for sr in model["system_requirements"]:
        cap = realized_by.get(sr["id"])
        if cap is None:
            continue
        comp = impl_by.get(roots.get(cap))
        if comp:
            reqs_by_component[comp].add(sr["id"])

    for sr in model["system_requirements"]:
        cap = realized_by.get(sr["id"])
        if cap is None:
            continue
        comp = impl_by.get(roots.get(cap))
        if comp is None:
            continue
        parent_comp = sub_of.get(comp)
        if parent_comp is None:
            continue  # comp is a root; rule doesn't apply
        parent_reqs = reqs_by_component.get(parent_comp, set())
        if not refines[sr["id"]] & parent_reqs:
            report.err(
                "rule-5",
                f"SystemRequirement {sr['id']} (on sub-component {comp}) "
                f"does not REFINES any system requirement on parent {parent_comp}",
            )


def rule_6_only_leaf_realized_by(model: dict, report: ValidationReport) -> None:
    """Rule 6: REALIZED_BY may only target a leaf capability."""
    # A leaf capability has no incoming SUB_CAPABILITY_OF (no child).
    has_children: set[str] = {
        r["target_id"]
        for r in relationships_of(model["relationships"], "SUB_CAPABILITY_OF")
    }
    for r in relationships_of(model["relationships"], "REALIZED_BY"):
        cap = r["target_id"]
        if cap in has_children:
            report.err(
                "rule-6",
                f"REALIZED_BY {r.get('id', '?')}: target capability {cap} is not "
                f"a leaf (it has sub-capabilities)",
            )


def rule_7_only_root_implemented_by(model: dict, report: ValidationReport) -> None:
    """Rule 7: IMPLEMENTED_BY may only originate from a root capability."""
    # A root capability has no outgoing SUB_CAPABILITY_OF (no parent).
    has_parent: set[str] = {
        r["source_id"]
        for r in relationships_of(model["relationships"], "SUB_CAPABILITY_OF")
    }
    for r in relationships_of(model["relationships"], "IMPLEMENTED_BY"):
        cap = r["source_id"]
        if cap in has_parent:
            report.err(
                "rule-7",
                f"IMPLEMENTED_BY {r.get('id', '?')}: source capability {cap} is "
                f"not a root (it has a parent capability)",
            )


def rule_8_mermaid_participants_exist(model: dict, report: ValidationReport) -> None:
    """Rule 8: every component named in any Process.mermaid_code must exist."""
    comp_ids = {c["id"] for c in model["components"]}
    for proc in model["processes"]:
        if proc.get("diagram_type") != "SEQUENCE":
            continue
        named = parse_mermaid_participants(proc.get("mermaid_code", ""))
        for n in named:
            if n not in comp_ids:
                report.err(
                    "rule-8",
                    f"Process {proc['id']}: mermaid participant {n!r} "
                    f"is not a Component in the model",
                )


def rule_process_activates(model: dict, report: ValidationReport) -> None:
    """Every Process must ACTIVATES >=1 Capability."""
    activations = defaultdict(int)
    for r in relationships_of(model["relationships"], "ACTIVATES"):
        activations[r["source_id"]] += 1
    for proc in model["processes"]:
        if activations.get(proc["id"], 0) == 0:
            report.err(
                "process-activates",
                f"Process {proc['id']}: must ACTIVATES at least one capability",
            )


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def run_all_rules(model: dict) -> ValidationReport:
    """Run every semantic + schema check on the given loaded model.
    Reusable by other tools (e.g. import_csv.py) that need to validate
    a candidate model before committing it to disk.
    """
    report = ValidationReport()
    rule_schema(model, report)
    rule_1_component_cycles(model, report)
    rule_2_capability_cycles(model, report)
    rule_3_capability_belongs_to_component(model, report)
    rule_4_sysreq_belongs_to_component(model, report)
    rule_5_subcomponent_req_refines_parent(model, report)
    rule_6_only_leaf_realized_by(model, report)
    rule_7_only_root_implemented_by(model, report)
    rule_8_mermaid_participants_exist(model, report)
    rule_process_activates(model, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument(
        "--model-root",
        type=Path,
        default=Path("model"),
        help="Path to model/ directory (default: ./model)",
    )
    args = parser.parse_args()

    if not args.model_root.is_dir():
        print(f"Error: model root {args.model_root} not a directory", file=sys.stderr)
        sys.exit(2)

    model = load_model(args.model_root)
    report = run_all_rules(model)

    # Summary
    counts = {k: len(v) for k, v in model.items()}
    print("=" * 60)
    print("RE-Agents Model Validation")
    print("=" * 60)
    print("Model statistics:")
    for k, n in counts.items():
        print(f"  {k:30s} {n:4d}")
    print()

    if report.errors:
        print(f"VALIDATION FAILED — {len(report.errors)} error(s):")
        for rule, msg in report.errors:
            print(f"  [{rule}] {msg}")
    else:
        print("VALIDATION PASSED — no errors.")

    if report.warnings:
        print(f"\nWarnings ({len(report.warnings)}):")
        for rule, msg in report.warnings:
            print(f"  [{rule}] {msg}")

    sys.exit(0 if report.ok() else 1)


if __name__ == "__main__":
    main()
