# agent-skills

[日本語](./README.ja.md)

A collection of Claude Code skills (Agent Skills), distributed as a plugin marketplace with one plugin per category.

## Install

### Claude Code (recommended): as plugins

```
/plugin marketplace add takumifukasawa/agent-skills
/plugin install meta@takumifukasawa-agent-skills
/plugin install gamedev@takumifukasawa-agent-skills
/plugin install blog@takumifukasawa-agent-skills
/plugin install security@takumifukasawa-agent-skills
/plugin install testing@takumifukasawa-agent-skills
/plugin install learn@takumifukasawa-agent-skills
/plugin install web@takumifukasawa-agent-skills
```

Install only the categories you want, then run `/reload-plugins` (or start a new session). Plugin skills are namespaced (`/gamedev:mobile-audio-render`) and still trigger from their `description`.

To update: `/plugin marketplace update takumifukasawa-agent-skills`, then `/plugin update <plugin>@takumifukasawa-agent-skills` — or enable auto-update for the marketplace in `/plugin`. No `version` is set, so every commit is a new version.

If you registered this marketplace under its old name `takumi-agent-skills`, remove it and add it again:

```
/plugin marketplace remove takumi-agent-skills
/plugin marketplace add takumifukasawa/agent-skills
```

### Codex, or a machine without the plugin: symlink / copy

**Do not combine this with the plugin in the same Claude profile**: both load, so each skill appears twice.

```bash
git clone https://github.com/takumifukasawa/agent-skills ~/dev/agent-skills
cd ~/dev/agent-skills && ./install.sh            # links every skill flat into $CLAUDE_CONFIG_DIR/skills/ (else ~/.claude/skills/)
DEST="/path/one /path/two" ./install.sh          # link into multiple destinations (e.g. a second profile)
DEST="/personal" DEST_WORK="/work" ./install.sh  # DEST_WORK leaves out skills marked `scope: personal`
```

Put the destinations in a gitignored `.install.local.sh` next to `install.sh` (`DEST="..."`, `DEST_WORK="..."`); it's sourced automatically. `DEST` gets every skill; `DEST_WORK` (a work profile) gets every skill except those whose frontmatter has `metadata:` / `  scope: personal` — the ones that carry work into personal accounts or publications (currently blog-review, session-transcript-excerpt, cosense-add) or send content to a machine of the user's own (qwen-delegate). Each run also removes its own links that are broken or no longer wanted, and never touches anything else in the destination. Codex reads `$CODEX_HOME/skills` per profile, plus `~/.agents/skills` shared by every profile, so list `$CODEX_HOME/skills` to keep profiles apart.

The repo's git hooks (`core.hooksPath .githooks`, set by `install.sh`) re-run `install.sh --quiet` after a pull or a branch checkout in the main checkout, so new skills appear without a manual step. Don't run it from a linked worktree: the links would break when the worktree is removed (the script refuses). `install.ps1` doesn't read `scope` yet.

On Windows, `install.sh` also runs from Git Bash (which is what runs the git hooks there): it makes directory junctions instead of symlinks, so it needs neither Developer Mode nor admin rights, and the hooks keep the profiles current. Prefer it to `install.ps1` when Git for Windows is installed.

A single skill can be copied without cloning (re-run to update; note the category in the path):

```bash
npx degit takumifukasawa/agent-skills/meta/skill-creator "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/skill-creator"
```

**Windows (native PowerShell, no WSL):** use `install.ps1`.

```powershell
./install.ps1                           # copies every skill into %USERPROFILE%\.claude\skills\
./install.ps1 -Link                     # link instead of copy — edits apply without re-running
./install.ps1 -Dest 'C:\one','C:\two'   # install into multiple destinations
```

A gitignored `.install.local.ps1` (setting `$Dest = @('...', '...')`) is dot-sourced when `-Dest` isn't passed. It **copies** by default, so re-run it after `git pull` or after editing a skill. `-Link` uses directory junctions (no admin rights or Developer Mode needed, works across drives), falling back to a symlink and then to a copy. If PowerShell refuses to run the file (`UnauthorizedAccess`), run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or `powershell -ExecutionPolicy Bypass -File .\install.ps1`. Inside WSL, use `./install.sh`.

Skills are loaded at session start. If a skill isn't recognized, start a new session or run `/clear`.

## Skills

Each skill folder has a `SKILL.md` (what Claude reads) and a `README.ja.md` (a Japanese explanation for people).

### meta

