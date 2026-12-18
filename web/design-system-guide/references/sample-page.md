# HTML sample of a design system

One self-contained HTML file that shows the tokens and the components in both themes. It is a reference picture of
the doc, not the components themselves, so it says so and names its sources and date.

## Content, top to bottom

1. Title, one-line purpose, the 2–3 core rules as small cards, and a source line:
   "Source: <doc path>, <token file> (as of YYYY-MM-DD). Click a token name to copy it."
2. A row of section links (sticky on wide screens).
3. **Preview**: two panels, light and dark, each a miniature screen built from the tokens — sidebar with nav items
   (one selected), page title with a count pill, tabs, every button variant and size, chips in every tone, notices in
   every tone (one with an action button), stepper (done / current / to do), a form card (search, labelled input with
   help, switch, checkbox, the action row with a status note and primary last), a list card (icon tile, title, count,
   "see all", rows). Tabs, switch, checkbox and nav respond to clicks. Sample names and dates are marked as samples.
4. **Color table**: variable, utility, light swatch + value, dark swatch + value, role. Then the contrast paragraph.
5. **Radius / shadow / type**: radius and shadow with a small drawn demo per row, the type scale, the size reference.
6. **Visual rules**: numbered cards.
7. **Components**: one table per group — name (copyable), when to use, main props.
8. **Do and don't** as cards. Footer: "the doc is the source; change it there".

## How to build it

- **Scope the tokens per panel.** Copy the light and dark values from the token file into two classes
  (`.t-light{--bg:...}` / `.t-dark{--bg:...}`) and write the component CSS against the variables, so the same markup
  renders in both panels. This is needed whenever the project's dark values hang off `:root[...]` or `html.dark`:
  one document can only be in one of those states.
- **The page chrome** follows the viewer's theme (`color-scheme: light dark` and `light-dark()` on the page's own
  variables), separate from the two preview panels.
- **Copy the component CSS from the source**, not from memory: open each component's class list (height, padding,
  radius, font size and weight, which token for background / text / border, focus ring) and translate it.
- **Data in arrays, rendered with `map().join('')`**: tokens, radii, type scale, rules, components, don'ts. Escape
  every value before it goes into HTML. One script at the end of `<body>`, wrapped in a block.
- No external libraries or fonts are needed; use the project's own font stack.
- Copy-on-click for token and component names (`navigator.clipboard.writeText` inside the click handler, failure
  ignored).
- Narrow screens: panels stack under ~900px, tables turn into label/value rows under ~600px, nothing wider than the
  viewport.

## Before handing it over

- Syntax-check the script: extract the `<script>` body to a file and run `node --check` on it.
- Look at it in light and dark (and at a phone width) — a screenshot tool or a capture skill if available.
- Publish it if the session has a page-publishing tool and give the link; otherwise give the file path. Keep the
  file outside the project repo unless the user wants it committed (it duplicates the doc).
