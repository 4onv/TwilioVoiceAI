"""Offline call loop. Use synthetic aliases and stories only."""

import argparse
import asyncio

import httpx

from .config import Settings
from .director import Director, Session, load_kit
from .memory import Memory, caller_key
from .voice import Gemini, phrase


class Chat:
    """One caller typing to Levi. Each dial() is a new call."""

    def __init__(self, director, key, model=None, timeout=2.5):
        self.director, self.key, self.model = director, key, model
        self.timeout = timeout
        self.room = {}

    def dial(self):
        self.session = Session(self.key)
        opener = self.director.start(self.session)
        self.session.remember("model", opener.text)
        return opener.text

    async def say(self, text):
        s = self.session
        plan = self.director.on_caller_turn(s, text)
        if plan.improvise:
            s.remember("user", text)
        out = await phrase(self.director.kit, s, plan, self.model, self.timeout, **self.room)
        s.remember("model", out.text)
        return out


async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--caller", default="sam")
    parser.add_argument("--db", default="simulation.sqlite")
    parser.add_argument(
        "--live", action="store_true", help="Send synthetic dialogue to the configured Gemini model"
    )
    args = parser.parse_args()
    db = Memory(args.db)
    director = Director(db, load_kit())
    async with httpx.AsyncClient() as client:
        model = None
        if args.live:
            cfg = Settings()
            if cfg.llm_profile == "fake":
                parser.error("set LLM_PROFILE=dev and configure Gemini")
            model = Gemini(client, cfg.gemini_model, cfg.gemini_api_key.get_secret_value())
        print("Levi |", "Gemini" if model else "offline script", "| /call to redial, /quit to exit")

        chat = Chat(director, caller_key("simulation", args.caller), model)

        def dial():
            text = chat.dial()
            print(f"[{chat.session.scene}] Levi > {text}")

        dial()
        while True:
            try:
                text = input("You > ")
            except EOFError:
                break
            if text == "/quit":
                break
            if text == "/call":
                dial()
                continue
            if chat.session.scene == "END":
                print("Call ended. Type /call to redial.")
                continue
            out = await chat.say(text)
            print(f"[{chat.session.scene} / {out.source}] Levi > {out.text}")
    db.db.close()


if __name__ == "__main__":
    asyncio.run(run())