| Skill | Description |
|---|---|
| [skill-creator](./meta/skill-creator/SKILL.md) | Create a skill interactively, or align an existing one with the conventions |
| [retrospective-codify](./meta/retrospective-codify/SKILL.md) | Extract a reusable skill from the current session's trial-and-error |
| [double-check](./meta/double-check/SKILL.md) | Independently re-derive (検算) a plan or implementation to confirm it is correct |
| [dev-preview](./meta/dev-preview/SKILL.md) | Build and launch the current working tree the way the repository says to, check that what opened really comes from this tree, and stop only what this session started |
| [context-catchup](./meta/context-catchup/SKILL.md) | At session start, read docs, memory and VCS state into a "where are we" briefing (repos without agent-harness) |
| [context-handoff](./meta/context-handoff/SKILL.md) | Before ending a session, bring docs and memory up to date and leave a resume point (repos without agent-harness) |
| [agent-switch-handoff](./meta/agent-switch-handoff/SKILL.md) | Hand work to another agent or machine (Claude Code ↔ Codex) with one paste-ready brief, and check a received brief against the repo before resuming |
| [send-to-session](./meta/send-to-session/SKILL.md) | Send another running session (Claude Code, or Codex via the clipboard) a self-contained message: a status, a task, findings, or "stop / wait"; follow up by content |
| [summarize-answer](./meta/summarize-answer/SKILL.md) | On request, cut the assistant's own answer to about three lines: the outcome, what waits for the user, the caveat that matters; nothing added, nothing softened |
| [git-sync-from-base](./meta/git-sync-from-base/SKILL.md) | Bring a branch (or every worktree, parents first) up to date with the branch it was cut from (not always main); handles a squash-merged parent; never pushes or deletes |
| [git-finish-to-base](./meta/git-finish-to-base/SKILL.md) | Finish a branch into the branch it was cut from: sync and check first, then merge locally or open a PR against that base; asks before pushing or deleting |
| [parallel-worktree-task](./meta/parallel-worktree-task/SKILL.md) | Run implementer subagents in parallel, one git worktree each, and merge each branch back with guards (dirty main checkout, conflicts, never merge-and-remove in one go) |
| [skill-candidates-from-logs](./meta/skill-candidates-from-logs/SKILL.md) | Count what past sessions of a project repeated (Bash commands, prompt boilerplate) and propose skills / scripts with the evidence |
| [task-eta](./meta/task-eta/SKILL.md) | Check progress and estimate time remaining on a background Claude Code task |
| [qwen-delegate](./meta/qwen-delegate/SKILL.md) | Hand a task to qwen4 on a local Ollama from a Claude session, read-only unless asked to edit |
| [fable-review](./meta/fable-review/SKILL.md) | Have a Fable subagent check a plan, diff, document or answer, then verify its findings before reporting |
| [orchestrator-model-split](./meta/orchestrator-model-split/SKILL.md) | Split models between the orchestrator and subagents (`CLAUDE_CODE_SUBAGENT_MODEL`) and know where the default does not apply |

### blog

| Skill | Description |
|---|---|
| [blog-review](./blog/blog-review/SKILL.md) | Review a Markdown blog article for content, Japanese proofreading, and platform-format checks |
| [session-transcript-excerpt](./blog/session-transcript-excerpt/SKILL.md) | Pull the dialogue about one piece of work out of past Claude Code session logs and quote it verbatim for a making-of post, with quote and leak checks |

### cosense

| Skill | Description |
|---|---|
| [cosense-add](./cosense/cosense-add/SKILL.md) | Add a term or what you looked up to your own Cosense (Scrapbox) project as one page (or append to the existing one), reading the format rules from Cosense itself. Formerly vocab-add |

### gamedev

| Skill | Description |
|---|---|
| [game-icon-from-screenshot](./gamedev/game-icon-from-screenshot/SKILL.md) | Generate a square app icon by screenshotting the real running game |
| [game-store-assets](./gamedev/game-store-assets/SKILL.md) | Generate store screenshots, a feature graphic and listing text from the real running game, and a picker page (Artifact) to choose the set, app icons included |
| [game-gameplay-video](./gamedev/game-gameplay-video/SKILL.md) | Capture real gameplay video of a web/canvas game and cut it into a finished ad video |
| [version-history-update](./gamedev/version-history-update/SKILL.md) | Update a per-version changelog from the repo's version signals (AB variants, analyses, rollout tables) |
| [mobile-audio-render](./gamedev/mobile-audio-render/SKILL.md) | Find and fix Web Audio crackle/pops on real phones (Android Chrome) and heavy three.js rendering, with on-device audio tracing over USB |
| [three-render-pitfalls](./gamedev/three-render-pitfalls/SKILL.md) | Fix three.js bloom (UnrealBloomPass) flicker around thin lights with a drop-in StableBloom, measure flicker with numbers, and avoid common shader traps |
| [verify-in-unity](./gamedev/verify-in-unity/SKILL.md) | Self-verify a change inside the Unity Editor via Unity MCP: compile check, play mode, driving the UI, logs/asserts/screenshots, restore |

### testing

| Skill | Description |
|---|---|
| [flaky-test-triage](./testing/flaky-test-triage/SKILL.md) | Reproduce under load and fix tests that only fail in the full run, in git hooks or in CI, instead of raising time-outs or skipping |
| [capture-result](./testing/capture-result/SKILL.md) | Capture what visual or audio work produced (image, GIF, video, audio), compare it with the before state when there is one, and say what changed, unintended changes included |

