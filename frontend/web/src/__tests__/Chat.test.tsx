// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ChatPage } from "../chat/ChatPage";

class Socket {
  static last: Socket;
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  onclose?: () => void;
  sent: unknown[] = [];
  close = vi.fn();
  constructor(readonly url: string) { Socket.last = this; }
  send(data: string) { this.sent.push(JSON.parse(data)); }
}

function answer(text: string, ended = false) {
  act(() => Socket.last.onmessage?.({ data: JSON.stringify({ text, ended }) }));
}

function start(greeting = "Hey, Levi here.") {
  act(() => Socket.last.onopen?.());
  answer(greeting);
}

beforeEach(() => {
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
  expect(Socket.last.sent[1]).toEqual({ text: "Who's Blue?" });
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
