---
name: design-system-guide
description: Write down an app's design rules as one design-system doc taken from its code (color / radius / shadow / type tokens for light and dark, WCAG contrast measured, components and when to use each, do and don't), turn the rules a machine can judge into checks (no hard-coded colors or radii, forbidden props), and show the result as a page people can look at (an HTML sample of tokens and every component side by side in both themes, or a catalog of the real components) — including whether Storybook is worth adding. Use when the user says "デザインガイドラインを作りたい", "デザインガイドラインみたい", "デザインシステムをまとめて", "トークンを整理して", "デザインのルールを決めたい", "ルールを守らせたい", "色の直書きを止めたい", "コントラストを確かめて", "見本を html で", "部品を全部並べたページ", "デザイン確認ページ", "storybook 入れるべき?", "write a design system doc", "style guide", "design tokens", "component catalog", "check contrast", "should we add Storybook".
compatibility: Node.js for scripts/contrast.mjs; bash and grep for scripts/find-raw-styles.sh. A page-publishing tool (artifacts) is optional for sharing the HTML sample.
---

# design-system-guide — rules from the code, checks for what a machine can judge, a page to look at

A UI's design rules end up in three places, and they drift apart unless one is the source:

1. **The doc** (`docs/design-system.md` or wherever the project keeps docs) — the source. People and agents read it before touching a screen.
2. **Checks** — the part of the doc a machine can judge (no raw colors, no arbitrary radii, no OS tooltips). A rule that only lives in prose gets broken quietly; a check stops it at commit.
3. **A page to look at** — an HTML sample or a catalog of the real components, in both themes. Derived from the doc and the token file; never the source.

Pick the parts the user asked for. "見たい" alone usually means: summarize the doc in the reply, then offer (or make) the page.

## A. Write or refresh the doc

1. **Find the sources** before writing anything. Read the project's docs index first if it has one.
   - Token values: CSS custom properties (`grep -rn -- '--[a-z-]*:' --include=*.css`), Tailwind v4 `@theme` / v3 `tailwind.config`, a theme object in TS.
   - How the theme switches: an attribute or class on `<html>` (`data-theme`, `.dark`), `prefers-color-scheme`, or a runtime setting. Note which selector carries the dark values; it decides how a sample can show both themes.
   - The component kit (a `components/ui/` style folder, its barrel export) and its props.
   - Rules already enforced: lint rules about DOM props / globals, tests on screen copy, check scripts.
   - Decisions the owner already made (dated notes in docs, decision records).
2. **Write the doc in the fixed outline** of `references/doc-template.md`: theme mechanism, token tables (light and dark value, Tailwind name, *role* not color name), contrast, radius / shadow / type / sizes, visual rules, components (when to use, main props, what not to hand-build), do and don't.
3. **Measure contrast instead of eyeballing it**: run `scripts/contrast.mjs` on the token file with every text token over every surface token, both themes (usage in the script header). Write the lowest passing pair and every pair under 4.5:1 into the doc with the date, as "do not use this pair". Don't change token values to make a pair pass on your own — propose the change to the owner.
4. **Rules come from the code and the owner, not from taste.** Where the code is inconsistent (two radii for the same part, a gray that is not a token), list it as a question for the owner instead of picking one silently. Record each owner decision with an absolute date and the reason, so the next person does not re-argue it.
5. Phrase every rule as what to write instead ("use `rounded-control`, not `rounded-[8px]`"), so it can be followed and checked.

## B. Make the rules enforceable

1. **Sort the rules**: machine-checkable vs human judgment.
   - Raw values (hex, `rgb()`, `bg-white`, `bg-[#..]`, `rounded-[4px]`, `shadow-[..]`) → `scripts/find-raw-styles.sh <ui dirs> --allow <token file>`.
   - Forbidden DOM props or globals (`title` tooltips, `confirm` / `alert`, `outline-none` alone) → a lint rule in the project's linter config, with a message that names the replacement.
   - Copy rules (words to avoid) → a test over the strings file.
   - Visual rules ("selected nav is the soft accent", "pages are not white") → not checkable; they go to review, with screenshots in both themes.
2. **Wire the checks into the project's own check runner** (pre-commit / CI / its check script), not as a one-off run. The failure message says what to use instead and where the doc is.
3. **Fix or list existing violations** before turning the check on. A check that starts red trains people to skip it. Never loosen a pattern to get green; exclude a specific path with `--allow` and say why.

## C. Show it

Ask what the page is for before building infrastructure. In practice the need is usually "see everything at once to check the look", not "develop one component in isolation". Options, cheapest first:

| Option | What it is | Good for | Cost |
|---|---|---|---|
| HTML sample | One static page that redraws tokens and components with CSS copied from the token file | Seeing and sharing the guideline today, reviewing with non-engineers | Imitates the components, so it drifts; label it as a reference with source and date |
| Catalog page from the real components | A separate build entry (e.g. a second HTML entry in the bundler) that renders every component in the kit | A look check that cannot drift | One entry file to maintain; screens that need app data still need fakes |
| Dev-only route in the app | The same catalog behind a route compiled only in development | Seeing parts in the real runtime (fonts, zoom, window chrome) | Needs the app running |
| Storybook | One story per component, controls for props | Developing and documenting components one by one | A dependency and config to keep current; screens whose code reads IPC / global stores need mocks and store resets per story |

Build the HTML sample with `references/sample-page.md`. If the session offers a page-publishing tool, publish it and give the link; otherwise write the file and give its path. Then look at it in both themes (with a capture skill if one is installed).

## D. Keep them in step

When a token or component changes: update the doc's tables first, rerun `contrast.mjs` for changed colors, then regenerate the sample (it states its source files and date, so a stale one is recognisable).

## Worked example: an Electron + React + Tailwind v4 desktop app

Adapt, don't copy: the names below belong to that app.

- The doc already existed (tokens as CSS variables, light on `:root`, dark on `:root[data-theme='dark']`; a `components/ui/` kit; owner decisions dated in the doc). The user asked "デザインガイドラインみたい": a reply summarising the doc came first, then "html で見たい" → an HTML sample published as a page.
- **Both themes side by side**: because the dark values hang off `:root[...]`, one document can show only one theme. The sample copied the values into `.t-light` / `.t-dark` classes on two panels (`references/sample-page.md`). Showing the real components side by side would need iframes.
- **Contrast**: `contrast.mjs` reproduced the doc's hand-checked numbers (lowest passing 4.61; three pairs under 4.5, which the doc lists as "do not use").
- **A rule nobody checked**: the doc said "no arbitrary radii", but no lint or check enforced it; `find-raw-styles.sh` found one `rounded-[4px]` in a small key-cap component. That is the reason for part B.
- **Storybook, tried and removed**: Storybook (React + Vite builder) worked for the kit after: the app's aliases and the Tailwind plugin added in `viteFinal`; a preview decorator that sets `data-theme` on `<html>` from a toolbar global; a memory router around stories (components render router links); the app's tooltip host mounted once; pnpm refusing esbuild's install script (declared in the workspace's allowed-builds list); telemetry turned off. Screen-level stories would have needed a fake of the preload API (about 80 IPC methods) plus store resets. The user then said per-component demand was low and what they wanted was one design-check page with every part, so Storybook came out again and the all-parts page became the plan.
