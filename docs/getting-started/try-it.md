# Try Levi in five minutes

Can Levi remember an audition, celebrate the result and then forget it? Try the three calls below in one terminal. The simulator uses scripted replies and fictional callers. You need no phone, account or API key.

## Play the open mic

Run the [simulator](#run-it-yourself) and type **Start the show**. The microphone cuts out. Help Levi hold the room or take the show into the street. The simulator takes typed input. On a configured phone line, speak the same choices.

| Try | Listen for |
| --- | --- |
| Outside | Levi asks who should film. |
| Who’s Sara? | Levi explains who she is. You can still choose. |
| Give Jay the camera | A photo with Levi’s old badge, followed by a save question. |
| Go back, then choose Sara in a separate turn | A different outcome, this time with Dad in the crowd. |
| Yes, then `/call` | News about the video. Ask “What happened next?” for the rest. |

Try **inside** on another run for two more endings. **Repeat** repeats the choice, **just talk** exits the scene and **start over** resets it. A new ending replaces the previous one only after separate consent. **Forget the show** clears the ending and leaves the personal follow-up intact.

## Watch the demo

<script setup>
import { withBase } from 'vitepress'
</script>

<video controls playsinline preload="metadata" style="width:100%;height:auto" aria-label="Silent replay of Levi's scripted text conversation. A text walkthrough follows." :src="withBase('/levi-demo.webm')"></video>

The silent replay shows an earlier simulator greeting. It omits telephone audio and live model generation.

## Run it yourself

With Git and [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, run these commands in PowerShell or a Unix terminal. If you already have the repository, start at the third line in its root.

```sh
git clone https://github.com/4onv/TwilioVoiceAI.git
cd TwilioVoiceAI
uv sync --locked
uv run python -m levi.sim --caller rehearsal --db :memory:
```

The default simulator uses a script. Try “What are you working on?”, “Yeah!” and “Tell me more.” Listen for the missing bridge, the coding job and the reason Levi changed careers. Ask “Who's Blue?” to change subjects. For optional live phrasing, follow the [model check](first-call.md#_5-test-live-phrasing-separately) before adding `--live`. That sends dialogue to Gemini and may use credit.

Wait for the virtual singer’s greeting. Type each line separately in the same session.

| Call | Enter | Expected reply |
| --- | --- | --- |
| 1 | `Call me Avery. My audition is tomorrow.` | A question asking permission to save your name and topic. |
| 1 | `Yes, please.` | A promise to ask next time. |
| 2 | `/call` | “Hey, Avery, Levi here. How did your audition go?” |
| 2 | `I got the part!` | A celebration and a question about who heard first. |
| 2 | `Forget me.` | Confirmation that Levi cleared the note. |
| 3 | `/call` | A fresh introduction without the name or audition. |
| 3 | `/quit` | The simulator closes and discards this temporary database. |

**Try a refusal.** Run the last command again. Say “Call me Jo. My exam is tomorrow.” Then say “No thanks” and type `/call`. Levi should introduce himself without mentioning Jo or the exam.

**If redial starts fresh too early**, keep the same terminal open and give permission immediately after the question. Restarting the program clears the in-memory database. With Make installed, `make sim` uses a persistent local file instead.

See [current capabilities](../api/index.md#built-today-vs-target), [the local dashboard](../guides/frontend.md) or [the separate phone test](first-call.md).
