"""Verify the three first-test papercut fixes from issue #1."""
import subprocess
import sys
from pathlib import Path

import ifcfast

PATH = r"c:\workspace\skiplum\client-projects\10001-sophies-minde\underprosjekter\SM_Sammenstilt_FDV\01_inn\20260430_SM_MMI500_Export Sophies Minde 30. apr. 2026, 1507\OBF_400520_05_6_ARK.ifc"

print(f"ifcfast {ifcfast.__version__}\n")

# --- Fix 1: IFCHeader.authoring_app alias ---
print("=== Fix 1: IFCHeader.authoring_app alias ===")
hdr = ifcfast.header(PATH)
m = ifcfast.open(PATH)
try:
    h_aa = hdr.authoring_app
    print(f"  hdr.authoring_app           = {h_aa!r}")
    print(f"  hdr.originating_system      = {hdr.originating_system!r}  (still works)")
    print(f"  hdr.authoring_app is hdr.originating_system: {h_aa == hdr.originating_system}")
    print(f"  m.authoring_app             = {m.authoring_app!r}")
    print(f"  PASS — both return types expose .authoring_app")
except AttributeError as e:
    print(f"  FAIL: {e}")

# --- Fix 2: README "Missing values" doc ---
print("\n=== Fix 2: README missing-values doc ===")
readme = Path(r"c:\workspace\toolkit\ifcfast\README.md").read_text(encoding="utf-8")
import re
mv_section = re.search(r"(?i)(missing\s*values|nan|na_value)", readme)
if mv_section and ("nan" in readme.lower() or "missing" in readme.lower()):
    # Find and print the relevant paragraph
    for line in readme.split("\n"):
        if "nan" in line.lower() or "missing" in line.lower() or ".isna(" in line:
            print(f"  README hit: {line.strip()[:120]}")
    print("  PASS — README discusses NaN/missing values")
else:
    print("  FAIL — no NaN/missing discussion found")

# --- Fix 3: CLI ASCII output (no replacement char) ---
print("\n=== Fix 3: CLI ASCII output ===")
ifcfast_cli = r"c:\workspace\toolkit\ifcfast\.venv\Scripts\ifcfast.exe"
for sub in ("extract", "drift"):
    result = subprocess.run([ifcfast_cli, sub, PATH], capture_output=True, text=False)
    out = result.stdout
    # decode as cp1252 to mimic Windows console; check for replacement chars
    try:
        decoded = out.decode("cp1252")
    except UnicodeDecodeError:
        decoded = out.decode("utf-8", errors="replace")
    has_repl = "�" in decoded or b"\x3f" * 3 in out  # not a great heuristic
    # better: check that every byte is printable ASCII or whitespace
    non_ascii = [b for b in out if b > 127]
    print(f"  ifcfast {sub}: {len(out)} bytes, {len(non_ascii)} non-ASCII bytes")
    # show first 200 chars of output
    sample = out.decode("utf-8", errors="replace")[:300]
    for line in sample.split("\n")[:5]:
        print(f"    | {line}")
    if not non_ascii:
        print(f"  PASS — pure ASCII")
    else:
        print(f"  FAIL — {len(non_ascii)} non-ASCII bytes (first: {non_ascii[:5]})")
