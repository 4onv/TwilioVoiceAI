# The Booth — Levi Frontend & `/state` Dashboard

A loopback-only real-time dashboard for Levi's `/state` WebSocket feed, built with a trusted Node/TypeScript BFF (`@levi/server`), a shared Zod contract (`@levi/shared`), and a React/Vite UI (`@levi/web`).

```text
Live  FastAPI :8080/state ── read-only WS (Bearer) ─┐
                                                    ├─ BFF :3001 ── SSE (/events) ── The Booth :5173
Demo  Shared deterministic simulator ───────────────┘               ← HTTP controls (Demo only)
```

> **Security model:** Only the BFF reads `frontend/.env` and connects to FastAPI `/state` with `Authorization: Bearer <STATE_TOKEN>`. The browser bundle never receives `STATE_TOKEN` or talks to `/state` directly. Both Vite (`127.0.0.1:5173`) and the BFF (`127.0.0.1:3001`) bind strictly to loopback and reject foreign `Host` or `Origin` headers before sending data.

---

## Prerequisites

- **Node.js** `>= 22` (see [.nvmrc](./.nvmrc), verified on Node 24)
- **Python + `uv`** (only needed for Live mode or running the signed loopback driver `npm run test:loopback`)

---

## 1. Demo Quickstart (No Backend or Secrets Needed)

Demo mode is the default (`BOOTH_MODE=demo`). It runs a shared deterministic simulator covering all five scenarios.

```sh
cd frontend
npm ci
npm run dev
```

Open **http://127.0.0.1:5173** in your browser:

1. Start with **Remembered Follow-Up** (`remembered_follow_up`) to see the lead two-call flow: Call 1 enters `CHECK_IN` and ends, then a second distinct call ID enters `FOLLOW_UP`.
2. Try the other built-in scripts: **Happy Path** (`happy_path`), **Barge-In Interrupt** (`barge_in`), **Reconnect Recovery** (`reconnect_recovery`), and **Concurrent Calls** (`concurrent_calls`).
3. Open a second local browser tab to confirm shared state, or refresh mid-run to verify snapshot restoration.

---

## Chat With Levi

A separate page where you type to Levi and he answers with scripted replies, or with a small model that runs in the browser. It needs `uv` and does not use the Booth server.

```sh
cd frontend
npm ci
npm run dev:chat
```

Open **http://127.0.0.1:5173/chat.html**. This starts the chat service (`levi/chat.py`) on port `8090` along with Vite, so stop `npm run dev` first. The page is in `web/src/chat/`. **Use AI model** needs WebGPU and downloads about 400 MB the first time.

---

## 2. Live Mode Setup (Connected to FastAPI `/state`)

1. Start the Levi FastAPI backend from the repository root with a dedicated 32+ character `STATE_TOKEN` (keep all secrets out of Git):

   ```sh
   # In the repo root .env (or shell env), set STATE_TOKEN=<32+ random chars>
   uv run uvicorn levi.server:create_app --factory --host 127.0.0.1 --port 8080 --workers 1 --ws websockets-sansio
   ```

2. Create a private `frontend/.env` from [.env.example](./.env.example):

   ```dotenv
   BOOTH_MODE=live
   PORT=3001
   STATE_WS_URL=ws://127.0.0.1:8080/state
   STATE_TOKEN=<same 32+ char token configured on FastAPI>
   ```

3. Start the BFF and Vite UI:

   ```sh
   cd frontend
   npm run dev
   ```

4. Open **http://127.0.0.1:5173**. Demo controls are automatically hidden and disabled in Live mode (`403 MODE_DISABLED`), and Live mode never falls back to simulated data if FastAPI drops.

---

## 3. Configuration Reference (`frontend/.env`)

Both the source and compiled server read this file. Shell settings take precedence. Restart the server after editing the file.

The studio monitor, recent calls and timeline show **Signed off**, **Hangup**, **Timed out** or **Relay error** for an ended call. Older feeds and unknown reasons show **Call ended**. Run *Remembered Follow-Up* to see a hangup followed by a sign-off.

Read by `@levi/server` only. Unknown `BOOTH_MODE` values are rejected at startup.

