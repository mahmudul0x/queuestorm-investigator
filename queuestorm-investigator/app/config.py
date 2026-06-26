from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Always load from the .env next to this package, regardless of cwd.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)


class Settings:
    @property
    def GROQ_API_KEY(self) -> str:
        return os.getenv("GROQ_API_KEY", "")

    @property
    def GROQ_MODEL(self) -> str:
        return os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    @property
    def PORT(self) -> int:
        return int(os.getenv("PORT", "8000"))

    def validate(self) -> None:
        if not self.GROQ_API_KEY:
            raise ValueError(
                "GROQ_API_KEY environment variable is required"
            )


settings = Settings()
