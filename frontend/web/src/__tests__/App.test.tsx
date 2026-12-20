// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  ACTIVE_CALL_SNAPSHOT, EMPTY_DEMO_SNAPSHOT, DISCONNECTED_INITIAL_SNAPSHOT,
  SKIPPED_SCENE_SNAPSHOT, DISCONNECTED_DELTA_EVENT, ENDED_DELTA_EVENT, RESUMED_DELTA_EVENT,
  SOURCE_RECONNECTING_EVENT, RECENT_ENDED_SNAPSHOT, UNKNOWN_ID_ENDED_EVENT,
} from "@levi/shared/fixtures";
import {
  AGENT_STATES, DEMO_SCENARIOS, DEMO_SCENARIO_META, SCENES, STATE_LABELS,
  type BoothSseEvent,
} from "@levi/shared/protocol";
import { App } from "../App";

class Stream extends EventTarget {
  static last: Stream;
  onerror?: () => void;
  close = vi.fn();
  constructor(readonly url: string) {
    super();
    Stream.last = this;
  }
}

it("shows the reason on the monitor, in recent calls and in the timeline", () => {
  render(<App />);
  send(EMPTY_DEMO_SNAPSHOT);
  send({ ...ENDED_DELTA_EVENT, reason: "relay_error" });
  expect(screen.getAllByText("Relay error")).toHaveLength(3);
});

function send(event: BoothSseEvent) {
  act(() => {
    Stream.last.dispatchEvent(new MessageEvent(event.type, { data: JSON.stringify(event) }));
  });
}

const studio = () => within(screen.getByRole("region", { name: "Studio monitor" }));
const post = vi.fn();

beforeEach(() => {
  vi.stubGlobal("EventSource", Stream);
  vi.stubGlobal("fetch", post.mockReset());
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("runs each demo by keyboard and resets through the BFF", async () => {
  render(<App />);
  const user = userEvent.setup();
  send(EMPTY_DEMO_SNAPSHOT);
  expect(Stream.last.url).toBe("/events");
  expect(screen.queryByText("Resync")).toBeNull();
  for (const name of DEMO_SCENARIOS) {
    post.mockResolvedValueOnce(Response.json({ ok: true, scenario: name }));
    const button = screen.getByRole("button", { name: DEMO_SCENARIO_META[name].title });
    button.focus();
    await user.keyboard("{Enter}");
    expect(button).toHaveAttribute("aria-pressed", "true");
    await user.click(screen.getByText("Run scenario"));
    expect(post).toHaveBeenLastCalledWith("/api/demo/scenario/" + name, expect.objectContaining({ method: "POST" }));
  }
  post.mockResolvedValueOnce(Response.json({ ok: true }));
  await user.click(screen.getByRole("button", { name: "Reset demo" }));
  expect(post).toHaveBeenLastCalledWith("/api/demo/reset", expect.anything());
  expect(screen.queryByRole("alert")).toBeNull();
});

it("distinguishes source loss from stream loss and exposes only resync in Live", async () => {
  render(<App />);
  send(ACTIVE_CALL_SNAPSHOT);
  send(SOURCE_RECONNECTING_EVENT);
  expect(screen.getByText("connected")).toBeVisible();
  expect(screen.getByText("reconnecting")).toBeVisible();
  expect(screen.getByText(/Showing last known data/)).toBeVisible();
  expect(screen.queryByText("Run scenario")).toBeNull();
  post.mockResolvedValueOnce(new Response("private server detail", { status: 429 }));
  fireEvent.click(screen.getByText("Resync"));
  expect(post).toHaveBeenCalledWith("/api/resync", expect.anything());
  expect(await screen.findByRole("alert")).toHaveTextContent("Please wait");
  expect(document.body.textContent).not.toContain("private server detail");
});

it("selects concurrent calls, filters the timeline and replaces missing calls on a snapshot", () => {
  render(<App />);
  send(ACTIVE_CALL_SNAPSHOT);
  expect(studio().getByText("Relay sent")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: /CALL-9A1C42/ }));
  expect(studio().getByText("Thinking")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "All calls" }));
  expect(screen.getByRole("button", { name: "Selected call" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getAllByRole("row")).toHaveLength(2);
  send(SKIPPED_SCENE_SNAPSHOT);
  expect(screen.queryByText(/9A1C42/)).toBeNull();
  expect(studio().getByText("Listening")).toBeVisible();
  expect(document.querySelector('[aria-current="step"]')).toHaveTextContent("HANG");
  send(EMPTY_DEMO_SNAPSHOT);
  expect(screen.getByText("No active calls")).toBeVisible();
  expect(screen.getByText("No recent calls")).toBeVisible();
});

it("estimates only new disconnects, cancels on resume and never ends a call locally", () => {
  vi.useFakeTimers();
  render(<App />);
  send(DISCONNECTED_INITIAL_SNAPSHOT);
  expect(studio().getByText("Awaiting update")).toBeVisible();
  send(ACTIVE_CALL_SNAPSHOT);
  send(DISCONNECTED_DELTA_EVENT);
  expect(studio().getByText("Est. 12s remaining")).toBeVisible();
  act(() => vi.advanceTimersByTime(3000));
  expect(studio().getByText("Est. 9s remaining")).toBeVisible();
  send(RESUMED_DELTA_EVENT);
  expect(studio().getByText("Reconnected")).toBeVisible();
  expect(vi.getTimerCount()).toBe(0);
  send(DISCONNECTED_DELTA_EVENT);
  act(() => vi.advanceTimersByTime(13000));
  expect(studio().getByText("Awaiting update")).toBeVisible();
  send(ENDED_DELTA_EVENT);
  expect(studio().getByText("Thinking")).toBeVisible();
  expect(screen.getByRole("button", { name: /CALL-6FD276/ })).toHaveTextContent("Call ended");
});

it("supports every scene and state, including END before ended", () => {
  render(<App />);
  send(EMPTY_DEMO_SNAPSHOT);
  for (const [i, state] of AGENT_STATES.entries()) {
    const scene = SCENES[i] ?? "END";
    send({ ...ENDED_DELTA_EVENT, scene, state });
    expect(studio().getByText(STATE_LABELS[state])).toBeVisible();
    expect(document.querySelector('[aria-current="step"]')).toHaveTextContent(scene.replace("_", " "));
    if (state !== "ended") expect(screen.getByText("No recent calls")).toBeVisible();
  }
  send(RECENT_ENDED_SNAPSHOT);
  send(UNKNOWN_ID_ENDED_EVENT);
  send(UNKNOWN_ID_ENDED_EVENT);
  expect(screen.getByText("No active calls")).toBeVisible();
  expect(screen.getAllByRole("button", { name: /CALL-/ })).toHaveLength(3);
});

it("recovers after service downtime and closes the stream on unmount", () => {
  vi.useFakeTimers();
  const view = render(<App />);
  const first = Stream.last;
  act(() => first.onerror?.());
  expect(screen.getByText(/Stream unavailable/)).toBeVisible();
  expect(first.close).toHaveBeenCalledOnce();
  act(() => vi.advanceTimersByTime(3000));
  expect(Stream.last).not.toBe(first);
  send(EMPTY_DEMO_SNAPSHOT);
  expect(studio().getByText("Standby")).toBeVisible();
  act(() => first.dispatchEvent(new MessageEvent("snapshot", { data: JSON.stringify(ACTIVE_CALL_SNAPSHOT) })));
  expect(studio().getByText("Standby")).toBeVisible();
  view.unmount();
  expect(Stream.last.close).toHaveBeenCalledOnce();
  expect(vi.getTimerCount()).toBe(0);
});
