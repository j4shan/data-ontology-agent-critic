"""Derive logical-entity paths from one domain's catalog YAML (connectivity reference answers).

Reads the catalog YAML through `catalog_yaml.read_catalog`; no graph artifact or graph-core code
is used. Every rule here is restated in `../README.md`.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from catalog_yaml import read_catalog


@dataclass(frozen=True)
class Definition:
    node_id: str
    identity_id: str
    columns: tuple[str, ...]
    unique: object
    total: object
    conforms: object
    entity_universe: str

    @property
    def key(self) -> tuple[str, str, tuple[str, ...]]:
        return (self.node_id, self.identity_id, self.columns)


def _mirror(multiplicity: str) -> str:
    return {"1:many": "many:1", "many:1": "1:many"}.get(multiplicity, multiplicity)


def pivot_multiplicity(a: Definition, b: Definition) -> str:
    """Multiplicity from the entity of `a` to the entity of `b` on their common records.

    `a` unique: an instance of a's entity is in at most one record, so it reaches at most one
    instance of b's entity (many:1 read from a). `b` unique likewise bounds the reverse.
    """
    if a.unique == "unknown" or b.unique == "unknown":
        return "unknown"
    if a.unique and b.unique:
        return "1:1"
    if a.unique:
        return "many:1"
    if b.unique:
        return "1:many"
    return "many:many"


def pivot_match_existence(b: Definition) -> str:
    """Whether every record reached through `a` has a value of b's entity (`b.total`, `b.conforms`)."""
    if b.total is False:
        return "optional"
    if b.total is True and b.conforms is True:
        return "always"
    return "unknown"


def junction_multiplicity(b: Definition, a: Definition) -> str:
    """Relationship between two definitions of one entity (graph-model 3.2), read from b to a."""
    if b.unique == "unknown" or a.unique == "unknown":
        return "unknown"
    if b.unique and a.unique:
        return "1:1"
    if not b.unique and a.unique:
        return "many:1"
    if b.unique and not a.unique:
        return "1:many"
    return "many:many"


