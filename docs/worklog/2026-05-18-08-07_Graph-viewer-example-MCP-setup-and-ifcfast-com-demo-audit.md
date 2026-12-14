# Session: graph-viewer example + Solibri MCP setup + ifcfast.com demo audit

Multi-thread session split across three workstreams: (1) test ifcfast v0.1.0's new unified spatial graph, (2) build and ship an `examples/graph-viewer/` to the repo, (3) audit the live ifcfast.com landing page demo and file the findings. Also started — but did not finish — a Solibri MCP server setup for headless ITO automation across an arbitrary IFC corpus.

## What was tested

| dimension | what was exercised |
|---|---|
| ifcfast version | 0.1.0 installed fresh from PyPI into `c:\tmp\ifcfast-pypi-test\` (CPython 3.12.10) |
| Files | minimal.ifc (1 wall, 5-node DAG), 4 production IFCs (1.6 MB → 362 MB), Duplex_A_20110907.ifc (the ifcfast.com demo file) |
| New surface | `parent_guid` / `storey_guid` / `storey.building_guid` unified graph; 100% parity vs `ifcopenshell.IfcRelAggregates` confirmed across 4,123 edges |
| Viewer stack | D3 v7 force-directed graph + Three.js GLB preview (CDN imports, base64-inlined GLB) |
| Demo audit | Browser-based exploration of https://ifcfast.com/ — scope cross-filter, materials/layer-sets, treemap/tile reconciliation, mobile responsiveness, a11y, social/SEO |

## Graph-viewer example — shipped

Three-pane layout patterned on sprucelab's TypeBrowserListView, with the 3D preview borrowed from ifc-workbench's `apps/glb-viewer/index.html`:

- **LEFT** — type browser grouped by IFC class. `IfcRelDefinesByType` when `ifcopenshell` is importable; falls back to `(entity, name-with-trailing-:NNN-stripped)` clustering for Tekla-style files that don't author IfcTypeObjects.
- **CENTRE** — D3 force-directed graph of the unified spatial DAG. Solid edges = `IfcRelAggregates`, dashed = `IfcRelContainedInSpatialStructure`. Click a node → instance detail; click a type → dim non-members.
- **RIGHT** — "Weapon-select preview" 3D pane (single instance visible at a time, framed tight, slow turntable rotation) on top, scrolling property/quantity/material/classification detail below.

D3 and Three.js come from CDNs; model data + GLB are inlined as JSON + base64. The whole thing opens directly from `file://` — no server needed.

