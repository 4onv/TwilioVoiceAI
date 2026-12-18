"""Offline call loop. Use synthetic aliases and stories only."""

import argparse
import asyncio

import httpx

from .config import Settings
from .director import Director, Session, load_kit
from .memory import Memory, caller_key
from .voice import Gemini, phrase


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

        def dial():
            s = Session(caller_key("simulation", args.caller))
            opener = director.start(s)
            s.remember("model", opener.text)
            print(f"[{s.scene}] Levi > {opener.text}")
            return s

        s = dial()
        while True:
            try:
                text = input("You > ")
            except EOFError:
                break
            if text == "/quit":
                break
            if text == "/call":
                s = dial()
                continue
            if s.scene == "END":
                print("Call ended. Type /call to redial.")
                continue
            plan = director.on_caller_turn(s, text)
            if plan.improvise:
                s.remember("user", text)
            out = await phrase(director.kit, s, plan, model)
            s.remember("model", out.text)
            print(f"[{s.scene} / {out.source}] Levi > {out.text}")
    db.db.close()


if __name__ == "__main__":
    asyncio.run(run())
