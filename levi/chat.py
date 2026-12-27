"""Local chat service for the browser page. One socket is one call, always scripted."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .director import Director, load_kit
from .memory import Memory, caller_key
from .sim import Chat

PAGES = {"http://127.0.0.1:5173", "http://localhost:5173"}


def create_app():
    @asynccontextmanager
    async def lifespan(app):
        memory = Memory(":memory:")
        app.state.director = Director(memory, load_kit())
        yield
        memory.db.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.websocket("/talk")
    async def talk(ws: WebSocket):
        if ws.headers.get("origin") not in PAGES:
            return await ws.close(code=1008)
        await ws.accept()
        try:
            caller = (await ws.receive_json())["caller"]
            chat = Chat(app.state.director, caller_key("chat", caller))
            await ws.send_json({"text": chat.dial(), "ended": False})
            while chat.session.scene != "END":
                out = await chat.say((await ws.receive_json())["text"])
                await ws.send_json({"text": out.text, "ended": chat.session.scene == "END"})
            await ws.close()
        except WebSocketDisconnect:
            pass
        except (AttributeError, KeyError, TypeError, ValueError):
            await ws.close(code=1008)

    return app
