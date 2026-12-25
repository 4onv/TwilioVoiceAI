# Deploy and roll back the voice server

This is a deployment procedure for a supervised test window. GitHub Pages publishes the handbook. The team still needs a separate running Python service for calls. Keep the shared number on its current handler until the checks below pass.

## Run with Docker Compose

**Built.** This works on a laptop or on any host with Docker Compose 2.24 or newer.

```sh
docker compose up --build --detach --wait   # start Levi
curl http://127.0.0.1:8080/health           # voice_enabled is false until you turn it on
docker compose exec levi python -m levi.sim --caller sam --db :memory:   # talk to him in text
docker compose down                         # stop him and keep saved memory
```

No `.env` file is needed to start. Voice stays off and replies are scripted.

To take calls on a host:

1. Copy `.env.example` to `.env` beside `compose.yaml` and make it readable only by you (`chmod 600 .env`). Fill in the [settings below](#settings-for-the-first-release). Skip `DATABASE`: Compose always uses `/data/levi.sqlite`, in the `levi-data` volume.
2. Run `docker compose up --build --detach --wait` after every change to `.env` or the code. `docker compose restart` does **not** read a changed `.env`.
3. Set up [HTTPS and WSS](#route-https-and-wss). The port is open only on the host itself, so a proxy must run on the same host.
4. Run the checks before switching traffic, with `docker compose exec levi` in place of `uv run`:

```sh
docker compose exec levi python -m levi.preflight
docker compose exec levi python -m levi.preflight --public
```

- **Memory:** replacing the container keeps saved profiles. `docker compose down --volumes` deletes all of them.
- **One copy only:** don't use `--scale`. Live calls are kept in one process, and replacing the container drops them.
- **Roll back:** check out the last good commit and run the command in step 2 again. Keep the same `MEMORY_SECRET`.

## Prepare one host without Docker

1. Choose an always-on host with Python 3.11 or newer, uv, a dedicated HTTPS origin and a persistent writable directory. Keep one replica and **one worker**. The admission ticket, call state, observer queues and daily counters live in one process. Two workers can split the webhook and its matching socket.
2. Check out a reviewed commit in a new release directory. Record the commit, previous release path and current number configuration privately. Run `uv sync --locked` and the [regression suite](testing.md) there.
3. Run under a dedicated service account with access to the private database directory. Inject secrets through the host’s private environment. Keep SQLite outside the release directory and the public web root. Check the account can create SQLite journal files there.
4. Use a process supervisor with the release directory as its working directory. Start with the following command on a host where the HTTPS proxy runs on the same machine.

```sh
uv run --locked uvicorn levi.server:create_app --factory --host 127.0.0.1 --port 8080 --workers 1 --ws websockets-sansio --no-access-log
```

### Settings for the first release

| Setting | Value to supply |
| --- | --- |
| `KILL_SWITCH` | Begin with `true`. Change to `false` and restart for the preflight window. |
| `PUBLIC_BASE_URL` | The exact public HTTPS origin without a trailing slash, path or query. |
| `TWILIO_AUTH_TOKEN`, `MEMORY_SECRET` | The owning account’s token and a separate stable random secret of at least 32 characters. A changed memory secret breaks lookup of earlier profiles. |
| `DATABASE` | An absolute persistent path such as `/var/lib/levi/levi.sqlite`. Create its parent directory first. |
| `STATE_TOKEN` | Leave empty unless a trusted [dashboard service](frontend.md) needs access. Use a separate random value of at least 32 characters. |
| `LLM_PROFILE`, `TTS_VOICE` | Start with `fake` and an empty voice override. For `dev` or `demo` set `GEMINI_API_KEY` and `GEMINI_MODEL` too. Both profiles use the live provider. |
| Limits | Defaults allow three simultaneous calls and six calls per caller per server day. Wind-down starts at 240 seconds and sign-off at 300. See [all settings](../api/config.md). |

### Route HTTPS and WSS

For a dedicated host using [Caddy’s reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy), replace the example domain with your configured domain. This example forwards the original paths, including WebSocket upgrades.

```text
voice.example.org {
    reverse_proxy 127.0.0.1:8080
}
```

Keep proxy request bodies, headers and inspection logs private and disable payload capture. Preserve the signature header, form fields and socket upgrade. Avoid rewrites or redirects on `/voice`, `/voice/after` and `/ws`. Ensure the host allows sockets to stay open through the hard cap and sign-off. If only internal operators need `/state`, restrict its network access too.

## Check before switching traffic

1. Verify `GET /health` locally and over HTTPS. Initially expect `status` equal to `ok`, `voice_enabled` false and `profile` equal to `fake`. A healthy process alone says nothing about the Twilio route.
2. Enable voice and restart. From the release directory with the same private configuration, run the two commands below. Only use `--public` against a host you control. It consumes a synthetic slot and counts against the shared anonymous limit.

```sh
uv run python -m levi.preflight
uv run python -m levi.preflight --public
```

3. Stop on `BLOCKED`. For a signature failure compare the exact public origin and owning account. If the webhook succeeds but the socket fails, check upgrades, the process count and ticket timing. For a live model, `uv run python -m levi.preflight --model` adds a separate, potentially billable provider check.
4. Once approved by the number owner, route incoming voice to `POST https://YOUR-HOST/voice`. Run the [two-call rehearsal and deletion check](../getting-started/first-call.md). Log [timing results](performance.md) separately. Restore the original route when the window closes.

## Monitor and recover

Watch `/health` and the `source`, `first_model_ms` and `dispatch_ms` log values. Symptoms and fixes: [runbook](../robustness/runbook.md#built-today-symptom-to-fix).

## Roll back

1. Restore the number’s previous handler and method to stop new calls to this release. Let existing calls finish, including the callback. Restarting drops every live session. For an emergency shutdown set `KILL_SWITCH=true` and restart immediately.
2. Return the supervisor to the last known good release and its locked dependencies. Keep the current database and matching memory secret if the schema is compatible. If incompatible, leave traffic off while reconciling the data. An old database copy can restore deleted profiles.
3. Restart, verify health and repeat preflight before re-routing. Confirm a fresh save, redial and deletion with the owner. Record only the revision, symptom, recovery action and result.
