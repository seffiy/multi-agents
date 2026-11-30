"""Fireflies.ai tools for the Meeting Agent.

The GraphQL queries are fixed in code, and the model only supplies simple
arguments such as the transcript ID. This is more reliable than letting the
model write queries, and the API key never appears in anything the model sees.
Each function becomes a LangChain tool via `@tool`.
"""

import requests
from langchain_core.tools import tool

from .. import config

_LIST_QUERY = "query Transcripts($limit: Int) { transcripts(limit: $limit) { id title date } }"

_TRANSCRIPT_QUERY = """
query Transcript($transcriptId: String!) {
  transcript(id: $transcriptId) {
    title
    id
    sentences { speaker_name text start_time end_time }
    summary { overview action_items }
  }
}
"""


def _graphql(query: str, variables: dict) -> dict:
    response = requests.post(
        config.FIREFLIES_API_URL,
        json={"query": query, "variables": variables},
        headers={"Authorization": f"Bearer {config.fireflies_api_key()}"},
        timeout=60,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError(f"Fireflies error: {payload['errors']}")
    return payload["data"]


@tool
def list_transcripts(limit: int = 10) -> list[dict]:
    """List recent Fireflies meeting transcripts (id, title, date).

    Args:
        limit: How many transcripts to return (1-50).
    """
    return _graphql(_LIST_QUERY, {"limit": max(1, min(limit, 50))})["transcripts"]


@tool
def get_full_transcript(transcript_id: str) -> dict:
    """Get one meeting's full transcript, with speakers, text, timing, overview and action items.

    Args:
        transcript_id: Transcript ID (from list_transcripts).
    """
    return _graphql(_TRANSCRIPT_QUERY, {"transcriptId": transcript_id})["transcript"]


FIREFLIES_TOOLS = [list_transcripts, get_full_transcript]
