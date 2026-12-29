# Frontend integration

Use `/state` to show what Levi is doing. Twilio owns `/ws` for the phone conversation. The current feed is read-only and covers **all connected calls**. It cannot start a call, send a prompt or identify which browser belongs to a caller.

## Run The Booth locally

Demo state is shared across tabs. Starting a scenario and pressing Reset each send a new snapshot. After Reset, both tabs should stay empty until another scenario starts. Run `npm test` in `frontend/` to exercise both subscribers.

With Node 22 or later, open a terminal at the repository root. Stop any handbook preview using port 5173.

```sh
cd frontend
npm ci
npm run dev
```

Open [The Booth](http://127.0.0.1:5173). In **Demo**, choose **Remembered Follow-Up** and press **Run scenario**. Watch for a hangup and a second call in Follow Up. The scenario replays synthetic states. Use [the simulator](../getting-started/try-it.md) to check actual dialogue and memory.

**Live** mode subscribes to the Python gateway through a local Node service. Follow the dashboard setup in `frontend/README.md` in the repository to configure the private token. Live refers to the event feed. A synthetic call can also drive that feed.

## Chat with Levi in the browser

The chat page is separate from The Booth and does not use `/state`. Run `npm run dev:chat` in `frontend/` and open `http://127.0.0.1:5173/chat.html`. The page is in `frontend/web/src/chat/`, and the service behind it is `levi/chat.py`. **Use AI model** loads a [small model in the browser](../api/modules.md#the-browser-model). The service accepts local pages only, so don't put it on a public address. See [how to try it](../getting-started/try-it.md#chat-in-the-browser) and [its messages](../api/modules.md#browser-chat).

## Try the Python reader without credentials

```sh
uv sync --locked
uv run python -m examples.benchmark
```

This starts an isolated local gateway. The example connects the reader below, checks an empty snapshot, observes `thinking` then `sent`, reconnects during the call and checks that the call disappears on cleanup. A successful run prints three timing rows. No external account is involved.

## Connect a trusted server

Give the reader the gateway’s `PUBLIC_BASE_URL` and matching `STATE_TOKEN` in its **server environment**. Use an HTTPS origin and a dedicated secret of at least 32 characters. The reader can use the default disabled voice settings on its own host. It needs no Twilio credentials. On the gateway, restart after setting the token.

```sh
uv run python -m examples.state_feed
```

The example prints a list of scene and state pairs on each update. With no connected calls expect `[]`. Run it in a private terminal. The following is the actual source from `examples/state_feed.py`.

<<< ../../examples/state_feed.py

For a persistent service, mark the view unavailable when the socket closes. Retry transient failures with increasing delays capped at 30 seconds. On a refused handshake, check the token and proxy before retrying. The example exits on disconnect so you can also reconnect by running it again.

## Translate events into UI

Use each snapshot to replace the entire map. A new `agent.state` message updates one entry by its random `id`. The gateway supplies a scene such as `CHECK_IN` or `FOLLOW_UP` independently of playback state.

| State | Show | Avoid |
| --- | --- | --- |
| `thinking` | Preparing a reply | Starting a mouth animation |
| `sent` | Reply sent to the relay | Assuming the caller heard it |
| `speaking` | Animate speech while the relay reports playback | Guessing duration from text length |
| `listening` | Stop speech animation and return to idle | Showing an interrupted sentence as complete |
| `disconnected` | Pause and display “Reconnecting” | Removing the call immediately |
| `resumed` | Keep the same card and wait for the next state | Replaying the greeting |
| `ended` | Move to Recent and clear timers. Show Signed off, Hangup, Timed out or Relay error when available. | Inferring a reason when the field is missing |

A relay reconnect has a 12-second window. A dashboard disconnect is separate and can affect every visible call. The gateway drops the oldest queued update when 32 are waiting, and includes a monotonic `seq` on `snapshot` and each `agent.state` frame so consumers can detect drops (`seq > lastSeq + 1`). When The Booth detects a gap, it logs the missed count, closes the old socket immediately (ignoring any late frames from it), and schedules a reconnect for a fresh snapshot. Because each fresh snapshot resets the reconnect backoff counter (`attempt`) to `0`, a chronically slow dashboard will reconnect at the shortest backoff delay on repeated gaps. A client that sends application messages is closed with `1008`.

## Before exposing anything to a browser

The Booth is a private, loopback-only operator view. It can show every connected call. A public browser service still needs to authenticate the viewer and bind that viewer to an authorized call. Keep the shared bearer token, raw snapshot and other callers’ IDs on the server. Never select the first active call or trust a browser-supplied ID as proof of ownership.

Once the server has an authorized binding, forward only the selected scene and state. Test with two simultaneous calls. Ending one must leave the other view untouched. Until that binding exists, use the example only for a private operator display.

See the [WebSocket reference](../api/websocket.md) for JSON frames and the [deployment guide](deployment.md) for routing.
