from __future__ import annotations

import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

# Always load from the .env next to this package, regardless of cwd.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)


class Settings:
    @property
    def GROQ_MODEL(self) -> str:
        return os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    @property
    def PORT(self) -> int:
        return int(os.getenv("PORT", "8000"))

    @property
    def GROQ_API_KEYS(self) -> List[str]:
        """Return all configured Groq API keys in priority order.

        Supports both legacy GROQ_API_KEY and numbered GROQ_API_KEY_1..N.
        Skips empty / missing entries so the chain only contains live keys.
        """
        keys: List[str] = []

        # Numbered keys take priority: GROQ_API_KEY_1 … GROQ_API_KEY_7
        for i in range(1, 8):
            key = os.getenv(f"GROQ_API_KEY_{i}", "").strip()
            if key:
                keys.append(key)

        # Legacy single key as final fallback (keeps backward-compat)
        legacy = os.getenv("GROQ_API_KEY", "").strip()
        if legacy and legacy not in keys:
            keys.append(legacy)

        return keys

    def validate(self) -> None:
        if not self.GROQ_API_KEYS:
            raise ValueError(
                "At least one GROQ_API_KEY (or GROQ_API_KEY_1) "
                "environment variable is required."
            )


settings = Settings()