| Variable | Default | Description |
| :--- | :--- | :--- |
| `BOOTH_MODE` | `demo` | `demo` or `live`. Modes are mutually exclusive. |
| `PORT` | `3001` | Local BFF port on `127.0.0.1`. Vite proxies `/api` and `/events` to `:3001`. |
| `STATE_WS_URL` | `ws://127.0.0.1:8080/state` | Required in `live` mode. Plain `ws://` is allowed on loopback only; remote upstreams must use `wss://`. |
| `STATE_TOKEN` | *(empty)* | Required in `live` mode (`>= 32` chars). Must match FastAPI's `STATE_TOKEN`. Never expose to the browser. |

---

## 4. Resync & Missed-Update Detection in Live Mode

FastAPI's `/state` fan-out uses a bounded 32-message queue per observer and includes a monotonic `seq` on `snapshot` and each `agent.state` frame:

- When the BFF detects a sequence gap (`seq > lastSeq + 1`), it logs the missed update count, closes the stale upstream socket immediately (ignoring any late frames from it), and schedules a reconnect to fetch a fresh authoritative `snapshot`. Note that each fresh snapshot resets the reconnect backoff counter (`attempt`) to `0`, so a chronically slow dashboard will reconnect at the shortest backoff delay on repeated gaps.
- You can also click **Resync** in Live mode (calls `POST /api/resync`) at any time to force the BFF to close and reopen its upstream `/state` WebSocket and wait for a fresh `snapshot`.
- Reopening browser SSE alone only replays the BFF's cached state; use **Resync** when you want a fresh snapshot from FastAPI.
- `POST /api/resync` is rate-limited (returns `429 RATE_LIMITED` on rapid bursts).

---

## 5. Known Limits & Timing Rules

- **Anonymous status only:** Per [docs/architecture.md](../docs/architecture.md#frontend-contract), `/state` intentionally omits caller phone numbers, names, transcripts, tickets, and Twilio SIDs. The UI keys calls by their random per-call ID and displays a short alias (`CALL-XXXXXX`).
- **Relay sent vs. Speaking:** `sent` (`Relay sent`) pulses once when text is handed to ConversationRelay. `speaking` (`Speaking`) animates only while ConversationRelay actively reports `agentSpeaking=true`, stopping on `agentSpeaking=false` or `interrupt` (`listening`). Duration is never guessed from text length.
- **12-second disconnect estimate:** When a newly observed delta transitions a call to `disconnected`, the UI displays a local 12-second countdown matching FastAPI's reconnect window. Calls already `disconnected` in an initial snapshot (or past the 12s estimate) display **Awaiting update**. The frontend never terminates a call locally.
- **Bounded memory:** The BFF retains at most 5 distinct recently ended calls and 100 timeline entries in memory.
- **Deferred to v2:** Consented transcript snippets, song-generation status, latency telemetry, public hosting, and multi-operator access are outside this milestone.

---

## 6. Verification Commands

Run inside `frontend/` (with `uv` available at the repo root for `test:loopback`):

```sh
npm ci
npm run typecheck
npm test
npm run build
npm run test:loopback
```

`npm test` checks that two dashboard tabs receive the scenario start and reset snapshots in order, both end empty and no canceled event arrives afterward.

`npm run test:loopback` launches an isolated temporary FastAPI worker and the compiled Node BFF in Live mode, then executes signed `/voice`, `/ws`, and `/voice/after` requests (two-call `CHECK_IN` → `FOLLOW_UP` flow, barge-in `interrupt`, relay `reconnect`, caller separation, `403`/`1008` negative auth checks, `/api/resync`, and a zero-secret/zero-PII SSE audit).

---

## 7. Troubleshooting

- **`frontend/server/dist/index.js not found` during `npm run test:loopback`:** Run `npm run build` inside `frontend/` first so the compiled BFF artifact exists.
- **`Source: Auth error` (`auth_error`) in Live mode:** `STATE_TOKEN` in `frontend/.env` does not match FastAPI's `STATE_TOKEN`, or FastAPI has `STATE_TOKEN` unset (which disables `/state`). The BFF intentionally stops automatic retries on `401`/`403`; fix the token and click **Resync** or restart the BFF.
- **`403 INVALID_HOST` or `403 INVALID_ORIGIN`:** Always open the UI via `http://127.0.0.1:5173` (or `http://localhost:5173`). Do not expose the BFF or Vite through a public tunnel or bind to `0.0.0.0`.
- **Port `5173` already in use:** Vite runs with `strictPort: true` to match the BFF origin allowlist. Stop the conflicting local process before running `npm run dev`.
