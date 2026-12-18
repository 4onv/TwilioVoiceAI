from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    public_base_url: str = Field(default="", pattern=r"^$|^https://[A-Za-z0-9.-]+(?::\d+)?$")
    twilio_auth_token: SecretStr = SecretStr("")
    memory_secret: SecretStr = SecretStr("")
    state_token: SecretStr = SecretStr("")
    tts_voice: str = ""
    database: str = "levi.sqlite"
    kill_switch: bool = True
    max_calls_per_number_per_day: int = Field(6, ge=1)
    max_concurrent_calls: int = Field(3, ge=1)
    call_soft_cap_seconds: int = Field(240, ge=1)
    call_hard_cap_seconds: int = Field(300, ge=2)
    llm_profile: Literal["fake", "dev", "demo"] = "fake"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = Field(default="", pattern=r"^[a-zA-Z0-9.-]*$")

    @model_validator(mode="after")
    def check(self):
        if not self.kill_switch and (
            not self.public_base_url or not self.twilio_auth_token or len(self.memory_secret) < 32
        ):
            raise ValueError(
                "Voice requires a public HTTPS origin, Twilio token and 32+ character memory secret"
            )
        if self.state_token and len(self.state_token) < 32:
            raise ValueError("Use a separate 32+ character state token")
        if self.llm_profile != "fake" and not (self.gemini_api_key and self.gemini_model):
            raise ValueError("Set the Gemini model and API key for live phrasing")
        if self.call_soft_cap_seconds >= self.call_hard_cap_seconds:
            raise ValueError("Soft cap must precede hard cap")
        return self
