"""Test the decomposition/containment graph in ifcfast 0.1.0 (PyPI install).

The graph is exposed via three guid fields:

  ProductRow.parent_guid  - IfcRelAggregates edge (assembly/space/storey/...)
  ProductRow.storey_guid  - IfcRelContainedInSpatialStructure (storey only)
  StoreyRow.building_guid - storey -> building aggregation

Together they form a DAG rooted at the project. This script verifies the
graph is well-formed and cross-checks every IfcRelAggregates edge against
ifcopenshell.
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict
from pathlib import Path

import ifcfast
import ifcopenshell

FILES = [
    r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\20260430_SM_MMI500_Export Sophies Minde 30. apr. 2026, 1507\SM_RIBprefab.ifc",
    r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\20260430_SM_MMI500_Export Sophies Minde 30. apr. 2026, 1507\OBF_400520_05_6_ARK.ifc",
    r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\Export Sophies Minde 8. mai 2026, 1457\SM_RIVr.ifc",
    r"c:\workspace\skiplum\client-projects\10008-sannergata-2\underprosjekter\S2_B2S_simplify-geometry\01_inn\20260424_remove-furniture_ARK-I\Sannergata_bygg_ARK_I.ifc",
]


def build_parent_index(m, include_containment=True):
    parent_of = {}
    for prod in m.filter():
        if prod.parent_guid:
            parent_of[prod.guid] = prod.parent_guid
        elif include_containment and prod.storey_guid:
            parent_of[prod.guid] = prod.storey_guid
    for s in m.storeys:
        if s.building_guid:
            parent_of[s.guid] = s.building_guid
    return parent_of


def depth(parent_of, guid, cache):
    if guid in cache:
        return cache[guid]
    d, cur, seen = 0, guid, {guid}
    while True:
        nxt = parent_of.get(cur)
        if nxt is None or nxt in seen:
            break
        seen.add(nxt)
        cur = nxt
        d += 1
    cache[guid] = d
    return d


def cross_check_aggregates(path, m):
    f = ifcopenshell.open(path)
    iops_parent = {}
    for rel in f.by_type("IfcRelAggregates"):
        pg = rel.RelatingObject.GlobalId
        for child in rel.RelatedObjects or ():
            iops_parent[child.GlobalId] = pg
    rust_parent = {}
    for prod in m.filter():
        if prod.parent_guid:
            rust_parent[prod.guid] = prod.parent_guid
    for s in m.storeys:
        if s.building_guid:
            rust_parent[s.guid] = s.building_guid
    common = set(rust_parent) & set(iops_parent)
    agree = sum(1 for k in common if rust_parent[k] == iops_parent[k])
    only_rust = set(rust_parent) - set(iops_parent)
    only_iops = set(iops_parent) - set(rust_parent)
    return agree, len(common), only_rust, only_iops


def main():
    print(f"ifcfast {ifcfast.__version__} | ifcopenshell {ifcopenshell.version}")
    print(f"installed from: {Path(ifcfast.__file__).parent}\n")

    for path in FILES:
        fp = Path(path)
        if not fp.exists():
            print(f"[skip] {fp.name}")
            continue
        print(f"=== {fp.name}  ({fp.stat().st_size/1_048_576:.1f} MB) ===")

        t0 = time.perf_counter()
        m = ifcfast.open(str(fp))
        t_open = (time.perf_counter() - t0) * 1000
        print(f"  open: {t_open:.0f} ms  ({len(m):,} products, {len(m.storeys)} storeys)")

        parent_of = build_parent_index(m, include_containment=True)
        agg_only = build_parent_index(m, include_containment=False)

        children_of = defaultdict(list)
        for child, parent in parent_of.items():
            children_of[parent].append(child)
        roots = set(children_of) - set(parent_of)

        print(f"  unified graph: {len(parent_of):,} edges, {len(roots)} root(s)")
        print(f"  agg-only graph: {len(agg_only):,} edges")

        cache = {}
        depths = [depth(parent_of, g, cache) for g in parent_of]
        print(f"  depth histogram: {sorted(Counter(depths).items())}")

        in_storey = sum(1 for p in m.filter() if p.storey_guid)
        has_parent = sum(1 for p in m.filter() if p.parent_guid)
        print(f"  contained_in storey: {in_storey:,} / {len(m):,}")
        print(f"  has aggregate parent: {has_parent:,} / {len(m):,}")

        t0 = time.perf_counter()
        agree, total, only_rust, only_iops = cross_check_aggregates(str(fp), m)
        pct = agree / total * 100 if total else 100.0
        flag = "OK" if agree == total else "!!"
        print(f"  {flag} aggregates vs ifcopenshell: {agree:,}/{total:,} ({pct:.2f}%)  "
              f"[only_rust={len(only_rust)} only_iops={len(only_iops)}, "
              f"{(time.perf_counter()-t0)*1000:.0f} ms]\n")


if __name__ == "__main__":
    main()
