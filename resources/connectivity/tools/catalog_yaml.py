"""Read one domain's catalog YAML into the shapes the connectivity tools use.

Reads `resources/test_yamls/<domain>/yaml/*.yaml` directly, so reference answers follow from
the source evidence alone and not from any published graph artifact.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

TEST_YAMLS = Path(__file__).resolve().parents[2] / "test_yamls"


def domain_dir(domain: str) -> Path:
    return TEST_YAMLS / domain / "connectivity"


def yaml_dir(domain: str) -> Path:
    return TEST_YAMLS / domain / "yaml"


def read_catalog(ydir: Path) -> tuple[dict, dict]:
    """Return (nodes document, entity-relationships document) for the YAML files in ydir.

    The nodes document has `version` (a digest of the YAML files), `logical_identities`
    (a list of {identity_id, name, description}) and `nodes`.
    """
    files = sorted(ydir.glob("*.yaml"))
    digest = hashlib.sha256()
    identities, nodes, rels = [], [], []
    for f in files:
        text = f.read_text()
        digest.update(f.name.encode() + b"\0" + text.encode())
        doc = yaml.safe_load(text) or {}
        for iid, v in (doc.get("logical_identities") or {}).items():
            identities.append({"identity_id": iid, **(v or {})})
        nodes.extend(doc.get("nodes") or [])
        rels.extend(doc.get("entity_relationships") or [])
    for n in nodes:
        n.setdefault("entity_definitions", [])
    version = digest.hexdigest()[:16]
    return ({"version": version, "logical_identities": identities, "nodes": nodes},
            {"version": version, "entity_relationships": rels})
