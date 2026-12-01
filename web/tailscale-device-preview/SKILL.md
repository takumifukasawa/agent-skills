---
name: tailscale-device-preview
description: Start a local dev server (Vite, Astro, Next, any localhost server) on a free port without touching other projects' servers, and open it on a real phone or another machine over Tailscale — plain http on the tailnet, or https through Tailscale Serve when the page needs a secure context (WebGPU, camera, microphone, motion sensors, service workers). Stop only what this session started. Use when the user says "local で確認したい", "実機で見たい", "iPhone で開きたい", "スマホで確認したい", "tailscale の url ほしい", "dev サーバー立てて", "同じ wifi で開けない", "プレビューを止めて", "open it on my phone", "preview on device", "give me a tailscale url".
compatibility: Tailscale on this machine and on the device, signed in to the same tailnet. macOS or Linux (lsof, jq).
---

# tailscale-device-preview — a dev server, reachable from the phone

Checking a web page on a real device usually fails in one of three dull ways: the port is already taken by another project's server (and killing it breaks someone else's session), the server only listens on `localhost`, or the page loads but a browser API refuses to work because plain http on a LAN or tailnet address is not a secure context. This skill handles the three in order.

## Rules

- **Never stop a process this session did not start.** Fixed ports like 5173 are often held by another project or another agent session; pick a free port instead. Before killing anything, check its command line (`lsof -nP -iTCP:<port> -sTCP:LISTEN`, then `ps -o command= -p <pid>`).
- **Keep the machine name, tailnet name and tailnet IP out of committed files.** Give the URL in chat; in docs write `<machine>.<tailnet>.ts.net`. These identify a machine and its owner.
- If a server for the same thing is already running (another session started it), reuse it rather than starting a second one.

## Start

1. **Free port**: `${CLAUDE_SKILL_DIR}/scripts/free-port.sh 5175 5199`.
2. **Start the server in the background** (the Bash tool's `run_in_background`, not `&`), listening beyond localhost and on that exact port, failing if it is taken rather than drifting to another port:
   - Vite: `vite --host --port <p> --strictPort` (or the project's wrapper script). Vite rejects unknown host names, so add `server.allowedHosts: ['.ts.net']` if you will open it by MagicDNS name.
   - Astro: `astro dev --host --port <p>`; Next: `next dev -H 0.0.0.0 -p <p>`.
   - Prefer the project's own script if it has `--host` / `--port` flags.
3. **Wait until it answers**: `for i in $(seq 1 20); do curl -s -o /dev/null -w '%{http_code}\n' http://localhost:<p>/ && break; sleep 1; done`.
4. **Name and CLI**: `${CLAUDE_SKILL_DIR}/scripts/ts-name.sh` prints the tailscale CLI path and the MagicDNS name.
5. **Pick http or https**:
   - Plain pages: `http://<name>:<p>/` works over the tailnet as is.
   - Pages that need a secure context (WebGPU, `getUserMedia`, DeviceMotion/Orientation on iOS, service workers, clipboard): http on a tailnet address is *not* secure, so those APIs fail or are missing, which looks like a bug in the page. Put Tailscale Serve in front:
     ```bash
     <cli> serve status
     <cli> serve --bg --https=8443 http://127.0.0.1:<p>
     ```
     If 8443 already points somewhere you did not set up, leave it and use another port (8444, …). If the command hangs or says Serve is not enabled, Serve has to be turned on once for the tailnet in the admin console; ask the user to do it.
6. **Hand over the URLs**: `http://localhost:<p>/` for this machine, and `https://<name>:8443/` (or the http one) for the device. If the device cannot open it, check that Tailscale is connected on the device. Being on the same Wi-Fi is not enough, and neither is it required.

## Stop

Stop only what you started: the background task that runs the server (`TaskStop`), and the Serve entry you added: `<cli> serve --https=8443 off`. Avoid `serve reset`, which also removes entries you didn't add.

If you leave them running at the end of the session (the user wants to keep looking), say so and note the port and the Serve port in the project's handoff notes, with the machine name left out, so the next session can reuse them instead of starting a duplicate.

## Worked example (adapt, don't copy)

A WebGPU sketch built with Vite, developed while another project held 5173 and 5174: `free-port.sh` gave 5175. The project's wrapper ran `vite --host --port 5175 --strictPort` with `allowedHosts: ['.ts.net']`. On the phone, `http://<name>:5175/` loaded, but the page showed its "WebGPU not available" message, because `navigator.gpu` is undefined outside a secure context. `serve --bg --https=8443 http://127.0.0.1:5175` fixed it. The first time, Serve had to be enabled for the tailnet.
