import { useEffect, useRef, useState, type FormEvent } from "react";
import { Phone, SendHorizontal } from "lucide-react";
import { useChat, type Status } from "./useChat";

const names = { levi: "Levi", you: "You" };

const labels: Record<Status, string> = {
  connecting: "Calling Levi",
  open: "On the line",
  ended: "Call ended",
  lost: "Disconnected",
};

export function ChatPage() {
  const { lines, status, waiting, say, callAgain } = useChat();
  const [draft, setDraft] = useState("");
  const log = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const ready = status === "open" && !waiting;

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [lines, waiting, status]);

  useEffect(() => {
    if (status === "open") input.current?.focus();
  }, [status]);

  function send(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || !ready) return;
    say(text);
    setDraft("");
    input.current?.focus();
  }

  return <>
    <header className="chat-header">
      <div className="shell bar flex items-center">
        <img src="/booth.svg" alt="" width="34" height="34" />
        <h1>Chat with Levi</h1>
        <span className="call-status" role="status">
          <i className="dot" data-ok={status === "open"} />{labels[status]}
        </span>
        <button className="reset call-again" onClick={callAgain}>
          <Phone size={16} />Call again
        </button>
      </div>
    </header>
    <main className="shell chat">
      <section className="panel chat-panel" aria-label="Conversation">
        <div className="chat-log" ref={log} role="log" tabIndex={0} aria-label="Messages">
          {lines.map((line, i) => line.from === "note"
            ? <p key={i} className="chat-note micro">{line.text}</p>
            : <p key={i} className="bubble" data-from={line.from}>
              <span className="micro">{names[line.from]}</span>{line.text}
            </p>)}
          {waiting && <p className="chat-wait">Levi is thinking…</p>}
        </div>
        {status === "ended" && <p className="chat-notice" role="alert">
          Levi ended the call. Press Call again to talk some more.
        </p>}
        {status === "lost" && <p className="chat-notice" role="alert">
          The connection dropped. Check that the chat service is running, then press Call again.
        </p>}
        <form className="chat-form" onSubmit={send}>
          <input ref={input} value={draft} onChange={event => setDraft(event.target.value)}
            aria-label="Message" placeholder="Say something to Levi" maxLength={600}
            autoComplete="off" />
          <button className="primary" disabled={!ready || !draft.trim()}>
            <SendHorizontal size={16} />Send
          </button>
        </form>
      </section>
      <p className="chat-tip">Levi is virtual. Use made-up names and stories.</p>
    </main>
  </>;
}
