# Outline of a design-system doc

Write in the project's docs language. Keep each section to what someone changing a screen needs; link to code instead of pasting it.

```markdown
# design system — tokens and components

One paragraph: colors, radii and shadows come from tokens; parts come from <component folder>. A missing part is
added to <component folder> (and one line here), not built inside a page.

- Token definitions: <token file> (the only place values are written)
- Components: <component folder> (import from <barrel>)
- Theme switching: <files>

## Theme
How the theme is chosen (setting / OS), where it is applied (attribute or class on <html>), which selector carries
the dark values, and whether `dark:` variants are needed at all (with tokens they usually are not).
Platform variants (e.g. a macOS-only variant), global zoom or base font size, if any.

## Tokens
### Color
| CSS variable | Utility | Light | Dark | Role / where it is used |
One row per token. The last column is the role ("card, input, secondary button"), not the color ("white").
Then: pairing rules (soft background → same-family text; text on the primary fill).

### Contrast
Measured with <tool> on <date>: which text tokens over which surfaces, the lowest passing pair and its ratio, and
every pair under 4.5:1 as "do not use". "Re-measure after changing a value."

### Radius, shadow, type
| Variable | Utility | Used for |
Type scale: | Role | size / weight |. Size reference: sidebar width, page padding, control heights.

### Visual rules
Numbered, each one concrete and checkable by eye ("selected nav item: soft accent background, accent text, 600,
8px radius; no side bar, no gray fill"). Owner decisions carry the date.

## Components
Grouped (frame / buttons / inputs / status / list rows / app-wide hosts). Per component: | Name | When to use | Main props |.
Rules that cut across components ("one primary button per screen", "action row at bottom right, primary last",
"pass `loading`, don't hand-roll a spinner"). A short usage snippet per group.

## Do and don't
- No raw color / radius / shadow values (checked by <check name>).
- Don't rebuild buttons, inputs, tabs, chips, notices, cards in a page.
- Platform widgets the app redraws itself (tooltips, selects, context menus, confirm dialogs) and the lint rule
  that enforces each.
- Focus ring stays visible.
- Contrast pairs not to use.
- How results are reported (inline vs toast), async content must not move what is already visible, both themes are
  looked at before calling a visual change done.
```
