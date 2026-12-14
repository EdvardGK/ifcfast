"""Debug: why does parity test show 11.16% on SM_RIVr classifications?"""
import ifcfast
import ifcopenshell

PATH = r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\Export Sophies Minde 8. mai 2026, 1457\SM_RIVr.ifc"

m = ifcfast.open(PATH)
cls = m.classifications
print(f"DataFrame shape: {cls.shape}")
print(f"Columns: {list(cls.columns)}")
print(f"Dtypes: {dict(cls.dtypes)}")
print()
print("First 5 rows:")
print(cls.head())
print()
print("identification value samples (rows 1, 100, 1000):")
for i in (0, 100, 1000):
    if i < len(cls):
        r = cls.iloc[i]
        print(f"  row {i}: guid={r.guid[:8]}.. system={r.system_name!r} ident={r.identification!r}  type(ident)={type(r.identification).__name__}")
print()
# Are NaN appearing instead of None?
import pandas as pd
n_nan = cls.identification.isna().sum()
n_empty = (cls.identification == "").sum() if cls.identification.dtype == object else 0
print(f"identification: {n_nan} NaN/None, {n_empty} empty-string out of {len(cls)} rows")

# now ifcopenshell side
print("\n=== ifcopenshell sample for first guid ===")
f = ifcopenshell.open(PATH)
sample_guid = cls.iloc[0].guid
print(f"Sampling guid {sample_guid}")
for rel in f.by_type("IfcRelAssociatesClassification"):
    if any(o.GlobalId == sample_guid for o in rel.RelatedObjects or ()):
        ref = rel.RelatingClassification
        print(f"  IfcRelAssociatesClassification ref type: {ref.is_a()}")
        if ref.is_a("IfcClassificationReference"):
            print(f"    Identification={getattr(ref, 'Identification', None)!r}")
            print(f"    ItemReference={getattr(ref, 'ItemReference', None)!r}")
            src = getattr(ref, "ReferencedSource", None)
            if src and src.is_a("IfcClassification"):
                print(f"    ReferencedSource.Name={src.Name!r}")
        break
