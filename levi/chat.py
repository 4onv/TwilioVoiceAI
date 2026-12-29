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
from .voice import allowed

PAGES = {"http://127.0.0.1:5173", "http://localhost:5173"}
DRAFT_SECONDS = 30
BRIEF = {"sentences": 2, "length": 260}
ROOMY = {"sentences": 4, "length": 520}
DETAILED = re.compile(
    r"\b(?:in detail|details|everything|explain|describe|walk me through|whole story|full story"
    r"|long answer|tell me all)\b"
)


def words(text):
    return re.findall(r"\w+", text.lower())


def echoes(line, caller):
    """True if nearly every word of the line came from the caller."""
    line = words(line)
    heard = set(words(caller))
    return sum(word in heard for word in line) >= 0.8 * len(line)


def room(text):
    """A long or detailed question gets a longer answer. Phone calls always stay brief."""
    return ROOMY if len(words(text)) >= 18 or DETAILED.search(text.lower()) else BRIEF


def tidy(draft, caller, sentences=2, length=260):
    """Keep the finished sentences that fit. Drop emoji and any echo of the caller."""
    draft = re.sub(r"<think>.*?</think>", "", draft, flags=re.DOTALL)
    draft = "".join(c for c in draft if unicodedata.category(c) not in {"So", "Sk", "Cf", "Mn"})
    draft = re.sub(r"^\s*levi\s*:\s*", "", draft, flags=re.IGNORECASE)
    draft = " ".join(draft.replace('"', "").split())
    lines = [s for s in re.split(r"(?<=[.!?])\s+", draft) if words(s) and s[-1] in ".!?"]
    lines = [line for line in lines if not echoes(line, caller)]
    lines = list(dict.fromkeys(lines))[:sentences]
    while len(lines) > 1 and len(" ".join(lines)) > length:
        lines.pop()
    return " ".join(lines)


class PageModel:
    """Asks the browser page for a draft, and for a line of Levi's own to use if it fails."""

    def __init__(self, ws):
        self.ws, self.asked, self.room = ws, 0, BRIEF

    async def stream(self, direction, history):
        *earlier, (_, caller) = history
        said = earlier[-1][1] if earlier else ""
        before = earlier[-2][1] if len(earlier) > 1 and earlier[-2][0] == "user" else ""
        self.asked += 1
        await self.ws.send_json(
            {
                "ask": {
                    "id": self.asked,
                    "caller": caller,
                    "said": said,
                    "before": before,
                    "detailed": self.room is ROOMY,
                }
            }
        )
        # Skip a draft left over from an earlier turn that ran out of time.
        while (answer := await self.ws.receive_json())["id"] != self.asked:
            pass
        spoken = {text for role, text in earlier if role == "model"}
        for line in (answer["draft"], answer.get("spare")):
            text = tidy(line or "", caller, **self.room)
            if allowed(text, **self.room) and text not in spoken:
                yield text
                return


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
                page.room = chat.room = room(turn["text"])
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