class Catalog:
    def __init__(self, ydir: Path) -> None:
        nodes, rels = read_catalog(ydir)
        self.version = nodes["version"]
        self.identities = {i["identity_id"]: i for i in nodes["logical_identities"]}
        self.node_ids = {n["node_id"] for n in nodes["nodes"]}
        self.columns = {n["node_id"]: {c["name"] for c in n.get("columns", [])} for n in nodes["nodes"]}
        self.grain = {n["node_id"]: n.get("grain") for n in nodes["nodes"]}
        self.defs: dict[tuple, Definition] = {}
        # dataset -> entity -> [Definition]
        self.on_dataset: dict[str, dict[str, list[Definition]]] = defaultdict(lambda: defaultdict(list))
        # entity -> set of datasets
        self.datasets_of: dict[str, set[str]] = defaultdict(set)
        for n in nodes["nodes"]:
            for d in n["entity_definitions"]:
                df = Definition(
                    n["node_id"], d["identity_id"], tuple(sorted(d["dataset_columns"])),
                    d["unique"], d["total"], d["conforms"], d["entity_universe"],
                )
                self.defs[df.key] = df
                self.on_dataset[n["node_id"]][df.identity_id].append(df)
                self.datasets_of[df.identity_id].add(n["node_id"])
        for ent in self.on_dataset.values():
            for lst in ent.values():
                lst.sort(key=lambda x: x.columns)
        # entity link graph
        self.links: dict[str, set[str]] = defaultdict(set)
        for node_id, ents in self.on_dataset.items():
            es = list(ents)
            for i, x in enumerate(es):
                if len(ents[x]) > 1:
                    self.links[x].add(x)
                for y in es[i + 1:]:
                    self.links[x].add(y)
                    self.links[y].add(x)
        self.stated = {tuple(r["endpoints"]): r for r in rels["entity_relationships"]}
        self._pivot_cache: dict[tuple[str, str], list[tuple[Definition, Definition]]] = {}

    def dataset_share(self, entity: str) -> float:
        return len(self.datasets_of[entity]) / len(self.node_ids)

    def pivots(self, a_ent: str, b_ent: str) -> list[tuple[Definition, Definition]]:
        """Every ordered pair of distinct definitions (a of a_ent, b of b_ent) on one dataset."""
        key = (a_ent, b_ent)
        if key not in self._pivot_cache:
            out = []
            for node_id in sorted(self.datasets_of[a_ent] & self.datasets_of[b_ent]):
                for a in self.on_dataset[node_id][a_ent]:
                    for b in self.on_dataset[node_id][b_ent]:
                        if a != b:
                            out.append((a, b))
            self._pivot_cache[key] = out
        return self._pivot_cache[key]

    def stated_reading(self, a_ent: str, b_ent: str) -> dict | None:
        """The stated cross-entity relationship for the pair, read from a_ent to b_ent."""
        pair = tuple(sorted((a_ent, b_ent)))
        r = self.stated.get(pair)
        if r is None:
            return None
        if a_ent == b_ent or pair[0] == a_ent:
            return {"multiplicity": r["multiplicity"], "match_existence": r["match_existence"][0],
                    "descriptions": r["descriptions"]}
        return {"multiplicity": _mirror(r["multiplicity"]), "match_existence": r["match_existence"][1],
                "descriptions": r["descriptions"]}

    # ---- path enumeration -------------------------------------------------------------

    def entity_sequences(self, source: str, target: str, max_steps: int):
        """Every logical-entity sequence source..target with linked consecutive entities.

        No logical entity repeats, except that source and target are one entity when the item
        asks for a self relationship. Yields tuples in order of step count, then entity IDs.
        """
        # distance to target within the link graph (excluding self links)
        dist = {target: 0}
        frontier = [target]
        for d in range(1, max_steps + 1):
            nxt = []
            for x in frontier:
                for y in self.links[x]:
                    if y not in dist:
                        dist[y] = d
                        nxt.append(y)
            frontier = nxt
        results = []

        def walk(path: list[str]):
            cur = path[-1]
            steps = len(path) - 1
            for y in sorted(self.links[cur]):
                if y == target:
                    if y == cur and not (source == target and steps == 0):
                        continue
                    results.append(tuple(path + [y]))
                    continue
                if y in path or y == cur:
                    continue
                if steps + 1 + dist.get(y, max_steps + 1) > max_steps:
                    continue
                path.append(y)
                walk(path)
                path.pop()

        if source == target:
            # self relationship: the single step [E, E], and cycles E, X.., E through other entities
            dist[target] = 0
            walk([source])
        else:
            walk([source])
        results = [r for r in results if len(r) - 1 <= max_steps]
        results.sort(key=lambda r: (len(r), r))
        return results

    def supported_pivots(self, seq: tuple[str, ...]):
        """Per step, the pivots that belong to at least one realisation with no same-record junction.

        A realisation picks one pivot per step. Two consecutive pivots meet on the same record
        when the first one's `to` definition is the second one's `from` definition; that
        realisation restates the shorter path that pivots directly from the first `from` to the
        second `to` on the same dataset, so it is not counted.
        Returns (per-step list of supported pivots, per-step count of all pivots).
        """
        layers = [self.pivots(seq[i], seq[i + 1]) for i in range(len(seq) - 1)]
        k = len(layers)
        fwd = [None] * k
        fwd[0] = [True] * len(layers[0])
        for i in range(1, k):
            by_to = defaultdict(int)
            total = 0
            for ok, (a, b) in zip(fwd[i - 1], layers[i - 1]):
                if ok:
                    by_to[b.key] += 1
                    total += 1
            fwd[i] = [total - by_to[a.key] > 0 for (a, b) in layers[i]]
        bwd = [None] * k
        bwd[k - 1] = [True] * len(layers[k - 1])
        for i in range(k - 2, -1, -1):
            by_from = defaultdict(int)
            total = 0
            for ok, (a, b) in zip(bwd[i + 1], layers[i + 1]):
                if ok:
                    by_from[a.key] += 1
                    total += 1
            bwd[i] = [total - by_from[b.key] > 0 for (a, b) in layers[i]]
        supported = [
            [p for p, f, g in zip(layers[i], fwd[i], bwd[i]) if f and g] for i in range(k)
        ]
        return supported, [len(l) for l in layers]


def pivot_record(a: Definition, b: Definition) -> list:
    """Compact pivot: [dataset, from columns, to columns, multiplicity, match existence]."""
    return [a.node_id, list(a.columns), list(b.columns), pivot_multiplicity(a, b), pivot_match_existence(b)]
