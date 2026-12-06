# MEP routing architecture (GH #63, #115) — the best-way design

Status: proposal, not started. Supersedes the implementation direction of
`feat/reroute-primitives` (June 2026); harvests parts of it (see §8).

## 1. Goal and the bar

Route ducts, pipes and cable trays through a real IFC model so that the
output is something a coordinator would accept:

- **Clash-free** against everything, verified by `ifcfast.clash()` on the
  written file, not by the router's own belief.
- **Buildable**: real fitting angles and fitting lengths, minimum straight
  runs, real fall for gravity drainage, building-aligned (not world-axis
  aligned) geometry.
- **Connected**: the rerouted run still meets the same ports it met
  before; the system graph is intact.
- **Parametric IFC out**: segments and fittings as proper entities with
  ports and system assignment, not a triangle soup.
- **Many systems at once**: rerouting one pipe must not create a clash
  with the next one.
- **Measured against human design** on real models (§7). "The demo looks
  nice" is not the bar.

## 2. What the June prototype got right and wrong

Right, and kept:

- Engine-not-policy split, like `clash()`: Rust engine takes geometry +
  requests; rule profiles live above it.
- Per-system constraint profiles (`SystemKind` → Z discipline, turn cost).
- Clearance as a *threshold on a distance field*, build-once /
  route-many-diameters (exact EDT).
- Caller-bounded obstacle extraction (no whole-model eager meshing).

Wrong for the final product:

- **Unit-step 26-connected voxel A\* as the router.** Paths are voxel
  staircases; the "diagonal" moves give 45° only in-plane, and 54.7° /
  60° bends for body and mixed diagonals: angles no fitting catalogue
  has. A bend occupies no space. Clearance is quantized to the cell.
- **World-axis grid.** Most buildings are not aligned to world X/Y;
  every route in a rotated wing becomes a staircase.
- **Dense grid + `HashMap` A\*.** Fine for one storey, not for a building.
- **Single net, no system graph.** Endpoints are points, not ports;
  nothing guarantees the rerouted run reconnects to its neighbours.
- **Write-back via `hotswap()`** would turn a pipe into an
  `IfcTriangulatedFaceSet`: geometry right, semantics lost.

