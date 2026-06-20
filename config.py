"""
Central configuration for CodePilot AI.
All values can be overridden via environment variables (see .env.example).
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    API_KEY = os.environ.get("GEMINI_API_KEY")
    MODEL = os.environ.get("CODEPILOT_MODEL", "gemini-2.5-flash")
    MAX_ITERATIONS = int(os.environ.get("CODEPILOT_MAX_ITERATIONS", 8))
    MAX_TOKENS = int(os.environ.get("CODEPILOT_MAX_TOKENS", 4096))
    EXECUTION_TIMEOUT = int(os.environ.get("CODEPILOT_EXECUTION_TIMEOUT", 10))

    @classmethod
    def validate(cls):
        if not cls.API_KEY:
            raise EnvironmentError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env and add your key."
            )
