# Session: ifcfast end-to-end test arc — v3 baseline → v0.1.0 standalone

Five-day audit + feedback cycle covering `ifc-workbench` `fastparse-v3-native-rust-tier1` → `fastparse-v4-fragments-emitter` → the standalone `EdvardGK/ifcfast` v0.1.0. All testing done from edkjo (Windows 11, NVMe, rustc 1.95.0 / MSVC, CPython 3.12.10).

## Scope tested

| dimension | what was exercised |
|---|---|
| File set | 5 production IFCs, 1.6 MB → 824 MB |
| Authoring tools | Tekla, Archicad, Revit IFC2X3, Revit IFC4, MagiCAD/BSProLib |
| Schemas | IFC2X3 + IFC4 |
| Total products audited | 234,144 |
| Field-level comparisons vs `ifcopenshell` | ~2.2 M (psets + qto + materials + classifications + tier-1 fields) |
| Layers | tier-1 indexer + 4 native extractors + drift analyser + mesh emitter (OBJ/GLB/CSV) |

## Issues filed + outcomes

| repo / issue | finding | resolution |
|---|---|---|
| ifc-workbench #1 | Two `cargo build` warnings | Fixed in `f09a908` — silent build |
| ifc-workbench #2 | Big-file throughput baseline + scope note ("tier-1 only, no quantities") | Closed informational; followups merged in `f09a908` (parallel rel cols, marshal_ms, bench bin) |
| ifc-workbench #5 | Re-bench after lexer `\X\HH` / `\S\C` fixes | Confirmed +2 % regression band on 824 MB file; **Norwegian-char decoding 100 % parity vs ifcopenshell across 143,704 names** |
| ifc-workbench #8 | Three correctness gaps from a full parity audit: (1) `predefined_type` reads wrong IFC2X3 slot for 4 entity types, (2) `contained_in` filter is storey-only by design (documented), (3) `aggregates` off-by-1 — `IfcSite → IfcProject` always dropped | All three landed in `8782584` + `001e7a4`. IFC2X3 entity suppression list grew to 5 entries (`IfcReinforcingBar` / `IfcStair` / `IfcRamp` / `IfcDistributionPort` / `IfcBuildingElementProxy`) |
| ifc-workbench #9 | v4 audit: `IfcBoolean` encoded as `'T'`/`'F'` and classification NULL as `''` | Fixed in `2179f8c` + `0c4d8aa` (the `IfcLogical "Unknown"` → `"UNKNOWN"` one-char fix) |
| ifcfast #1 | Standalone first-test report: build clean, 100 % parity reproduced, three minor papercuts (field-naming `IFCHeader.originating_system` vs `Model.authoring_app`, NaN-vs-None DataFrame UX, CLI unicode glyph) | All three fixed in `7e4ea9b` — verified `hdr.authoring_app` alias works, README has Missing-values section, CLI is pure ASCII |

## Final correctness state

100 % parity vs `ifcopenshell` on the audit set across:

- `entity`, `name`, `predefined_type`, `object_type`, `tag` — per product
- storey / site / building (count + GUID + name + elevation)
- `aggregates` graph (after the project/space resolver landed)
- `contained_in` graph against the storey-relating filter
- psets values, quantities values, material name sets, classification ref sets

`contained_in` intentionally drops non-storey-relating containment (`IfcSpace`-relating walls, `IfcBuilding`-relating grids) — documented in `SPEC.md` and the standalone README. Acknowledged design decision, not a bug.

## Performance snapshot

Numbers below are warm-cache, after the parquet cache had built up during the test session.

| file | size | `ifcfast` warm | `ifcopenshell.open()` cold | speedup |
|---|---:|---:|---:|---:|
| SM_RIBprefab.ifc | 1.6 MB | 559 ms | 654 ms | 1.2× |
| OBF_400520_05_6_ARK.ifc | 6.1 MB | 41 ms | 2,408 ms | 59× |
| SM_RIVr.ifc (IFC4 MEP) | 348 MB | 177 ms | 119,800 ms | **678×** |
| Sannergata_bygg_ARK_I.ifc | 362 MB | 204 ms | 68,024 ms | 333× |

Pure-Rust `ifcfast-bench` on the 824 MB MagiCAD file: ~1,540 ms median across 6 consecutive passes (~572 MB/s sustained).

## Decisions worth remembering

- **Default scope when "test ifcfast" is requested is the Rust parser**, not the Python pipelines on top (validate_against_ito.py etc.). Saved memory note for future sessions.
- **Pandas `StringDtype(na_value=nan)`** is the dtype on every string column; cells corresponding to STEP `$` hold `float('nan')`, not `None`. Tripped me into a false 11 % parity score on classifications before the test code normalised NaN → None. README footnote now warns.
- **Two distinct authoring-app strings exist per file**: `FILE_NAME[6]` (exporter — header tier) vs `IfcApplication.ApplicationFullName` (authoring tool — entity tier). Both legitimate, can disagree. `IFCHeader.authoring_app` is an alias of `originating_system` (header tier); `Model.authoring_app` reads the entity tier.

## Out of scope (acknowledged gaps)

- `IfcBooleanClippingResult` tessellation (wall-with-opening) — Phase 2 of the mesh plan, not implemented. Visible failure mode on Archicad files: 372 / 11,171 OBF products meshed.
- NURBS / advanced BREP geometry.
- Pset extractor only handles `IfcPropertySingleValue` — skips Enumerated / List / Bounded / Complex variants. README claims ~90 % coverage on the four authoring tools tested; this claim was not independently verified.
- Memory peak claim ("under 1 GB resident") not measured.
- Linux / Mac wheel builds untested.
- Repo's own `pytest tests/` suite not run from my side (smoke fixtures added in `de74bbc` after the audit).

## Pointers

- Repo: [`EdvardGK/ifcfast`](https://github.com/EdvardGK/ifcfast) (v0.1.0 standalone)
- Origin doc: [`docs/history/origin.md`](../history/origin.md)
- Source repo: [`EdvardGK/ifc-workbench`](https://github.com/EdvardGK/ifc-workbench) (`fastparse-v4-fragments-emitter` branch)
- Local clones:
  - `c:\workspace\toolkit\ifcfast\` (standalone v0.1.0)
  - `c:\workspace\toolkit\ifc-workbench\` (source repo, v3 and v4 branches)
- Test scripts (standalone):
  - `smoke_test.py` — top-level API smoke
  - `parity_test.py` — 4-file parity vs ifcopenshell with NaN→None normalisation
  - `verify_fixes.py` — papercut-fix verification
- Test scripts (ifc-workbench):
  - `scripts/full_parity_check.py` — comprehensive field + rel diff
  - `scripts/test_v4_extractors.py` — extractor parity
  - `scripts/test_cache_layer.py` — cache cold/warm smoke
  - `scripts/check_nordic_decoding.py` — `\X\HH` decoder vs ifcopenshell
