"""Parity test for the standalone ifcfast against ifcopenshell.

Uses the high-level ifcfast.open(...) API instead of the raw _core
functions. Verifies the Python wrapper roundtrips correctly.
"""
from __future__ import annotations
import sys
import time
from collections import defaultdict
from pathlib import Path

import ifcfast
import ifcopenshell

FILES = [
    r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\20260430_SM_MMI500_Export Sophies Minde 30. apr. 2026, 1507\SM_RIBprefab.ifc",
    r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\20260430_SM_MMI500_Export Sophies Minde 30. apr. 2026, 1507\OBF_400520_05_6_ARK.ifc",
    r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\Export Sophies Minde 8. mai 2026, 1457\SM_RIVr.ifc",
    r"c:\workspace\skiplum\client-projects\10008-sannergata-2\underprosjekter\S2_B2S_simplify-geometry\01_inn\20260424_remove-furniture_ARK-I\Sannergata_bygg_ARK_I.ifc",
]


def _norm(v):
    """Treat NaN as None (pandas StringDtype uses NaN sentinel)."""
    if v is None: return None
    try:
        import math
        if isinstance(v, float) and math.isnan(v): return None
    except (TypeError, ValueError): pass
    return v


def num_eq(a, b):
    a, b = _norm(a), _norm(b)
    if a == b: return True
    if a is None or b is None: return False
    try:
        return abs(float(a)-float(b))/max(abs(float(a)),abs(float(b)),1e-12) < 1e-6
    except (ValueError, TypeError):
        return False


def iops_psets(f):
    out = {}
    for rel in f.by_type("IfcRelDefinesByProperties"):
        defn = rel.RelatingPropertyDefinition
        if not defn.is_a("IfcPropertySet"): continue
        for prop in defn.HasProperties or ():
            if not prop.is_a("IfcPropertySingleValue") or prop.NominalValue is None: continue
            v = prop.NominalValue.wrappedValue
            sval = None if v is None else str(v)
            for obj in rel.RelatedObjects or ():
                out[(obj.GlobalId, defn.Name, prop.Name)] = sval
    return out


def iops_quantities(f):
    out = {}
    for rel in f.by_type("IfcRelDefinesByProperties"):
        defn = rel.RelatingPropertyDefinition
        if not defn.is_a("IfcElementQuantity"): continue
        for q in defn.Quantities or ():
            v = None
            for attr in ("AreaValue","LengthValue","VolumeValue","CountValue","WeightValue","TimeValue"):
                if hasattr(q, attr): v = getattr(q, attr); break
            sval = None if v is None else str(v)
            for obj in rel.RelatedObjects or ():
                out[(obj.GlobalId, defn.Name, q.Name)] = sval
    return out


def iops_materials(f):
    out = defaultdict(set)
    for rel in f.by_type("IfcRelAssociatesMaterial"):
        mat = rel.RelatingMaterial
        names = set()
        if mat.is_a("IfcMaterial"): names.add(mat.Name)
        elif mat.is_a("IfcMaterialList"):
            for m in mat.Materials or (): names.add(m.Name)
        elif mat.is_a("IfcMaterialLayerSetUsage"):
            for l in mat.ForLayerSet.MaterialLayers or ():
                if l.Material: names.add(l.Material.Name)
        elif mat.is_a("IfcMaterialLayerSet"):
            for l in mat.MaterialLayers or ():
                if l.Material: names.add(l.Material.Name)
        elif mat.is_a("IfcMaterialConstituentSet"):
            for c in mat.MaterialConstituents or ():
                if c.Material: names.add(c.Material.Name)
        for obj in rel.RelatedObjects or (): out[obj.GlobalId] |= names
    return dict(out)


def iops_classifications(f):
    out = defaultdict(set)
    for rel in f.by_type("IfcRelAssociatesClassification"):
        ref = rel.RelatingClassification
        sysn = ident = None
        if ref.is_a("IfcClassificationReference"):
            ident = getattr(ref, "Identification", None) or getattr(ref, "ItemReference", None)
            src = getattr(ref, "ReferencedSource", None)
            if src and src.is_a("IfcClassification"): sysn = src.Name
        for obj in rel.RelatedObjects or (): out[obj.GlobalId].add((sysn, ident))
    return dict(out)


print(f"ifcfast {ifcfast.__version__} | ifcopenshell {ifcopenshell.version}")

for path in FILES:
    p = Path(path)
    if not p.exists(): continue
    print(f"\n=== {p.name}  ({p.stat().st_size/1_048_576:.1f} MB) ===")

    # ifcfast via top-level API
    t0 = time.perf_counter()
    m = ifcfast.open(str(p))
    t_open = time.perf_counter() - t0
    psets_rust = m.psets
    qto_rust = m.quantities
    mat_rust = m.materials
    cls_rust = m.classifications
    t_total = time.perf_counter() - t0
    print(f"  ifcfast.open(): {t_open*1000:.0f} ms  (load all layers: {t_total*1000:.0f} ms)")

    # ifcopenshell
    t0 = time.perf_counter()
    f = ifcopenshell.open(str(p))
    iops_p = iops_psets(f)
    iops_q = iops_quantities(f)
    iops_m = iops_materials(f)
    iops_c = iops_classifications(f)
    t_iops = time.perf_counter() - t0
    print(f"  ifcopenshell full: {t_iops*1000:.0f} ms  ({t_iops/t_total:.1f}x slower)")

    # Build rust-side dicts from DataFrames
    rust_p = {(r.guid, _norm(r.pset_name), _norm(r.prop_name)): _norm(r.value) for r in psets_rust.itertuples()}
    rust_q = {(r.guid, _norm(r.qto_name), _norm(r.quantity_name)): _norm(r.value) for r in qto_rust.itertuples()}
    rust_m = defaultdict(set)
    for r in mat_rust.itertuples():
        name = _norm(r.material_name)
        if name: rust_m[r.guid].add(name)
    rust_m = dict(rust_m)
    rust_c = defaultdict(set)
    for r in cls_rust.itertuples():
        rust_c[r.guid].add((_norm(r.system_name), _norm(r.identification)))
    rust_c = dict(rust_c)

    common_p = set(rust_p) & set(iops_p)
    agree_p = sum(1 for k in common_p if num_eq(rust_p[k], iops_p[k]))
    common_q = set(rust_q) & set(iops_q)
    agree_q = sum(1 for k in common_q if num_eq(rust_q[k], iops_q[k]))
    common_m = set(rust_m) & set(iops_m)
    agree_m = sum(1 for g in common_m if rust_m[g] == iops_m[g])
    common_c = set(rust_c) & set(iops_c)
    agree_c = sum(1 for g in common_c if rust_c[g] == iops_c[g])

    def fmt(name, agree, total):
        pct = (agree / total * 100) if total else 100.0
        flag = "OK " if agree == total else "!! "
        return f"  {flag}{name:<14} {agree:>7,}/{total:>7,}  ({pct:.2f}%)"

    print(fmt("psets", agree_p, len(common_p)))
    print(fmt("quantities", agree_q, len(common_q)))
    print(fmt("materials", agree_m, len(common_m)))
    print(fmt("classifications", agree_c, len(common_c)))
