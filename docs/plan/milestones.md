# Plan: milestones to Jan 25, 2027

**Why you should care:** six weeks includes the holidays, and Twilio won't fulfil promo codes from **Dec 23 to Jan 4** ([resources](https://twilio.devpost.com/resources)). The plan front-loads anything that needs Twilio and leaves a real buffer before the **Jan 25, 8:00 PM EST** deadline ([Devpost](https://twilio.devpost.com/)).

## Timeline

```mermaid
gantt
  title Levi — Twilio Voice AI Hackathon (Track 2)
  dateFormat YYYY-MM-DD
  axisFormat %b %d
  section M0 Align & spike
  Docs + ADR ratification          :m0a, 2026-12-14, 4d
  Request $25 promo code (by Dec 18!) :crit, m0b, 2026-12-14, 4d
  Spikes S0–S3                      :m0c, 2026-12-15, 6d
  Budget profile vote               :milestone, 2026-12-20, 0d
  section M1 Skeleton (holiday-light)
  Gateway + director + fake LLM     :m1a, 2026-12-21, 7d
  Kit v1 complete + schemas         :m1b, 2026-12-21, 7d
  Sim harness + first transcripts   :m1c, 2026-12-21, 7d
  section M2 Remembers & sings
  Memory + returning caller         :m2a, 2026-12-28, 7d
  Variety + storyline + guard v1    :m2b, 2026-12-28, 7d
  Hook writer (T1) + replay         :m2c, 2026-12-28, 7d
  Hosting spike S4                  :m2d, 2026-12-30, 4d
  section M3 Prove it
  Full adversarial suite            :m3a, 2027-01-04, 6d
  Runbook handlers F1–F19           :m3b, 2027-01-04, 6d
  VALIDATION GATE                   :crit, milestone, 2027-01-10, 0d
  section M4 Harden & deploy
  Deploy demo host + monitors       :m4a, 2027-01-11, 5d
  Cost guard + triggers + abuse     :m4b, 2027-01-11, 5d
  T2 track (paid profile only)      :m4c, 2027-01-11, 6d
  Judging-window storyline content  :m4d, 2027-01-11, 6d
  section M5 Ship
  Feature freeze                    :crit, milestone, 2027-01-19, 0d
  Demo model switch + suite on demo :m5a, 2027-01-18, 2d
  Video script                      :m5b, 2027-01-19, 1d
  Recording window                  :crit, m5c, 2027-01-20, 3d
  Edit + write-up + repo polish     :m5d, 2027-01-22, 2d
  SUBMIT (1-day buffer)             :crit, milestone, 2027-01-24, 0d
  section After
  Keep-alive, fixes only            :a1, 2027-01-25, 10d
  Judging on-call rota              :crit, a2, 2027-02-04, 13d
  Cleanup after winners             :a3, 2027-02-19, 2d
```

## Milestones and exit criteria

| Milestone | Dates | Exit criteria (all must be true) |
|---|---|---|
| **M0 Align & spike** | Dec 14–20 | ADR-001/002/004/007 accepted; promo code **requested by Dec 18** (each teammate may request one, which is useful insurance for A3); spikes done: **S0** Python starter call works on our number; **S1** TTS audio-tag singing + `play` of an MP3 heard on a real phone, with the team rating sung quality; **S2** music latency p50/p95 (only if leaning `paid`); **S3** LLM bake-off. Budget profile voted. **Status:** the repo records no outcome for the promo code, the spikes or the vote. Confirm with the team and write the results here. |
| **M1 Skeleton** | Dec 21–27 | `make sim` talks to Levi through the real director with the fake LLM; the kit validates; 10 transcripts run in CI; `/ws` answers a browser call. **Status on Dec 21:** the simulator, director and fake LLM work and 22 scripted scenarios run in CI. The draft kit is not loaded yet and there is no browser call page. |
| **M2 Remembers & sings** | Dec 28–Jan 3 | Returning callers get name + follow-up; hooks are written, sung, saved, and replayed identically; variety windows are enforced; guard v1 passes the J-series; hosting choice made (ADR-005). |
| **M3 Prove it** | Jan 4–10 | All 29 draft transcripts (the [regression suite](../feedback/regression-suite.md)) in CI, once the harness can run them; runbook handlers each have a test; two dogfood sessions done; metrics reported. **Validation gate on Jan 10.** |
| **M4 Harden & deploy** | Jan 11–17 | Demo host live with the fallback URL, monitors, and backups; triggers created and tested; T2 behind caps (paid) or `NoMusic` verified (free); Feb storyline beats reviewed. |
| **M5 Ship** | Jan 18–24 | Freeze Jan 19; the suite passes on the `demo` rung; video < 3 min uploaded publicly to YouTube; repo public with an OSI license visible in the About section; text description and testing instructions (number, browser link, passphrase) complete; **submitted Jan 24**. |

## Validation gate

**Date: Sunday, Jan 10, 2027, at the weekly review.**

Commit to the primary concept (Levi with sung hooks) only if **both** hold:

1. **The adversarial suite survives:** ≥ 90% of the 29 draft transcripts pass on the `demo` LLM rung, **0** boundary or character-break failures, win-condition completion ≥ 95%, and TTFA p95 ≤ 1.5 s on browser calls.
2. **All four teammates genuinely want to keep calling him:** "want to call again next week" = **4/4** at the Jan 9 dogfood.

**If (1) fails only on singing quality or music** → set `PERSONA_MODE=spoken-word` (the declared fallback: same Levi, spoken lyrics). That's one env var, validated by the same suite minus the music assertions. No rewrite.

**If (2) fails** → a 60-minute persona workshop led by Lane A, using the dogfood "worst moments". Re-run the gate on Jan 13. If it still fails, ship the strongest version with the fallback overlay and spend M4 on character depth instead of T2.

## Demo video script skeleton

The rules require < 3 min, a live call, and no copyrighted music ([rules](https://twilio.devpost.com/rules)). The resources page advises showing a live call in the first 10–15 seconds.

| Time | Shot | Purpose (criterion) |
|---|---|---|
| 0:00–0:15 | Phone on speaker, ring, Levi answers with an improvised opener and a `[laughs]` | Live call immediately (Presentation) |
| 0:15–0:50 | A short real conversation; caller tells a small story; Levi mirrors it, then "the catch" with a hummed fragment | Natural turn-taking, voice acting (Design) |
| 0:50–1:15 | The caller interrupts him mid-sentence; he recovers in character. The caller asks "are you an AI?"; he answers honestly as Levi | Interruptions, never breaks character (Tech, Design) |
| 1:15–1:45 | "Sing me something about that" → a 4-line personal hook (or a T2 track in the paid profile) | The memorable moment (Impact, Innovation) |
| 1:45–2:15 | **Second call, days later (dated on screen):** greeted by name, follow-up on the story, "sing my song again" → identical replay | Memory, gets better over time (Track 2) |
| 2:15–2:45 | Architecture diagram: CR ↔ director ↔ persona kit, memory, guard; one line about the regression suite | How Twilio powers it (Tech, Presentation) |
| 2:45–2:58 | The number and the browser link on screen; Levi's sign-off | Call to action |
