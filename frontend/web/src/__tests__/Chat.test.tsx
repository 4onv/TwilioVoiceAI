// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ChatPage } from "../chat/ChatPage";

class Socket {
  static OPEN = 1;
  readyState = 1;
  static last: Socket;
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  onclose?: () => void;
  sent: unknown[] = [];
  close = vi.fn();
  constructor(readonly url: string) { Socket.last = this; }
  send(data: string) { this.sent.push(JSON.parse(data)); }
}

function receive(frame: object) {
  act(() => Socket.last.onmessage?.({ data: JSON.stringify(frame) }));
}

function answer(text: string, ended = false, source = "script") {
  receive({ text, ended, source });
}

function start(greeting = "Hey, Levi here.") {
  act(() => Socket.last.onopen?.());
  answer(greeting);
}

class ModelWorker {
  static last?: ModelWorker;
  onmessage?: (event: { data: unknown }) => void;
  onerror?: () => void;
  posted: unknown[] = [];
  terminate = vi.fn();
  constructor() { ModelWorker.last = this; }
  postMessage(data: unknown) { this.posted.push(data); }
}

function fromModel(data: unknown) {
  act(() => ModelWorker.last!.onmessage?.({ data }));
}

const character = { character: "You are Levi.", examples: [], notes: [] };

async function loadModel() {
  await userEvent.click(screen.getByRole("button", { name: "Use AI model" }));
  await vi.waitFor(() => expect(ModelWorker.last!.posted).toEqual([{ load: character }]));
}

const stored = new Map<string, string>();

beforeEach(() => {
  stored.clear();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => stored.set(key, value),
    removeItem: (key: string) => stored.delete(key),
  });
  ModelWorker.last = undefined;
  vi.stubGlobal("Worker", ModelWorker);
  vi.stubGlobal("fetch", vi.fn(async () => Response.json(character)));
  sessionStorage.clear();
  vi.stubGlobal("WebSocket", Socket);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("sends a message with Enter and shows the reply", async () => {
  render(<ChatPage />);
  expect(screen.getByRole("status")).toHaveTextContent("Calling Levi");
  start();
  const user = userEvent.setup();
  const box = screen.getByRole("textbox", { name: "Message" });
  expect(box).toHaveFocus();
  await user.type(box, "Who's Blue?{Enter}");
  expect(Socket.last.url).toMatch(/\/talk$/);
  expect(Socket.last.sent[1]).toEqual({ text: "Who's Blue?", model: false });
  expect(box).toHaveValue("");
  expect(screen.getByText("Levi is thinking…")).toBeVisible();
  answer("Blue's my husky.");
  expect(screen.getByText("Blue's my husky.")).toBeVisible();
  expect(screen.queryByText("Levi is thinking…")).toBeNull();
});

it("keeps the cursor in the message box after clicking Send", async () => {
  render(<ChatPage />);
  start();
  const box = screen.getByRole("textbox", { name: "Message" });
  await userEvent.type(box, "Hello");
  await userEvent.click(screen.getByRole("button", { name: "Send" }));
  expect(box).toHaveFocus();
});

it("closes the connection on a reply it cannot read", () => {
  render(<ChatPage />);
  start();
  act(() => Socket.last.onmessage?.({ data: "oops" }));
  expect(Socket.last.close).toHaveBeenCalled();
});

it("does not send blank text or a second message before the reply", async () => {
  render(<ChatPage />);
  start();
  const user = userEvent.setup();
  const box = screen.getByRole("textbox", { name: "Message" });
  await user.type(box, "   {Enter}");
  expect(Socket.last.sent).toHaveLength(1);
  await user.type(box, "One{Enter}");
  await user.type(box, "Two{Enter}");
  expect(Socket.last.sent).toHaveLength(2);
  expect(box).toHaveValue("Two");
});

it("calls again as the same caller and keeps the earlier messages", async () => {
  render(<ChatPage />);
  start();
  answer("Bye for now.", true);
  act(() => Socket.last.onclose?.());
  expect(screen.getByRole("alert")).toHaveTextContent("Levi ended the call");
  const first = Socket.last;
  await userEvent.click(screen.getByRole("button", { name: "Call again" }));
  expect(Socket.last).not.toBe(first);
  start("Welcome back.");
  expect(Socket.last.sent[0]).toEqual(first.sent[0]);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("Bye for now.")).toBeVisible();
  expect(screen.getByText("New call")).toBeVisible();
  expect(screen.getByText("Welcome back.")).toBeVisible();
});

