"""Gmail tools for the Email Agent.

Each function is turned into a LangChain tool by `@tool`. The model sees the
function name, the docstring (including the Args section) and the type hints,
and uses them to decide when to call the tool and with which arguments.
Tools return plain dicts or lists; LangChain serializes them into the tool
result message the model reads.
"""

import base64
from email.message import EmailMessage

from langchain_core.tools import tool

from ..google_auth import gmail_service

_HEADERS = ["From", "To", "Subject", "Date", "Message-ID"]


def _header(msg: dict, name: str) -> str:
    for h in msg.get("payload", {}).get("headers", []):
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def _simplify(msg: dict) -> dict:
    """Keep only the fields the model needs, so the tool result stays short."""
    return {
        "id": msg["id"],
        "threadId": msg.get("threadId"),
        "from": _header(msg, "From"),
        "to": _header(msg, "To"),
        "subject": _header(msg, "Subject"),
        "date": _header(msg, "Date"),
        "snippet": msg.get("snippet", ""),
        "labels": msg.get("labelIds", []),
    }


def _encode(message: EmailMessage) -> str:
    return base64.urlsafe_b64encode(message.as_bytes()).decode()


@tool
def get_many_messages(max_results: int = 10, query: str = "") -> list[dict]:
    """Get recent Gmail messages, newest first.

    Args:
        max_results: How many messages to return (1-50).
        query: Optional Gmail search query, e.g. "is:unread", "from:alice@example.com", "newer_than:2d".
    """
    svc = gmail_service()
    max_results = max(1, min(max_results, 50))
    listing = svc.users().messages().list(userId="me", maxResults=max_results, q=query or None).execute()
    results = []
    for ref in listing.get("messages", []):
        msg = (
            svc.users()
            .messages()
            .get(userId="me", id=ref["id"], format="metadata", metadataHeaders=_HEADERS)
            .execute()
        )
        results.append(_simplify(msg))
    return results


@tool
def send_message(to: str, subject: str, message: str) -> dict:
    """Send a plain-text email.

    Args:
        to: Recipient email address (comma-separate several).
        subject: Subject line.
        message: Plain-text body.
    """
    mail = EmailMessage()
    mail["To"] = to
    mail["Subject"] = subject
    mail.set_content(message)
    sent = gmail_service().users().messages().send(userId="me", body={"raw": _encode(mail)}).execute()
    return {"status": "sent", "id": sent["id"], "threadId": sent.get("threadId")}


@tool
def create_draft(subject: str, message: str, to: str = "") -> dict:
    """Create a Gmail draft without sending it.

    Args:
        subject: Subject line.
        message: Plain-text body.
        to: Optional recipient email address.
    """
    mail = EmailMessage()
    if to:
        mail["To"] = to
    mail["Subject"] = subject
    mail.set_content(message)
    draft = (
        gmail_service()
        .users()
        .drafts()
        .create(userId="me", body={"message": {"raw": _encode(mail)}})
        .execute()
    )
    return {"status": "draft created", "draftId": draft["id"]}


@tool
def reply_to_message(message_id: str, message: str) -> dict:
    """Reply to an existing email in the same thread.

    Args:
        message_id: Gmail message ID (from get_many_messages).
        message: Plain-text reply body.
    """
    svc = gmail_service()
    original = (
        svc.users()
        .messages()
        .get(userId="me", id=message_id, format="metadata", metadataHeaders=_HEADERS + ["Reply-To"])
        .execute()
    )
    subject = _header(original, "Subject")
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"

    mail = EmailMessage()
    mail["To"] = _header(original, "Reply-To") or _header(original, "From")
    mail["Subject"] = subject
    rfc_id = _header(original, "Message-ID")
    if rfc_id:
        mail["In-Reply-To"] = rfc_id
        mail["References"] = rfc_id
    mail.set_content(message)

    sent = (
        svc.users()
        .messages()
        .send(userId="me", body={"raw": _encode(mail), "threadId": original["threadId"]})
        .execute()
    )
    return {"status": "replied", "id": sent["id"], "threadId": sent.get("threadId")}


@tool
def delete_message(message_id: str) -> dict:
    """Delete an email by moving it to Trash (recoverable for 30 days).

    Args:
        message_id: Gmail message ID (from get_many_messages).
    """
    # Trash rather than permanent delete, so a wrong choice by the agent can be undone.
    gmail_service().users().messages().trash(userId="me", id=message_id).execute()
    return {"status": "moved to trash", "id": message_id}


GMAIL_TOOLS = [get_many_messages, send_message, create_draft, reply_to_message, delete_message]
