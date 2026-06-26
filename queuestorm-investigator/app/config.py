from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv(
        "GROQ_MODEL", "llama-3.3-70b-versatile"
    )
    PORT: int = int(os.getenv("PORT", "8000"))

    def validate(self) -> None:
        if not self.GROQ_API_KEY:
            raise ValueError(
                "GROQ_API_KEY environment variable is required"
            )


settings = Settings()