it("says when the connection drops and ignores the old socket after a new call", async () => {
  render(<ChatPage />);
  start();
  act(() => Socket.last.onclose?.());
  expect(screen.getByRole("alert")).toHaveTextContent("connection dropped");
  expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  const old = Socket.last;
  await userEvent.click(screen.getByRole("button", { name: "Call again" }));
  act(() => old.onclose?.());
  expect(screen.queryByRole("alert")).toBeNull();
  act(() => Socket.last.onclose?.());
  await userEvent.click(screen.getByRole("button", { name: "Call again" }));
  expect(screen.queryByText("New call")).toBeNull();
  start("Hey again.");
  expect(screen.getAllByText("New call")).toHaveLength(1);
  expect(screen.getByRole("status")).toHaveTextContent("On the line");
});

it("answers with the model once it has loaded", async () => {
  render(<ChatPage />);
  start();
  await loadModel();
  const bar = screen.getByRole("progressbar");
  expect(bar).not.toHaveAttribute("value");
  fromModel({ progress: 0.4, megabytes: [160, 401] });
  expect(screen.getByText(/160 of 401 MB/)).toBeVisible();
  expect(bar).toHaveValue(0.4);
  fromModel({ ready: true });
  expect(screen.getByText(/using an AI model/)).toBeVisible();

  await userEvent.type(screen.getByRole("textbox"), "I love pizza{Enter}");
  expect(Socket.last.sent.at(-1)).toEqual({ text: "I love pizza", model: true });
  const ask = { id: 1, caller: "I love pizza", said: "Hey?", before: "", detailed: false };
  receive({ ask });
  expect(ModelWorker.last!.posted.at(-1)).toEqual({ ask });
  expect(screen.getByText("Levi is thinking…")).toBeVisible();
  fromModel({ id: 1, draft: { draft: "Pizza first!", spare: "I cook." } });
  await vi.waitFor(() =>
    expect(Socket.last.sent.at(-1)).toEqual({ id: 1, draft: "Pizza first!", spare: "I cook." }));
  answer("Pizza first!", false, "model");
  expect(screen.getByText("Levi · AI model")).toBeVisible();
});

it("goes back to the script when the model fails during a reply", async () => {
  render(<ChatPage />);
  start();
  await loadModel();
  fromModel({ ready: true });
  await userEvent.type(screen.getByRole("textbox"), "I love pizza{Enter}");
  receive({ ask: { id: 1, caller: "I love pizza", said: "", before: "", detailed: false } });
  fromModel({ failed: "The model stopped." });
  await vi.waitFor(() => expect(Socket.last.sent.at(-1)).toEqual({ id: 1, draft: null, spare: "" }));
  answer("Where does it start?");
  expect(screen.getByRole("alert")).toHaveTextContent("The model stopped.");
  await userEvent.type(screen.getByRole("textbox"), "Hi{Enter}");
  expect(Socket.last.sent.at(-1)).toEqual({ text: "Hi", model: false });
});

it("says when Levi's notes cannot be loaded", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 502 })));
  render(<ChatPage />);
  start();
  await userEvent.click(screen.getByRole("button", { name: "Use AI model" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("character notes");
  expect(ModelWorker.last!.terminate).toHaveBeenCalled();
});

it("remembers the choice until the model is turned off", async () => {
  const page = render(<ChatPage />);
  await loadModel();
  fromModel({ ready: true });
  page.unmount();
  expect(ModelWorker.last!.terminate).toHaveBeenCalled();
  ModelWorker.last = undefined;
  render(<ChatPage />);
  expect(screen.getByRole("progressbar")).toBeVisible();
  await vi.waitFor(() => expect(ModelWorker.last?.posted).toHaveLength(1));
  fromModel({ ready: true });
  await userEvent.click(screen.getByRole("button", { name: "Use script only" }));
  cleanup();
  ModelWorker.last = undefined;
  render(<ChatPage />);
  expect(ModelWorker.last).toBeUndefined();
});