### security

| Skill | Description |
|---|---|
| [leak-audit](./security/leak-audit/SKILL.md) | Audit the working tree and full git history for secrets and private names before publishing, and plan the cleanup (history rewrite, rotating secrets, re-cloning copies) |

### learn

| Skill | Description |
|---|---|
| [learning-report](./learn/learning-report/SKILL.md) | Turn finished work into a study report: images and video, how it works, how to operate the tools, how the look was made, every question asked with a checked answer. Markdown + assets in one local library, viewed as HTML from a shared theme |
| [guided-walkthrough](./learn/guided-walkthrough/SKILL.md) | Learn a tool you built (a Houdini HDA, a node network, a shader or render pipeline) by walking it from upstream, one stage per turn: what to select, what to look at, which attributes to inspect, one parameter experiment, your prediction, then why (data structure, flow, math, effect on the look) |

### web

| Skill | Description |
|---|---|
| [tailscale-device-preview](./web/tailscale-device-preview/SKILL.md) | Start a dev server on a free port and open it on a real phone over Tailscale, with Tailscale Serve https for pages that need a secure context (WebGPU, camera, sensors) |

## Repository layout

Skills are organized into category folders, each skill being `<category>/<skill-name>/`. Each category is one plugin in `.claude-plugin/marketplace.json`.

```
agent-skills/
├── .claude-plugin/marketplace.json   # one plugin per category, listing its skills
├── meta/
│   └── skill-creator/
│       ├── SKILL.md                  # what Claude reads (drives behavior)
│       └── README.ja.md              # Japanese explanation for people
├── blog/
├── gamedev/
├── learn/
├── testing/
└── security/
```

Categories are for organizing this repo only. `install.sh` links skills **flat** into `<config dir>/skills/` (`$CLAUDE_CONFIG_DIR`, else `~/.claude`; `DEST` for other profiles) by their directory name, so the frontmatter `name` matches the skill's own folder name — no category prefix.

### Languages

- **`SKILL.md` body and `references/`: English or Japanese**, whichever is easier to write and maintain. Claude follows either equally well.
- **`description`: include the phrases users actually type**, Japanese trigger phrases included. Triggering is decided by the `description` alone, so this matters more than the body's language.
- **`README.ja.md`: a Japanese entry point for people**, in every skill folder (plus this repo's `README.ja.md`). Claude never loads it, so it has no effect on behavior. When the `SKILL.md` body is already Japanese, a short summary and when-to-use is enough. Keep it in sync when a skill changes.

## Developing skills

- **Create one**: invoke the `skill-creator` skill ("I want to create a skill", "turn this workflow into a skill"). It generates a scaffold that follows the conventions.
- **Register it**: add the skill to its plugin's `skills` list in `.claude-plugin/marketplace.json`, and check with `claude plugin validate .`.
- **Bundled files** are referenced as `${CLAUDE_SKILL_DIR}/scripts/...` in SKILL.md, because a plugin runs from a cache copy, not from this checkout.
- **Keep it public-safe**: this repo is public. Agents follow [AGENTS.md](./AGENTS.md): neutral terms only, `scripts/check-public.sh --all` and `scripts/check-skills.sh` before calling an edit done, and commits through the pre-commit hook (`git config core.hooksPath .githooks`, set by `install.sh`). Put your private terms (company / product / game / host names) in a gitignored `.public-check.local`, one regex per line.
- **Try one inside this repo**: symlink it into `.claude/skills/` (git-ignored), e.g. `ln -snf ../../meta/skill-creator .claude/skills/skill-creator`.

### What a skill is

A self-contained directory + a single `SKILL.md` — an instruction sheet telling Claude *when* and *how* to act. Only the `description` in the frontmatter is scanned at all times; the body is loaded when the skill looks relevant.

```markdown
---
name: my-skill          # kebab-case; must match the directory name
description: when to use this skill (be concrete about triggering words)
---

# Body (steps, rules, knowledge — can be long, since it's read only when triggered)
```

### Design principles

- **Progressive disclosure** — (1) metadata (~100 words) → (2) body (<500 lines) → (3) bundled resources (unlimited). The heavier the content, the further out it lives.
- **Standard resource directories** — `scripts/` (executable code) / `references/` (docs) / `assets/` (templates, images).
- **Make the description "pushy"** — be concrete about *when* to use it. Triggering is decided by this alone.
- Prefer explaining *why* a step matters in the body over rigid `ALWAYS`/`NEVER` commands.

## References

- [anthropics/skills](https://github.com/anthropics/skills) — official collection + spec (`spec/`) + template (`template/`). The conventions here follow this.
- [mizchi/skills](https://github.com/mizchi/skills) — community collection distributed via APM.

## License

[MIT](./LICENSE)
