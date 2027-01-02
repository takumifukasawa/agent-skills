# Houdini (SOP networks and HDAs)

Contents: Reading the network / Getting inside an HDA / The six parts, in Houdini terms / Data structure to teach
along the way / Stage types and what each teaches / Pitfalls while teaching

Read this when the pipeline is a Houdini SOP network or an HDA. Paths below are written as the Houdini UI shows
them; menu names can differ between versions, so check them in the user's version when a step depends on one.

## Reading the network

Use whichever is available, in this order:

1. A connected Houdini tool (an MCP server or a bridge that runs Python in the session): list the children of the
   HDA or the SOP network, their inputs, changed parameters, and each node's geometry summary.
2. A Python Shell in Houdini (Windows → Python Shell) or `hython` on the `.hip` file, with a script like this one
   (`root` is the network to read, for example `/obj/geo1/my_tool1`):

   ```python
   import hou
   root = hou.node("/obj/geo1/my_tool1")
   for n in root.children():
       ins = [i.name() if i else "-" for i in n.inputs()]
       changed = [f"{p.name()}={p.evalAsString()}" for p in n.parms() if not p.isAtDefault()]
       print(n.name(), n.type().name(), "inputs:", ins, "changed:", changed)
       if isinstance(n, hou.SopNode) and n.geometry():
           g = n.geometry()
           print("   points", len(g.points()), "prims", len(g.prims()),
                 "point attribs", [a.name() for a in g.pointAttribs()],
                 "prim attribs", [a.name() for a in g.primAttribs()])
   ```

   `n.geometry()` cooks the node; on a heavy network, read the parameters first and cook only the stages you teach.
3. Otherwise ask the user for a screenshot of the network and of the HDA's parameter interface.

Also read the HDA's top-level parameters (the Type Properties' Parameters tab, or `node.parms()` on the HDA node
itself) and which internal parameters reference them (`ch("../...")` expressions). An experiment on a referenced
parameter belongs on the HDA's interface, not inside.

## Getting inside an HDA

- Select the HDA node in the Network Editor and press `I` (or double-click it) to go inside. `U` goes back up.
- A locked HDA can be viewed but not edited, and that includes moving the display flag. Right-click the HDA node →
  **Allow Editing of Contents**. Tell the user that this changes only this instance until they save the definition,
  and that right-click → **Match Current Definition** reverts it to the saved asset when the lesson is over. Never
  save the definition (**Save Node Type**) as part of a lesson.
- Even in a locked HDA, selecting an inner node usually lets the Geometry Spreadsheet show that node's data; only
  the viewport is stuck on the display node.

## The six parts, in Houdini terms

1. **Select** — give the full path (`/obj/geo1/my_tool1/scatter1`). Set the node's **display flag** (the blue bar
   at the right end of the node) so the viewport shows it. To compare with the previous stage, set the **template
   flag** (pink) on the previous node: it is drawn as a wireframe behind the current one. Middle-click a node for
   its info: point / primitive counts, attribute list, bounding box, cook time.
2. **Look** — the viewport's Display Options toolbar (right edge of the Scene View) toggles point numbers, point
   normals and primitive normals. `Cd` is shown as color automatically; another attribute can be shown with a
   visualizer, or by writing it to `Cd` in a temporary wrangle placed after the node (remove it afterwards).
3. **Inspect** — the **Geometry Spreadsheet** pane tab (next to the Scene View in the default desktop). The buttons
   at its top switch between **Points**, **Vertices**, **Primitives** and **Detail**. It follows the selected node
   unless pinned. Vector attributes appear as columns like `P[x] P[y] P[z]`. Packed primitives keep their transform
   in **intrinsics** (Primitives view → the Intrinsics menu).
4. **Experiment** — prefer a parameter on the HDA's interface. If you change one inside, say what it was so the
   user can restore it (right-click the parameter → **Revert to Defaults** only resets to the node's default, which
   may differ from the value the tool used).
5. **Predict** / 6. **Explain** — as in `SKILL.md`.

## Data structure to teach along the way

- **Element classes.** Points (positions), vertices (a primitive's reference to a point; one point can have many
  vertices), primitives (polygons, curves, packed objects, volumes), detail (one value for the whole geometry).
  When the same name exists on several classes, the more specific one wins: vertex over point over primitive over
  detail.
- **Why vertices exist.** A cube's corner is one point shared by three faces. Hard edges and UV seams need a
  different normal or UV per face at that corner, so `N` or `uv` live on vertices there.
- **Attribute types.** Float, integer, string, with a size (1, 3, 4, …) and sometimes a type info (position,
  vector, normal, color, quaternion) that decides how a transform changes it: positions move, vectors rotate,
  normals use the inverse transpose.
- **Common attributes.** `P`, `N`, `Cd`, `uv`, `v`, `pscale`, `scale`, `orient`, `up`, `id`, `name`, `piece`,
  `class`, and groups (shown as filter options rather than columns).

## Stage types and what each teaches

Pick the matching lines when planning a stage; they suggest the experiment and the principle to explain.

| Stage | Data change to point at | Principle | Revealing experiment |
|---|---|---|---|
| Resample a curve | point count, spacing; `curveu` (0–1 along the curve) | arc-length parameterization | Length / segment count |
| Scatter | new points with `sourceprim`, `sourceprimuv`; count follows area × density | uniform random sampling over area, deterministic by seed | Seed, then Count (watch which points stay) |
| Normals | `N` on points or vertices | cross product of edges; cusp angle splits vertices | Cusp Angle, or point vs vertex normals |
| Orientation for copies | `N` + `up` or `orient` | building an orthonormal basis; quaternion; Copy to Points uses `orient` before `N`/`up`, before `v` | swap the up vector, or remove `orient` |
| Scale variation | `pscale` / `scale` | random value mapped through a range or ramp | ramp shape or range |
| Randomness per element | a value from `rand(seed + id)` | hash-based random; changing the point count reorders `@ptnum`, so per-point randomness jumps unless an `id` is kept | Count, and compare `@ptnum` vs `id` |
| Noise deformation | `P` moved along `N` or a vector | noise(P × frequency + offset) × amplitude; frequency sets feature size | Frequency, then Amplitude |
| Copy to Points / instancing | one packed primitive per point, transform in intrinsics | instancing: copies share geometry, only the transform differs | unpack and compare memory / count |
| For-Each loop | each piece processed alone | per-piece local space; metadata iteration | piece attribute, or Single Pass |
| Attribute transfer / promote | values moved between geometries or classes | nearest-neighbor lookup with falloff; averaging when promoting | distance / falloff, promotion method |
| Time dependency | values that change per frame | `@Time` / `$F` in an expression; caching | scrub the timeline before and after a File Cache |

## Pitfalls while teaching

- The viewport shows the display node, the spreadsheet shows the selected node: point out which one the user is
  looking at when the two disagree.
- A parameter with an expression or a channel reference is highlighted; typing a value replaces the expression.
  Say how to get it back (undo, or the expression text) before suggesting the change.
- A downstream node can hide a stage's change (a later node overwrites `Cd`, `pscale` or `P`). If the experiment's
  result does not reach the final output, that is a lesson about the flow: explain which node overwrote it.
