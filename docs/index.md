---
layout: home
title: Levi — The Late-Night Line

hero:
  name: Levi
  text: The Late-Night Line
  tagline: A virtual pop singer on a phone line. He asks permission to remember your audition, then asks how it went. Built for the Twilio Voice AI Hackathon, Track 2.
  actions:
    - theme: brand
      text: Try it in five minutes
      link: /getting-started/try-it
    - theme: alt
      text: Built today vs target
      link: /api/#built-today-vs-target

features:
  - icon: ▶
    title: Run it
    details: Start the text simulator with no accounts, run locally, or follow the checklist for a first real phone call.
    link: /getting-started/try-it
    linkText: Start here
  - icon: ⚙
    title: Work on the backend
    details: Where each change goes, how to add a topic, and the rules that keep consent and memory safe.
    link: /guides/backend
    linkText: Backend guide
  - icon: ✔
    title: Test and measure
    details: What the 200 tests prove, what only a live call can show, and the local timing results.
    link: /guides/testing
    linkText: Testing guide
  - icon: ⇄
    title: API reference (built)
    details: HTTP routes, the /ws and /state WebSocket frames, environment settings, and the Python modules. This is the code as it runs today.
    link: /api/
    linkText: Existing API
  - icon: ◉
    title: Dashboard
    details: Read the /state feed safely, show call states in a UI, and see what must stay on the server.
    link: /guides/frontend
    linkText: Frontend integration
  - icon: ☎
    title: Go live
    details: Deploy, roll back, and place the first call on the shared number.
    link: /guides/deployment
    linkText: Deployment
  - icon: ♪
    title: The character
    details: Who Levi is, his boundaries, and the persona kit that will hold him as data. Mostly design, with a draft kit.
    link: /concept/character-bible
    linkText: Character bible
  - icon: ◇
    title: Architecture (target)
    details: The planned design. Director, memory, guard, music and the state machine. Read the status line on each page to see what exists.
    link: /architecture/overview
    linkText: System overview
  - icon: ▦
    title: Components (target)
    details: One page per part, each with a status line saying built, partly built or not built.
    link: /components/
    linkText: All components
  - icon: ⚖
    title: Decisions
    details: The ADRs, with an As built note on each. Check here before reopening a debate.
    link: /adr/
    linkText: ADR index
  - icon: ⚠
    title: Robustness and feedback
    details: What happens when a call fails, and how recorded calls drive changes to prompts and lines.
    link: /robustness/runbook
    linkText: Runbook
  - icon: ☑
    title: Plan and team
    details: Milestones to Jan 25, the four lanes, cost model, glossary and rituals.
    link: /plan/milestones
    linkText: Plan
---

## Which pages are true today?

| Section | Describes |
|---|---|
| Start Here, Engineering guides, Existing API | **Built.** Matches the code and tests. |
| Character, Architecture, Components, Decisions, Robustness, Feedback, Cost, Plan, Team | **Target design.** Components and ADRs carry a status or "As built" note. Everything else is intent. |

If a page and the code disagree, the code wins. [Built today vs target](/api/#built-today-vs-target) is the ledger. For the pitch and the planned diagram, see [Why Levi](/about).
