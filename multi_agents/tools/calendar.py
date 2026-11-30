"""Google Calendar tools for the Calendar Agent.

An "event" is one entry on the calendar (a meeting, appointment and so on).
Each function becomes a LangChain tool via `@tool`; the docstring and type
hints tell the model what the tool does and what arguments it takes.

All times are ISO 8601 strings with a timezone offset, e.g. 2026-12-01T14:00:00-08:00.
"""

from langchain_core.tools import tool

from .. import config
from ..google_auth import calendar_service


def _simplify(event: dict) -> dict:
    return {
        "id": event["id"],
        "summary": event.get("summary", ""),
        "description": event.get("description", ""),
        "start": event.get("start", {}).get("dateTime") or event.get("start", {}).get("date"),
        "end": event.get("end", {}).get("dateTime") or event.get("end", {}).get("date"),
        "location": event.get("location", ""),
        "attendees": [a.get("email") for a in event.get("attendees", [])],
        "link": event.get("htmlLink"),
    }


@tool
def get_many_events(after: str, before: str, max_results: int = 50) -> list[dict]:
    """List calendar events between two times, ordered by start time.

    Args:
        after: Start of the range (ISO 8601 with offset).
        before: End of the range (ISO 8601 with offset).
        max_results: Maximum number of events to return.
    """
    result = (
        calendar_service()
        .events()
        .list(
            calendarId=config.GOOGLE_CALENDAR_ID,
            timeMin=after,
            timeMax=before,
            maxResults=max(1, min(max_results, 250)),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )
    return [_simplify(e) for e in result.get("items", [])]


@tool
def create_event(start: str, end: str, summary: str, description: str = "") -> dict:
    """Create a calendar event.

    Args:
        start: Start time (ISO 8601 with offset).
        end: End time (ISO 8601 with offset).
        summary: Event title.
        description: Optional event description.
    """
    body = {"summary": summary, "description": description, "start": {"dateTime": start}, "end": {"dateTime": end}}
    event = calendar_service().events().insert(calendarId=config.GOOGLE_CALENDAR_ID, body=body).execute()
    return {"status": "created", **_simplify(event)}


@tool
def update_event(
    event_id: str,
    summary: str | None = None,
    description: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> dict:
    """Update an existing event. Only the fields you pass are changed.

    Args:
        event_id: Event ID (from get_many_events).
        summary: New title.
        description: New description.
        start: New start time (ISO 8601 with offset).
        end: New end time (ISO 8601 with offset).
    """
    patch: dict = {}
    if summary is not None:
        patch["summary"] = summary
    if description is not None:
        patch["description"] = description
    if start is not None:
        patch["start"] = {"dateTime": start}
    if end is not None:
        patch["end"] = {"dateTime": end}
    if not patch:
        return {"status": "nothing to update", "id": event_id}
    event = (
        calendar_service()
        .events()
        .patch(calendarId=config.GOOGLE_CALENDAR_ID, eventId=event_id, body=patch)
        .execute()
    )
    return {"status": "updated", **_simplify(event)}


@tool
def get_availability(start_time: str, end_time: str) -> dict:
    """Check when the calendar is busy between two times. Gaps between busy blocks are free.

    Args:
        start_time: Start of the range (ISO 8601 with offset).
        end_time: End of the range (ISO 8601 with offset).
    """
    cal_id = config.GOOGLE_CALENDAR_ID
    result = (
        calendar_service()
        .freebusy()
        .query(body={"timeMin": start_time, "timeMax": end_time, "items": [{"id": cal_id}]})
        .execute()
    )
    busy = result.get("calendars", {}).get(cal_id, {}).get("busy", [])
    return {"range": {"start": start_time, "end": end_time}, "busy": busy, "available": not busy}


@tool
def delete_event(event_id: str) -> dict:
    """Delete a calendar event.

    Args:
        event_id: Event ID (from get_many_events).
    """
    calendar_service().events().delete(calendarId=config.GOOGLE_CALENDAR_ID, eventId=event_id).execute()
    return {"status": "deleted", "id": event_id}


CALENDAR_TOOLS = [get_many_events, create_event, update_event, get_availability, delete_event]
