"""Smoke test the standalone ifcfast top-level API."""
from __future__ import annotations
import time
import sys

import ifcfast

print(f"ifcfast {ifcfast.__version__}  python {sys.version.split()[0]}")
print()

PATH = r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\20260430_SM_MMI500_Export Sophies Minde 30. apr. 2026, 1507\OBF_400520_05_6_ARK.ifc"

# --- Tier-0 header ---
print("=== ifcfast.header(path) ===")
hdr = ifcfast.header(PATH)
print(f"  schema={hdr.schema}  originating_system={hdr.originating_system!r}")
print(f"  cache_key={hdr.cache_key}  size_mb={hdr.size_bytes/1_048_576:.1f}")

# --- Tier-1 open + lazy data layers ---
print("\n=== ifcfast.open(path) ===")
t0 = time.perf_counter()
m = ifcfast.open(PATH)
t_open = time.perf_counter() - t0
print(f"  open took {t_open*1000:.0f} ms")
print(f"  len(m)={len(m)} products  storeys={len(m.storeys)}")
print(f"  authoring_app={m.authoring_app!r}  schema={m.schema}")
print(f"  type_counts head: {dict(list(m.type_counts.items())[:5])}")

# --- filter ---
print("\n=== filter(entity='IfcWall') ===")
walls = list(m.filter(entity="IfcWall"))
print(f"  {len(walls)} walls")
if walls:
    w = walls[0]
    print(f"  first wall: guid={w.guid[:10]}..., name={w.name!r}, storey={w.storey_name!r}")

# --- lazy data layers ---
print("\n=== m.psets / .quantities / .materials / .classifications ===")
t0 = time.perf_counter()
psets = m.psets
print(f"  m.psets:           {len(psets):,} rows  ({(time.perf_counter()-t0)*1000:.0f} ms first access)")
print(f"    columns: {list(psets.columns)}")

t0 = time.perf_counter()
psets2 = m.psets
print(f"  m.psets (cached):  {len(psets2):,} rows  ({(time.perf_counter()-t0)*1000:.1f} ms second access)")

print(f"  m.quantities:      {len(m.quantities):,} rows")
print(f"  m.materials:       {len(m.materials):,} rows")
print(f"  m.classifications: {len(m.classifications):,} rows")

# --- drift report ---
print("\n=== m.drift (placement-vs-mesh) ===")
try:
    drift = m.drift
    print(f"  {len(drift):,} rows  columns: {list(drift.columns)[:6]}...")
    sev_counts = drift.drift_severity.value_counts().to_dict()
    print(f"  severity: {sev_counts}")
except Exception as e:
    print(f"  drift unavailable: {e}")

# --- README example: external walls ---
print("\n=== example query: external walls ===")
ext = psets[(psets.pset_name == "Pset_WallCommon")
            & (psets.prop_name == "IsExternal")
            & (psets.value == "True")].guid.unique()
print(f"  {len(ext)} external walls (Pset_WallCommon/IsExternal=True)")

# --- second open should hit cache ---
print("\n=== second open() — should hit cache ===")
t0 = time.perf_counter()
m2 = ifcfast.open(PATH)
t_warm = time.perf_counter() - t0
print(f"  warm open: {t_warm*1000:.0f} ms (vs cold {t_open*1000:.0f} ms — {t_open/max(t_warm,0.0001):.1f}x)")
print(f"  len(m2)={len(m2)} (sanity)")
