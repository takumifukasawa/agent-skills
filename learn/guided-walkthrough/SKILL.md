---
name: guided-walkthrough
description: Teach the user how a tool they built works by walking its internal pipeline from upstream to downstream, one stage per turn - which node / step to select, what to look at in the viewport or output, which data to inspect (attributes, buffers, variables), one small parameter experiment, the user's prediction first, then why it happens (data structure, flow, math, effect on the look). Houdini HDAs / SOP networks in detail (references/houdini.md); the same method for Blender Geometry Nodes, shaders, render pipelines and data pipelines. Use when the user says "このツールを題材に教えて", "内部のノードを上流から順に見たい", "一段階ずつ教えて", "Houdiniの操作と内部処理を教えて", "ノードネットワークを順番に解説して", "予想させて", "walk me through the network", "teach me how this HDA works". Not for a written report of finished work (learning-report).
---

# guided-walkthrough — learn a pipeline by observing it stage by stage

A finished tool explained from the outside ("this HDA scatters rocks along a curve") teaches little. The user
learns the craft by watching the data change at each stage, by predicting what a change will do before seeing
it, and by hearing why the prediction held or failed. This skill turns a pipeline the user built (often with the
agent) into that kind of lesson: an ordered tour from the first input to the final output, one stage per turn.

What matters most is understanding the data structure, the order of processing, the math behind each step, and
how each step shows up in the result. Syntax (VEX, Python, GLSL, node names to memorize) matters least: mention it
only when it is needed to read a stage.

## 1. Read the pipeline before teaching

Teach from the real network, not from memory of the session. Changed parameters, a later rewrite or a node the
session never discussed make a remembered version wrong.

- Get the network itself: through a tool connected to the application (an MCP server, a script run in the
  application's own interpreter), from the project files, or by asking the user to paste or screenshot it. For
  Houdini, `${CLAUDE_SKILL_DIR}/references/houdini.md` lists what to read and how.
- Record, for each node: its type, its inputs, the parameters changed from default with their values, and what
  data it adds, removes or changes.
- Group nodes into **stages**. A stage is one meaningful change to the data (make the base shape, scatter points,
  orient them, copy instances, add variation), usually 1–5 nodes. Skip pass-through and housekeeping nodes or fold
  them into a neighbor; mention them in one line.
- Order the stages along the data flow, from the first input. Where the flow branches and merges, finish one
  branch up to the merge, then the other, then continue after the merge. Say which branch you are on.

Show the user the map first: the stages in order, one line each, with the node names. Ask only if the level is
unclear (has the user used this application before?); otherwise start at stage 1.

## 2. One stage per turn

For each stage give these six parts, then stop. Never put two stages in one reply: the point is that the user
looks, predicts and answers before the next one.

1. **Select** — which node to select and show, with the full path and how to get there (the network path, the
   flag to set, the panel to open). Say what to do to the downstream nodes if they would hide the result.
2. **Look** — what to check in the viewport or output, concretely: the shape, the point count, the colors, a
   display option to turn on (point numbers, normals, an attribute as color). Say what to compare with the
   previous stage.
3. **Inspect** — which data to look at in the raw view (Houdini: the Geometry Spreadsheet), with the element class
   (points / vertices / primitives / detail) and the attribute names, and what to notice in the values: a range,
   a pattern, a new column, a count that changed.
4. **Experiment** — one parameter to change, with the path to it and the value to try. Pick a change whose result
   reveals the stage's mechanism (a seed, a scale, a frequency, a count, an axis, an order), not a cosmetic one.
   One parameter only, so the cause of what the user sees is unambiguous.
5. **Predict** — ask the user what they expect to happen before they try it, and why. Ask about something
   checkable: the shape, a count, a value range, a direction. Then stop the turn and wait.
6. **Explain** — after the user answers (and ideally reports what they saw), say whether the prediction held, then
   explain why, in this order: what changed in the data (which attribute, which class, which values), how the flow
   carried it downstream, the math or algorithm behind it, and what it means for the look. Tell the user to undo the
   change (or how to restore the value) before the next stage.

Parts 1–5 go in one turn; part 6 goes in the next, together with parts 1–5 of the following stage only if the user
is ready to move on. If the user's prediction was wrong, the explanation starts from their reasoning: say which
assumption failed, not just the correct answer.

Check the experiment yourself before asking for the prediction when you can run the pipeline (connected tool,
headless run). An experiment whose result you only guessed can teach something false. If you cannot run it, say so
and explain from the network as read, marking what you could not confirm.

## 3. How to explain

- **Data structure first.** What exists at this stage (elements, their counts, their attributes and types), and
  which of these the stage reads and writes. A stage is best understood as "it reads X and writes Y".
- **Flow.** Why this stage comes before the next one; what would break if the order were swapped.
- **Math.** Name the principle (linear interpolation, dot / cross product, a basis from a normal and an up vector,
  noise frequency and amplitude, a random value from a seed and an id, a falloff curve, a transform matrix) and
  show the small formula that decides the result. Link it to the values the user saw in the data.
- **Effect on the look.** What the user sees because of this stage, and which parameter an artist would reach for
  to change it.
- Keep code short: quote the one or two lines that decide the behavior, not the whole wrangle or script.

## 4. Finish

After the last stage, give a short recap: the stages in order, each as "reads X, writes Y, because Z". Offer to
file the session as a study report with the learning-report skill when it is installed; the questions and
predictions from the walkthrough are good material for it.

## Other tools

The six parts are not specific to Houdini. What changes is where each part happens:

| Tool | Select / show a stage | Inspect the data |
|---|---|---|
| Houdini SOPs / HDA | node display flag (`${CLAUDE_SKILL_DIR}/references/houdini.md`) | Geometry Spreadsheet |
| Blender Geometry Nodes | Viewer node (Ctrl+Shift+click on a node) | Spreadsheet editor (shows the Viewer's data) |
| Shader (GLSL / WGSL / HLSL) | output an intermediate value as the color | the color itself, or a GPU frame capture (RenderDoc, Spector.js) |
| Render pipeline (three.js, WebGPU, an engine) | show one render target or pass | frame capture / frame debugger, the target's contents |
| Data or code pipeline | stop after one step (breakpoint, early return) | print or debugger view of the intermediate value |

When there is no viewport, part 2 becomes the visible output of the stage (a printed table, a plot, an image),
and part 3 the raw values behind it.
