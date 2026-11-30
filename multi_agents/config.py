"""Settings loaded from environment variables (or a .env file in the project folder)."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_DIR / ".env")


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required setting {name}. Copy .env.example to .env and fill it in.")
    return value


# OpenAI chat model used by every agent. LangChain's ChatOpenAI reads
# OPENAI_API_KEY from the environment by itself.
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5-mini")

# Fireflies.ai GraphQL endpoint. The API key is read only when a request is made.
FIREFLIES_API_URL = "https://api.fireflies.ai/graphql"


def fireflies_api_key() -> str:
    return _require("FIREFLIES_API_KEY")


# Google: OAuth client file downloaded from Google Cloud Console, plus the cached user token.
GOOGLE_CREDENTIALS_FILE = PROJECT_DIR / os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
GOOGLE_TOKEN_FILE = PROJECT_DIR / os.getenv("GOOGLE_TOKEN_FILE", "token.json")
GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "primary")

# How many past user turns each agent keeps in its conversation memory.
MEMORY_WINDOW = int(os.getenv("MEMORY_WINDOW", "5"))
