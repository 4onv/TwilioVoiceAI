"""Settings checks, the text simulator and the preflight command."""

import sys

import pytest
from pydantic import ValidationError

from levi import preflight, sim
from levi.config import Settings

VOICE = {
    "kill_switch": False,
    "public_base_url": "https://example.org",
    "twilio_auth_token": "private-token",
    "memory_secret": "m" * 32,
}


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch, tmp_path):
    """Keep a developer's private .env and shell settings out of these tests."""
    monkeypatch.chdir(tmp_path)
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


@pytest.mark.parametrize(
    "change",
    [
        {"public_base_url": ""},
        {"public_base_url": "http://example.org"},
        {"public_base_url": "https://example.org/"},
        {"twilio_auth_token": ""},
        {"memory_secret": "short"},
        {"state_token": "short"},
        {"llm_profile": "dev"},
        {"llm_profile": "dev", "gemini_model": "m"},
        {"call_soft_cap_seconds": 300},
        {"max_concurrent_calls": 0},
    ],
)
def test_unsafe_settings_are_refused(change):
    Settings(**VOICE)
    with pytest.raises(ValidationError) as error:
        Settings(**{**VOICE, **change})
    assert "private-token" not in str(error.value)


def test_voice_is_off_by_default():
    cfg = Settings()
    assert cfg.kill_switch and cfg.llm_profile == "fake"


def simulate(monkeypatch, capsys, *lines):
    script = iter(lines)

    def answer(prompt):
        try:
            return next(script)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", answer)
    monkeypatch.setattr(sys, "argv", ["sim", "--caller", "test", "--db", ":memory:"])
    sim.asyncio.run(sim.run())
    return capsys.readouterr().out


def test_simulator_remembers_and_forgets(monkeypatch, capsys):
    out = simulate(
        monkeypatch,
        capsys,
        "Call me Avery",
        "My audition is tomorrow",
        "Yes, please",
        "/call",
        "Forget me",
        "/call",
        "/quit",
    )
    assert "Avery, Levi here. How did your audition go?" in out
    assert "cleared" in out
    assert "virtual" in out.split("cleared")[1]


def test_simulator_stops_after_signoff_and_at_end_of_input(monkeypatch, capsys):
    out = simulate(monkeypatch, capsys, "Goodbye", "Hello?")
    assert "signing off" in out
    assert "Call ended" in out


def test_simulator_live_mode_needs_a_model(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["sim", "--live", "--db", ":memory:"])
    with pytest.raises(SystemExit):
        sim.asyncio.run(sim.run())
    assert "LLM_PROFILE" in capsys.readouterr().err


def run_preflight(monkeypatch, *args, **env):
    for name, value in env.items():
        monkeypatch.setenv(name.upper(), str(value))
    monkeypatch.setattr(sys, "argv", ["preflight", *args])
    preflight.main()


def test_preflight_local(monkeypatch, capsys):
    run_preflight(monkeypatch, **VOICE)
    assert "PASS" in capsys.readouterr().out


def test_preflight_public_uses_the_configured_host(monkeypatch, capsys):
    seen = []

    async def relay(cfg, client, endpoint):
        seen.append((str(client.base_url), endpoint))

    monkeypatch.setattr(preflight, "relay_check", relay)
    run_preflight(monkeypatch, "--public", **VOICE)
    assert seen == [("https://example.org", "wss://example.org/ws")]
    assert "No phone audio was tested" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("change", "want"),
    [({"kill_switch": True}, "KILL_SWITCH"), ({"memory_secret": "short"}, "Review settings")],
)
def test_preflight_blocks_without_printing_secrets(monkeypatch, capsys, change, want):
    with pytest.raises(SystemExit) as stop:
        run_preflight(monkeypatch, **{**VOICE, **change})
    assert stop.value.code == 1
    err = capsys.readouterr().err
    assert "BLOCKED" in err and want in err
    assert "private-token" not in err


def test_preflight_reports_an_unreachable_host(monkeypatch, capsys):
    async def relay(cfg, client, endpoint):
        raise OSError("private detail")

    monkeypatch.setattr(preflight, "relay_check", relay)
    with pytest.raises(SystemExit):
        run_preflight(monkeypatch, "--public", **VOICE)
    err = capsys.readouterr().err
    assert "BLOCKED  OSError" in err and "private detail" not in err
