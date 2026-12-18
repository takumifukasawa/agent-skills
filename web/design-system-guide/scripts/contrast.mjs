#!/usr/bin/env node
// WCAG contrast of text tokens on background tokens, per theme, read from a CSS file of custom properties.
//
//   node contrast.mjs <tokens.css> --theme light=':root' --theme "dark=:root|:root[data-theme='dark']" \
//        --fg text,text-2,text-3 --bg bg,surface,fill [--pair primary-fg:primary ...] [--min 4.5] [--strict]
//
// --theme NAME=SEL[|SEL...]  the rule blocks whose custom properties make up that theme, merged left to right
//                            (later blocks override earlier ones, as the cascade does for the dark overrides).
//                            Selectors compare without quotes and spaces, so [data-theme=dark] matches
//                            [data-theme='dark']. Blocks nested in @layer / @media are found too.
// --fg / --bg                token names without the leading "--"; every fg is measured on every bg.
// --pair fg:bg               an extra single pair (repeatable), for pairs that only make sense together.
// --min                      the ratio to meet (default 4.5, WCAG AA body text). 3 for large text and UI parts.
// --strict                   exit 1 when a pair is under --min (default: report only, exit 0).
//
// Colors understood: #rgb #rgba #rrggbb #rrggbbaa, rgb()/rgba() (comma or space syntax, alpha as / a or 4th arg),
// var(--other) within the same theme. A translucent foreground is composited over the background first.
// Anything else (oklch, color-mix, light-dark) is reported as "unparsed" rather than guessed.
import { readFileSync } from 'node:fs'

const args = process.argv.slice(2)
if (!args.length || args.includes('-h') || args.includes('--help')) {
  console.log(readFileSync(new URL(import.meta.url)).toString().split('\n').filter((l) => l.startsWith('//')).map((l) => l.slice(3)).join('\n'))
  process.exit(0)
}
const file = args.shift()
const themes = []
let fg = []
let bg = []
const pairs = []
let min = 4.5
let strict = false
while (args.length) {
  const a = args.shift()
  if (a === '--theme') {
    const v = args.shift()
    const i = v.indexOf('=')
    themes.push({ name: v.slice(0, i), sels: v.slice(i + 1).split('|') })
  } else if (a === '--fg') fg = args.shift().split(',').filter(Boolean)
  else if (a === '--bg') bg = args.shift().split(',').filter(Boolean)
  else if (a === '--pair') pairs.push(args.shift().split(':'))
  else if (a === '--min') min = Number(args.shift())
  else if (a === '--strict') strict = true
  else {
    console.error(`unknown argument: ${a}`)
    process.exit(2)
  }
}
if (!themes.length) themes.push({ name: 'default', sels: [':root'] })

const norm = (s) => s.replace(/['"\s]/g, '')
const css = readFileSync(file, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
// Innermost blocks: "selector { declarations }" with no braces inside.
const blocks = []
for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
  const vars = {}
  for (const d of m[2].matchAll(/--([\w-]+)\s*:\s*([^;]+);?/g)) vars[d[1]] = d[2].trim()
  blocks.push({ sel: norm(m[1]), vars })
}

function themeVars(sels) {
  const out = {}
  for (const s of sels) {
    const hit = blocks.filter((b) => b.sel === norm(s))
    if (!hit.length) console.error(`warning: no block for selector ${s}`)
    for (const b of hit) Object.assign(out, b.vars)
  }
  return out
}

function parse(value, vars, depth = 0) {
  const v = value.trim()
  const ref = v.match(/^var\(--([\w-]+)\s*(?:,\s*(.+))?\)$/)
  if (ref) {
    if (depth > 10) return null
    if (vars[ref[1]] !== undefined) return parse(vars[ref[1]], vars, depth + 1)
    return ref[2] ? parse(ref[2], vars, depth + 1) : null
  }
  let m = v.match(/^#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i)
  if (m) {
    let h = m[1]
    if (h.length <= 4) h = [...h].map((c) => c + c).join('')
    const n = (i) => parseInt(h.slice(i, i + 2), 16)
    return { r: n(0), g: n(2), b: n(4), a: h.length === 8 ? n(6) / 255 : 1 }
  }
  m = v.match(/^rgba?\(([^)]+)\)$/i)
  if (m) {
    const parts = m[1].split(/[\s,/]+/).filter(Boolean)
    const num = (s, max) => (s.endsWith('%') ? (parseFloat(s) / 100) * max : parseFloat(s))
    const [r, g, b] = parts.slice(0, 3).map((p) => num(p, 255))
    const a = parts[3] !== undefined ? num(parts[3], 1) : 1
    if ([r, g, b, a].some(Number.isNaN)) return null
    return { r, g, b, a }
  }
  return null
}

const over = (top, base) => ({
  r: top.r * top.a + base.r * (1 - top.a),
  g: top.g * top.a + base.g * (1 - top.a),
  b: top.b * top.a + base.b * (1 - top.a),
  a: 1
})
const lum = ({ r, g, b }) => {
  const c = (x) => {
    x /= 255
    return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * c(r) + 0.7152 * c(g) + 0.0722 * c(b)
}
const ratio = (a, b) => {
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

let failed = 0
for (const t of themes) {
  const vars = themeVars(t.sels)
  const list = [...fg.flatMap((f) => bg.map((b) => [f, b])), ...pairs]
  console.log(`\n## ${t.name}`)
  const rows = []
  for (const [f, b] of list) {
    const fc = vars[f] !== undefined ? parse(vars[f], vars) : null
    const bc = vars[b] !== undefined ? parse(vars[b], vars) : null
    if (!fc || !bc) {
      rows.push([f, b, 'unparsed', `${vars[f] ?? '(missing)'} on ${vars[b] ?? '(missing)'}`])
      continue
    }
    const base = bc.a < 1 ? over(bc, { r: 255, g: 255, b: 255, a: 1 }) : bc
    const r = ratio(fc.a < 1 ? over(fc, base) : fc, base)
    const ok = r >= min
    if (!ok) failed++
    rows.push([f, b, r.toFixed(2), ok ? 'ok' : `UNDER ${min}`])
  }
  const w = [0, 1, 2].map((i) => Math.max(...rows.map((r) => r[i].length), 4))
  for (const r of rows) console.log(`${r[0].padEnd(w[0])}  on ${r[1].padEnd(w[1])}  ${r[2].padStart(w[2])}  ${r[3]}`)
  const low = rows.filter((r) => r[3] === 'ok').sort((a, b) => a[2] - b[2])[0]
  if (low) console.log(`lowest passing: ${low[0]} on ${low[1]} (${low[2]})`)
}
console.log(`\n${failed} pair(s) under ${min}.`)
process.exit(strict && failed ? 1 : 0)
