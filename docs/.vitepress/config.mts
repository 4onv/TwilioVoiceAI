import { withMermaid } from "vitepress-plugin-mermaid";
import { handbook, slugify } from "./markdown";

export default withMermaid({
  lang: "en",
  title: "Levi — The Late-Night Line",
  description:
    "Architecture, persona, and operating handbook for a Voice-First NPC (Twilio Voice AI Hackathon, Track 2)",
  cleanUrls: true,
  lastUpdated: true,
  // Project Pages serve under /<repo>/; the docs workflow sets DOCS_BASE for
  // the published build. Local dev (unset) stays at "/".
  base: process.env.DOCS_BASE || "/",
  // Draft persona kit and the old MkDocs copy; not part of this site.
  srcExclude: ["proposed_architecture/**"],
  // Keep the dev server on this machine only: the Vite version VitePress uses
  // has a critical flaw when exposed to the network (GHSA-p4f5-76q4-ffq7).
  // An explicit IPv4 address also keeps http://127.0.0.1:5173 working where
  // Node would otherwise bind "localhost" to IPv6 only.
  vite: {
    server: { host: "127.0.0.1" },
    // Pre-bundle Mermaid with all its CommonJS dependencies. Without this the
    // dev server shows a blank page (the plugin's own list misses fastdom).
    optimizeDeps: { include: ["mermaid"] },
  },

  themeConfig: {
    nav: [
      { text: "Home", link: "/" },
      { text: "The Brief", link: "/brief" },
      { text: "Start Here", link: "/getting-started/try-it" },
      { text: "Existing API", link: "/api/" },
      { text: "Architecture", link: "/architecture/overview" },
      { text: "Plan", link: "/plan/milestones" },
    ],

    sidebar: [
      { text: "Home", link: "/" },
      { text: "The Brief", link: "/brief" },
      {
        text: "Start Here",
        items: [
          { text: "Try Levi in five minutes", link: "/getting-started/try-it" },
          { text: "Run it locally", link: "/getting-started/local-dev" },
          { text: "First phone call", link: "/getting-started/first-call" },
        ],
      },
      {
        text: "Engineering guides",
        items: [
          { text: "Backend development", link: "/guides/backend" },
          { text: "Testing and regressions", link: "/guides/testing" },
          { text: "Deployment and rollback", link: "/guides/deployment" },
          { text: "Frontend integration", link: "/guides/frontend" },
          { text: "Performance and call results", link: "/guides/performance" },
        ],
      },
      {
        text: "Existing API",
        link: "/api/",
        collapsed: false,
        items: [
          { text: "HTTP endpoints", link: "/api/http" },
          { text: "WebSocket protocol", link: "/api/websocket" },
          { text: "Configuration reference", link: "/api/config" },
          { text: "Modules & CLI", link: "/api/modules" },
          { text: "Call lifecycle", link: "/architecture" },
        ],
      },
      {
        text: "The Character",
        items: [
          { text: "Core proposition", link: "/concept/proposition" },
          { text: "Character bible — Levi", link: "/concept/character-bible" },
          { text: "Persona Kit (plug-and-play)", link: "/concept/persona-kit" },
          { text: "Staying fresh call after call", link: "/concept/variety" },
          { text: "The music easter egg", link: "/concept/music-easter-egg" },
        ],
      },
      {
        text: "Architecture",
        items: [
          { text: "System overview", link: "/architecture/overview" },
          { text: "A live call, step by step", link: "/architecture/live-call" },
          { text: "Conversation state machine", link: "/architecture/state-machine" },
          { text: "Memory", link: "/architecture/memory" },
          { text: "Local dev topology", link: "/architecture/local-topology" },
        ],
      },
      {
        text: "Components",
        link: "/components/",
        collapsed: true,
        items: [
          { text: "Voice entry & webhook", link: "/components/voice-entry" },
          { text: "Conversation Relay session", link: "/components/conversation-relay" },
          { text: "Session gateway", link: "/components/session-gateway" },
          { text: "Conversation director", link: "/components/director" },
          { text: "Character core", link: "/components/character-core" },
          { text: "Phrasing LLM adapter", link: "/components/phrasing-llm" },
          { text: "Variety engine", link: "/components/variety-engine" },
          { text: "Storyline clock", link: "/components/storyline-clock" },
          { text: "Caller memory", link: "/components/caller-memory" },
          { text: "Boundary guard", link: "/components/boundary-guard" },
          { text: "Hook writer", link: "/components/hook-writer" },
          { text: "Music engine (optional)", link: "/components/music-engine" },
          { text: "Audio store", link: "/components/audio-store" },
          { text: "Event log & transcripts", link: "/components/event-log" },
          { text: "Simulation harness", link: "/components/sim-harness" },
          { text: "Cost guard & kill switch", link: "/components/cost-guard" },
          { text: "Browser call page", link: "/components/browser-call-page" },
          { text: "Config & secrets", link: "/components/config-secrets" },
        ],
      },
      {
        text: "Decisions (ADRs)",
        link: "/adr/",
        collapsed: true,
        items: [
          { text: "ADR template", link: "/adr/000-template" },
          { text: "001 Conversation Relay vs Agent Connect", link: "/adr/001-voice-stack" },
          { text: "002 Memory approach", link: "/adr/002-memory" },
          { text: "003 LLM provider & model ladder", link: "/adr/003-llm-ladder" },
          { text: "004 State & data schema", link: "/adr/004-state-schema" },
          { text: "005 Hosting & tunneling", link: "/adr/005-hosting" },
          { text: "006 Music tiers & budget profiles", link: "/adr/006-music-tiers" },
          { text: "007 Self-aware virtual artist & vibe dial", link: "/adr/007-identity-and-vibe" },
        ],
      },
      {
        text: "Robustness",
        items: [{ text: "Failure & recovery runbook", link: "/robustness/runbook" }],
      },
      {
        text: "Feedback Loop",
        items: [
          { text: "The loop", link: "/feedback/loop" },
          { text: "Adversarial regression suite", link: "/feedback/regression-suite" },
        ],
      },
      {
        text: "Team",
        items: [
          { text: "Four lanes", link: "/team/lanes" },
          { text: "Decision protocol", link: "/team/decision-protocol" },
          { text: "Rituals", link: "/team/rituals" },
          { text: "Glossary", link: "/team/glossary" },
        ],
      },
      { text: "Cost", link: "/cost/model" },
      { text: "Plan", link: "/plan/milestones" },
    ],

    search: { provider: "local" },
    outline: { level: [2, 3], deep: true },
    docFooter: { prev: "Previous", next: "Next" },
    darkModeSwitchLabel: "Appearance",
    sidebarMenuLabel: "Menu",
    returnToTopLabel: "Back to top",
  },

  markdown: {
    anchor: { slugify },
    config: handbook,
  },

  mermaid: {},
});
