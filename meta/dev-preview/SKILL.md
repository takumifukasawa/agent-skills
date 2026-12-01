---
name: dev-preview
description: Build and launch the current working tree's development version on this machine, the way the repository says to — find the launch steps in AGENTS.md / CLAUDE.md / README or the project's scripts, use a free port and a development data profile, check that what opened really comes from this working tree (not another worktree's server or an already-running instance), and stop only what this session started. Use when the user says "今の状態を試したい", "開発版を開いて", "確認用のアプリをもう一度起動して", "ローカルで動かして", "ビルドして開いて", "プレビューを止めて", "launch the dev build", "run the current tree", "open a preview". To open it on a phone or another machine, use tailscale-device-preview instead.
---

# dev-preview — open the current working tree's development version

The usual failure is not "it didn't start" but "it started, and what you are looking at is something else": another worktree's dev server already holds the port, a desktop app hands focus to the instance that was already running, or the preview writes into the user's everyday data. This skill launches the right thing and checks that it is the right thing.

## 1. Find how this project launches

- Confirm the repository root (`git rev-parse --show-toplevel`) — in a worktree setup, that is the tree you will launch.
- Read the launch steps in `AGENTS.md` / `CLAUDE.md` / README. If there are none, derive them from the project's own scripts and config (`package.json` scripts, `Makefile`, `justfile`, `Cargo.toml`, a `scripts/` directory). Don't reuse commands or local paths from another repository or an earlier session.
- If the project names a dev profile, data directory or environment for previews, note it now (step 3).

## 2. Build only when needed

- A dev server with hot reload: just start it.
- An app that needs a build: build on the first run, or when sources changed since the last build (compare the build output's mtime with the latest commit / changed files). Reopening the same build reuses it.
- A build-only request: build, report where the output is, and don't launch.

## 3. Isolate it

- **Port**: use a free port. Before starting, check what holds the default one (`lsof -nP -iTCP:<port> -sTCP:LISTEN`); if something does, pick another port through the dev server's own flag (`--port`, `PORT=`) rather than stopping it — it may be another worktree's or another session's server.
- **Data**: an app that stores data uses the project's development profile or data store. Resolve its path from the working tree at run time. Check that the preview does not share the user's everyday profile, external data tied to the project, or a production service it connects to.
- **Single-instance desktop apps**: an app that focuses an already-running instance instead of starting a new one shows you the old build. Launch with the project's dev profile / instance flag, or ask before quitting the running instance.

## 4. Check that it is this working tree

- Web: the URL answers, and the process listening on that port runs from this tree (`lsof -a -p <pid> -d cwd`, or the server's startup log showing the root).
- Desktop: the window that opened belongs to the process you started (its pid / binary path is this tree's build output).
- Report the local URL or the window, the port and the pid, and how to stop it. Keep the process running only if the user wants to keep looking.

## 5. Stop

Stop only what this session started — the pids you recorded in step 4. Never kill by port or by name: the same port or binary name may belong to another worktree or another session.