The voxel field is the right tool for *where is there room* (global
routing, plenum detection, #115). It is the wrong tool for *the exact
centreline*. That split is the core of this design.

## 3. Architecture: the chip-routing split, adapted

VLSI routing solved multi-net routing at scale with a two-level
architecture; MEP has the same structure (many nets, shared space,
priorities) plus 3D and fittings.

```
 L0 inputs     obstacles (streamed meshes)  system graph (ports)  rule profiles
                     │                            │                    │
 L1 free space  sparse voxel + EDT, building-axis aligned  (#115)
                     │
 L2 global      coarse tiles w/ capacity → negotiated congestion → corridor per net
                     │
 L3 detailed    exact orthogonal graph inside corridor, fitting-aware A*,
                exact clash checks, rip-up & reroute
                     │
 L4 realize     parametric IFC: segments, fittings, ports, connections, systems
                     │
 L5 verify      clash() on output, connectivity check, ifcopenshell open, metrics
```

### L0 — Inputs

- **Obstacles**: per storey (± one storey for risers/slabs) via
  `iter_meshes`, world metres, tagged with class + discipline. Clash
  already has the BVH/narrow-phase; reuse it, do not duplicate.
- **System graph** (new extractor, §6.1): ports (`m.nests`),
  port-to-port connections (`IfcRelConnectsPorts`, **not extracted
  today**), flow direction, system membership (`m.groups`,
  `IfcDistributionSystem.PredefinedType`), nominal size from psets /
  profile. Output: a graph of elements with typed ports.
- **Routing unit = a run**: the maximal chain of segments + fittings
  between two *anchors* (equipment, terminals, risers, branch tees,
  anything the user pins). A run is what gets ripped up and rerouted;
  anchors and their port positions/directions are fixed.
- **Rule profiles** (policy layer, YAML/Python): per discipline/system:
  allowed elevations / service zones, clearance (radius + insulation +
  tolerance), bend catalogue (angles, centreline radius, fitting length),
  min straight length, fall grade, cost weights, priority.

### L1 — Free-space model (#115)

- Sparse grid (hashed bricks / VDB-style), **aligned to the building's
  dominant axes** (detected from `IfcGrid` if present, else wall
  orientation histogram); multiple frames per model if wings differ.
- Exact EDT on free space → clearance field. Plenum = free space between
  ceiling top and slab underside, derived, not assumed.
- Used by L2 for capacity, by L3 as a fast conservative pre-check before
  the exact clash test. Also delivers #115's rooms/portals.

### L2 — Global routing (all nets together)

- Coarse tiles (~0.5–1 m) per elevation band. Tile edge *capacity* =
  free cross-sectional area through that boundary (from L1).
- Each net's demand = its cross-section incl. clearance.
- **Negotiated congestion** (PathFinder): route every net greedily, raise
  cost on over-used edges (present + history cost), rip up and reroute
  until no edge is over capacity or iteration budget ends. Priorities
  (gravity drain > large duct > sprinkler > pressure pipe > tray) enter
  as cost scaling, not hard ordering, so the negotiation can still trade.
- Multi-terminal runs (branching) → rectilinear Steiner tree on the tile
  graph.
- Output: a corridor (set of tiles + elevation band) per net, and an
  honest "infeasible: needs N m² more at tile X" when capacity is short,
  which is itself a coordination finding.

### L3 — Detailed routing (exact geometry)

- **Search graph**: Hanan-style orthogonal lines in the building frame,
  generated *inside the corridor* from obstacle faces offset by this
  net's clearance, plus the anchor port axes. Sparse, exact, no
  quantization.
- **Moves are segments, not steps**: straight runs of any length to the
  next graph line; direction changes only via catalogue fittings
  (90°, 45°, maybe 30°/60° per profile). A fitting has a real footprint
  (centreline radius), so a bend needs room and adjacent bends need the
  min straight between them.
- **State**: (node, direction, [elevation for drains]). Gravity drains
  route with elevation as a function of length at the profile's grade;
  the search rejects any state below the allowed zone.
- **Collision**: candidate segment → swept cylinder/box → L1 EDT
  pre-check → exact narrow-phase against the clash BVH. Exact means the
  write-out cannot disagree with the router.
- **Cost** = Σ length × unit cost + Σ fitting cost + elevation changes +
  congestion cost from L2/L3 negotiation. Units in metres-equivalent,
  weights in the profile.
- **Rip-up & reroute** at detailed level for the residual conflicts L2
  could not see (L2 is coarse).

### L4 — Realization (new write axis)

- Emit `IfcPipeSegment` / `IfcDuctSegment` / `IfcCableCarrierSegment`
  as `IfcExtrudedAreaSolid` along the segment axis (circle / rectangle
  profile from the original), fittings as `IfcPipeFitting` /
  `IfcDuctFitting` (`IfcRevolvedAreaSolid` for bends), each with
  `IfcDistributionPort`s and `IfcRelConnectsPorts`, assigned to the same
  system, contained in the same storey, type objects reused.
- Keep GUIDs of elements that survive; delete the replaced ones with
  orphan GC; copy psets from the original run's elements.
- Requires an **insert/delete** op on the `doc` layer. `mutate` and
  `hotswap` today edit existing records only. Same guarantees as the
  existing write axis: byte-identical elsewhere, orphan GC, roundtrip
  tests, ifcopenshell oracle.

### L5 — Verification (every run)

- `clash()` on the written file, filtered to touched elements.
- Connectivity: every port of every touched element connected, flow
  direction consistent.
- Rule compliance report: bends, min straights, fall, zones.
- Opens in ifcopenshell; geometry parity against our own mesher.

## 4. Two use cases, one engine

- **Reroute on clash** (lead use case): inputs already exist in the
  model; the anchors are the run's end ports; the corridor search is
  local. This is what coordinators do daily, and it is testable today.
- **Greenfield routing** (later): anchors are terminals + equipment with
  no runs between them; same L2/L3, plus sizing (flow → diameter) as an
  outer loop, which this design leaves as a hook.

## 5. Where it lives

- Rust (`crates/core`): `freespace/` (L1), `routing/global.rs` (L2),
  `routing/detailed.rs` (L3), `doc/insert.rs` (L4), `systems/`
  extractor. Feature-gated like `mesh`/`csg`.
- Python: `ifcfast.route(model, runs=…, profiles=…)` and
  `ifcfast.reroute_clashes(model, clash_report, …)` as policy + glue;
  profiles as data. MCP tool once the Python surface is stable.
- AGENTS.md updated with each agent-visible primitive (per CLAUDE.md).

## 6. Phases (ordered by dependency, not by demo value)

1. **Foundations**
   1. Port-connectivity extractor (`IfcRelConnectsPorts`, flow direction,
      nominal size) → `m.ports`, `m.port_connections`, `m.runs()`.
   2. Building-frame detection.
   3. `doc` insert/delete write op + roundtrip/oracle tests.
   4. Benchmark harness + metrics (§7). Defines "better" before any
      router exists.
2. **Single-run detailed router (L3) + realization (L4) + verify (L5)**
   on exact geometry, no voxels. First end-to-end: clash → rip up run →
   reroute → parametric IFC → re-clash clean.
3. **Free space (L1, #115)**: sparse building-aligned grid + EDT; feeds
   L3 pre-checks and plenum detection; rooms/portals as a side product.
4. **Global router (L2) + multi-run negotiation**: corridors, capacity,
   PathFinder, priorities, Steiner for branches.
5. **Gravity grade, service zones, sizing hooks**, then greenfield.
6. Optional, research: learned net ordering / congestion prediction,
   only if the benchmark shows heuristics plateauing.

## 7. Benchmark: strip and re-route

The honest test, and the answer to "the demo didn't impress":

- Take real coordinated models (human-routed, clash-checked).
- For a chosen system, strip runs between anchors; route them back.
- Compare to the human design: clashes (must be 0), total length,
  fitting count, elevation changes, rule violations, runtime.
- Plus injected-clash cases: move a beam into an existing duct, measure
  the reroute against a coordinator's fix.
- Synthetic fixtures committed for CI; real models stay in local
  baselines (as with the G55 oracle sweeps).

## 8. What to do with `feat/reroute-primitives`

Do not port it as a unit. Harvest:

- `SystemKind` / `SystemConstraints` → seed of the rule profiles.
- Felzenszwalb–Huttenlocher EDT → L1 (made sparse).
- `rasterize_solid_3d` winding fill → L1 rasterizer.
- `axis.rs` extrusion centreline → L0 run extraction / L4 profile reuse.
- Tests (narrow-gap clearance, drain monotonicity) → L3 tests.

Retire: unit-step 26-connected A\*, dense `VoxelGrid` as the routing
space, `ifcfast.reroute()` signature (replaced by run-based API).

## 9. Open questions

1. Lead use case: reroute-on-clash first (recommended) or greenfield?
2. First discipline for the benchmark: ventilation ducts (largest,
   hardest, most valuable in Norwegian ceiling voids), sprinkler, or
   drainage?
3. Which real coordinated models can serve as local benchmark baselines?
4. Output: parametric segments + fittings (recommended) acceptable as the
   only write mode, or also keep a mesh-only fast path?
