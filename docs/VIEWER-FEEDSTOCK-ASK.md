# Ask: ifcfast as feedstock for a fast web/native 3D viewer

> From a viewer-integrator. I built a separate web BIM viewer (ThatOpen Fragments +
> three.js, plus an experiment toward a wgpu GPU-driven path) and kept hitting the
> client-side IFC parse/tessellate wall — the exact thing ifcfast removes server-side.
> **Verified against `main` @ `e2e09e7` / installed `ifcfast==0.4.18`** by reading
> `crates/core` and running it. Every gap below is confirmed in code (grep/read), not
> guessed. The repo is already pointed this way; this is a downstream consumer
> confirming what's between "fastest IFC data tool" and "fastest IFC *viewer* feedstock."

## Already in place (so the asks stay honest)

- One memchr STEP pass → `EntityTable`; extractors walk once. 200 MB cold < 5 s,
  ~20–27× ifcopenshell, hot parquet < 100 ms, < 1 GB RSS. The moat.
- glTF writer **already emits GUID + entity into per-node `extras`** (`gltf.rs:19,338`)
  and names materials by GUID — geometry is already pick-to-BIM joinable. 
- `bundle.rs` **already does instancing at the substrate level**: rep/instance split
  via `IfcRepresentationMap` dedup (5000-window facade → ~1 rep + 5000 instance rows),
  streams a 1 GB IFC holding ≤1024 meshes at once. Excellent.
- `ProductMesh` carries `guid/entity/ifc_id/source/segments` (per-operand provenance);
  `m.meshes()` + `m.point_cloud()` + units + the far-from-origin **f64 rebase** (kills
  f32 jitter on georeferenced models). Strong base.

## P0 — the two that gate "viewer-grade output"

1. **Actually cut openings.** Confirmed: `boolean.rs` deliberately surfaces *both*
   operands and does **no subtraction** ("No subtraction, no intersection"); there is no
   mesh-CSG path anywhere (`grep subtract|difference|mesh_csg` → none; `csg_primitive.rs`
   is leaf solids only). Right call for QTO provenance — but it means **every wall
   renders solid, no door/window holes**, which is the first thing a viewer user sees.
   Ask: an opt-in evaluated path (half-space + planar clip covers the bulk of openings;
   defer general CSG) selectable per output — operands for QTO, cut mesh for the viewer.

2. **Parallelize tessellation with `rayon`.** Confirmed **no `rayon`/`par_iter`** in
   `crates/core`. Per-product tessellation is embarrassingly parallel and dominates
   mesh-export time (parse is already fast). Cheap 4–16× on multicore; directly sets
   time-to-first-view when a viewer requests conversion.

## P1 — close the glTF-output gap for big models

The data model already has instancing + GUID; the **glTF writer doesn't use them yet**
(`grep gpu_instancing|EXT_|KHR_|quantiz|meshopt|draco gltf.rs` → none; it writes one
baked mesh+node per product). In impact order:

1. **`EXT_mesh_gpu_instancing`** in glTF, fed by the rep/instance split `bundle.rs`
   already computes. The hard part (dedup) is done; this is wiring it into the writer.
   10–50× fewer bytes + draw-call setup on repetitive models — biggest viewer win.
2. **`KHR_mesh_quantization`** (16-bit pos rel. local origin, octahedral normals) —
   2–4× smaller; composes with the f64 rebase you already do.
3. **`meshopt` + zstd** on geometry buffers — fast *decode* client-side; pairs with the
   parquet/zstd story already in place.

## P1 — distribution: a one-call viewer export

It's already a PyO3/maturin/abi3 wheel (`pip install ifcfast`, verified) — perfect for
the Python-dominated BIM world, and `ifcfast-mesh`/`ifcfast-bundle` bins exist. The
viewer unlock is surfacing them through Python with viewer defaults:
**`m.to_gltf(path, *, cut_openings=True, instancing=True)`** (or `ifcfast gltf`), so a
backend does `pip install ifcfast` → convert → serve, viewer-optimal out of the box.

## P2 — coverage / proof

- pset variants beyond `IfcPropertySingleValue` (Enumerated/List/Bounded/Complex) —
  even read-only widens the viewer's inspector.
- NURBS / advanced BREP — low priority; fine behind an OCCT fallback.
- **Geometry benchmark + bigger fixtures** (there's a parse bench, no geometry one; tiny
  fixture). "200 MB → glTF: time, bytes, instance-ratio, % openings cut" makes "we ship
  fast" quotable and regression-tested. (The 1 GB Sannergata file referenced in
  `bundle.rs` would be the ideal headline benchmark.)
- **A short glTF/substrate output contract doc** (extensions used, GUID-in-extras
  convention, coordinate/origin/units). Data-layer schemas are beautifully documented;
  the geometry output isn't yet — that's what a third-party viewer targets.

## Suggested sequencing (impact-first)

`cut openings (opt-in)` → `rayon tessellation` →
`EXT_mesh_gpu_instancing in glTF (reuse bundle dedup)` → `quantization + meshopt` →
`m.to_gltf() viewer defaults` → `geometry bench + output-contract doc`.

(1)–(3) are the gap between fastest IFC *data* tool and fastest IFC *viewer* feedstock.
Happy to split into individual issues, or be the first consumer of the glTF contract
from the viewer side.

---
*Checked against `main` @ `e2e09e7`, `ifcfast==0.4.18`. If any item has landed on an
unpushed branch, ignore that line.*