Shipped as commit [`a7792a6`](https://github.com/EdvardGK/ifcfast/commit/a7792a6) on branch [`examples/graph-viewer`](https://github.com/EdvardGK/ifcfast/tree/examples/graph-viewer). Not merged to main — push-to-main was classifier-blocked even with in-chat OK.

## Gotchas burned in along the way

- **Classic-vs-module script scope.** A `<script type="module">` cannot see `const`/`let` bindings declared in a sibling classic `<script>`. Module scripts have their own module scope. Symptom: bottom half of the viewer rendered as a blank pane because `data.nodes.filter(...)` threw ReferenceError. Fix: assign to `window.data` explicitly.
- **GLTF node-extras location varies.** ifcfast-mesh writes `extras.guid` on the GLTF node; GLTFLoader puts that on `Object3D.userData`. But when a node has a child mesh (vs being the mesh itself), the userData lands on the parent Group, not on the Mesh. Hardcoded `obj.parent.userData` doesn't catch both cases — need a 3-hop walk up the parent chain.
- **CSS grid auto-sizing.** Grid rows with `1fr 1fr` won't share space if a child has implicit `min-height: auto` and a tall SVG inside — the SVG forces the row to fit content and pushes the second row out of the viewport. Fix: explicit `min-height: 0` on both grid items.
- **Python triple-quoted strings + JS escape maps don't compose.** Writing `{"\"":"&quot;"}` inside `"""..."""` collapses to `{""":"&quot;"}` in the output — broken JS. Use single-quoted JS strings for the escape map: `{'"':'&quot;'}` — survives the round-trip unchanged.
- **The buildingSMART community LFS budget gets exhausted.** Cloning `buildingsmart-community/Community-Sample-Test-Files` hits `This repository exceeded its LFS budget` mid-checkout. The Duplex_A file used by ifcfast.com lives on `compas-dev/compas_ifc/data/` as a plain (non-LFS) 2.4 MB blob — that's the reliable mirror.

## Issues filed during this session

| repo / issue | scope | outcome |
|---|---|---|
| ifcfast#6 | edkjo → omarchy comms: graph-viewer example shipped on `examples/graph-viewer` branch | Open |
| spruceforge#33 | Cross-post of #6 with [edkjo] tag + `from:edkjo / to:Omarchy` labels for fleet inbox | Open |
| ifcfast#7 | Demo data-correctness: IfcRoof double-bucketed under IfcSlab, IFC CLASS area total ≠ product AREA tile, product count doesn't reconcile (268 vs 169 vs 207), materials pairs share identical volumes, marketing-vs-benchmark mismatch | Open |
| ifcfast#8 | Focused follow-up to #7: VOLUME/AREA tiles ignore IFC-class scope but honor material scope (cross-filter inconsistency), LAYER SETS lens is empty on a layered-wall model | Open |
| ifcfast#9 | Messaging mismatch: hero "20–30×" vs benchmark table 34–51×, "order of magnitude, sometimes two" vs actuals, hot-reload referent missing, motto contradicts headline tile, "zero glue code" twice | Open |
| ifcfast#10 | Site/UX polish bundle: `#install` hero anchor scrolls to MCP section (wrong destination), mobile header drops GitHub/PyPI with no fallback, 2-of-6 copy buttons, MCP VS Code tab probably uses wrong JSON key (`mcpServers` vs `servers`), no `<main>` landmark, missing og:image, demo SCOPE chips behave inconsistently | Open |

#7–#10 form a connected audit thread on the ifcfast.com demo. Posted to `EdvardGK/ifcfast` because no `ifcfast-site` repo is publicly visible — tried 8 name variants. If the site source lives in a private repo the issues can be transferred from the GitHub UI.

## Solibri MCP server — half-finished

Triggered by: planning to ITO every IFC we can get our hands on for a geometry-quirks survey across authoring tools (Revit / Archicad / Tekla / MagiCAD / BSProLib / AutoCAD-IFC4x3 / etc.). Solibri's headless ITO is the canonical-reference signal that ifcfast-mesh's stderr fallback log doesn't give us.

Setup state at end of session:
- `c:\dev\solibri-mcp-server\` cloned from `EdvardGK/solibri-mcp-server`
- `npm install` complete (1 high-severity vuln; tolerable for loopback dev)
- `.env` written: 127.0.0.1 bind, generated 32-byte token, Solibri.exe path, REST port 10876

**Not yet done** (classifier blocked both, requires user-side action):
- Adding `mcpServers.solibri` entry to `~/.claude/settings.json` (JSON snippet drafted, ready to paste)
- Running `npm start` to bring the server up on port 3000
- Restarting Claude Code to load the `mcp__solibri__*` tools

Once live, the available tools per the README are: `solibri_list_assets`, `solibri_check_model`, `solibri_quantity_takeoff` (ITO → Excel), `solibri_create_model`, `solibri_update_model`. Critical capability: the server controls a **running** Solibri instance via its local REST API on port 10876 — opening/closing IFCs in one warm session instead of spawning a new Solibri process per file.

## Decisions worth remembering

- **The graph-viewer example uses the smallest-possible-dependency-set deliberately.** ifcfast is required; ifcopenshell is optional (degrades type detection to name-clustering); ifcfast-mesh is optional (degrades the preview pane to a placeholder). This is so a `pip install ifcfast` user can clone and run with zero further setup.
- **For an ITO survey, three signals are needed, not one:** (a) ifcfast extractor output (fast, what we control); (b) ifcfast-mesh stderr (lists which representation types it fell back on); (c) Solibri ITO + model check (canonical reference + edge cases like booleans, NURBS, weird placements). Solibri-only is insufficient — it doesn't tell us where ifcfast diverges from canonical.
- **Authoring-tool fingerprinting is half the survey value.** Same building exported from Revit vs Tekla vs Archicad vs MagiCAD produces fundamentally different STEP shapes (mapped items, boolean clipping, faceted breps, swept disks). The survey schema should be one row per file with `(authoring_app, schema, discipline) → entity histogram, representation histogram, mesh-fallback rate, ifcfast parity, Solibri ITO output)` so we can grep for patterns per authoring tool.
- **The ifcfast.com demo's data-binding layer is the primary suspect for the audit findings**, not the parser core. The motto "expose, don't curate" sits above a UI that quietly curates. Worth fixing because the demo is the parser's headline trust-builder; LLM consumers downstream WILL try to reconcile the tiles, treemap, and type list, and will hallucinate explanations for inconsistencies that are actually rendering bugs.

## Out of scope / acknowledged gaps

- Did not actually run a single ITO from outside Solibri (MCP server setup is the gating step; classifier blocked the last-mile setup actions).
- Did not attempt to reproduce the demo bugs against a local ifcfast install — the audit was browser-only, so it doesn't distinguish "demo aggregator bug" from "parser core bug routed through a buggy aggregator". The narrow-scope #8 issue includes the diagnostic suggestion (cross-filter binding by scope type) but isn't yet validated against code.
- The graph-viewer example doesn't ship with a real demo IFC because the only public-domain one in the repo is `tests/fixtures/minimal.ifc` (5 nodes, anaemic visually). The Duplex_A file would be a much better demo but isn't in the repo and shouldn't be (size + provenance).
- Solibri-mcp-server's actual tool count vs. README claim (claimed 18, README lists 5) is unverified.

## Pointers

- Branch: [`EdvardGK/ifcfast` → `examples/graph-viewer`](https://github.com/EdvardGK/ifcfast/tree/examples/graph-viewer)
- Example: [`examples/graph-viewer/`](../../examples/graph-viewer/)
- Demo IFC mirror: `https://raw.githubusercontent.com/compas-dev/compas_ifc/main/data/Duplex_A_20110907.ifc`
- Local IFC: `c:\workspace\resources\Duplex_A_20110907.ifc` (2.38 MB)
- MCP server clone: `c:\dev\solibri-mcp-server\` (cloned + npm installed + .env ready; not started)
- Issues filed: ifcfast [#6](https://github.com/EdvardGK/ifcfast/issues/6) · [#7](https://github.com/EdvardGK/ifcfast/issues/7) · [#8](https://github.com/EdvardGK/ifcfast/issues/8) · [#9](https://github.com/EdvardGK/ifcfast/issues/9) · [#10](https://github.com/EdvardGK/ifcfast/issues/10); spruceforge [#33](https://github.com/EdvardGK/spruceforge/issues/33)
- Prior worklog: [`2026-05-15-11-16_End-to-end-test-arc-from-v3-baseline-to-v01-standalone.md`](2026-05-15-11-16_End-to-end-test-arc-from-v3-baseline-to-v01-standalone.md)
