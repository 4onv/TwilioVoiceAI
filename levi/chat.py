"""Local chat service for the browser page. One socket is one call.

Replies are scripted. If the page has its own model loaded, open-ended turns ask the page
for a draft, which must pass the same checks as any other model output.
"""

import re
import unicodedata
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .director import Director, load_kit
from .memory import Memory, caller_key
from .notes import load_character
from .sim import Chat

PAGES = {"http://127.0.0.1:5173", "http://localhost:5173"}
DRAFT_SECONDS = 30


def words(text):
    return re.findall(r"\w+", text.lower())


def echoes(line, caller):
    """True if nearly every word of the line came from the caller."""
    line = words(line)
    heard = set(words(caller))
    return sum(word in heard for word in line) >= 0.8 * len(line)


def tidy(draft, caller):
    """Keep up to two finished sentences. Drop emoji and any echo of the caller."""
    draft = re.sub(r"<think>.*?</think>", "", draft, flags=re.DOTALL)
    draft = "".join(c for c in draft if unicodedata.category(c) not in {"So", "Sk", "Cf", "Mn"})
    draft = re.sub(r"^\s*levi\s*:\s*", "", draft, flags=re.IGNORECASE)
    draft = " ".join(draft.replace('"', "").split())
    lines = [s for s in re.split(r"(?<=[.!?])\s+", draft) if words(s) and s[-1] in ".!?"]
    lines = [line for line in lines if not echoes(line, caller)]
    both = " ".join(lines[:2])
    return both if len(both) <= 260 else lines[0]


class PageModel:
    """Asks the browser page for a draft."""

    def __init__(self, ws):
        self.ws, self.asked = ws, 0

    async def stream(self, direction, history):
        caller = history[-1][1]
        said = next((text for role, text in reversed(history) if role == "model"), "")
        self.asked += 1
        await self.ws.send_json({"ask": {"id": self.asked, "caller": caller, "said": said}})
        # Skip a draft left over from an earlier turn that ran out of time.
        while (answer := await self.ws.receive_json())["id"] != self.asked:
            pass
        yield tidy(answer["draft"], caller)


def create_app():
    @asynccontextmanager
    async def lifespan(app):
        memory = Memory(":memory:")
        app.state.director = Director(memory, load_kit())
        app.state.character = load_character()
        yield
        memory.db.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/character")
    async def character():
        return app.state.character

    @app.websocket("/talk")
    async def talk(ws: WebSocket):
        if ws.headers.get("origin") not in PAGES:
            return await ws.close(code=1008)
        await ws.accept()
        try:
            caller = (await ws.receive_json())["caller"]
            chat = Chat(app.state.director, caller_key("chat", caller), timeout=DRAFT_SECONDS)
            page = PageModel(ws)
            await ws.send_json({"text": chat.dial(), "ended": False, "source": "script"})
            while chat.session.scene != "END":
                turn = await ws.receive_json()
                if "draft" in turn:
                    continue  # It arrived after the time limit, so the script already answered.
                chat.model = page if turn.get("model") is True else None
                out = await chat.say(turn["text"])
                await ws.send_json(
                    {
                        "text": out.text,
                        "ended": chat.session.scene == "END",
                        "source": out.source,
                    }
                )
            await ws.close()
        except WebSocketDisconnect:
            pass
        except (AttributeError, KeyError, TypeError, ValueError):
            await ws.close(code=1008)

    return app
