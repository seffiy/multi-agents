"""Google OAuth sign-in and API clients for Gmail and Google Calendar.

The first run opens a browser so you can approve access. After that the token is
cached in token.json and refreshed automatically.
"""

from functools import lru_cache

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from . import config

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",  # read, send, draft, reply, trash
    "https://www.googleapis.com/auth/calendar",  # read and write events, free/busy
]


def get_credentials() -> Credentials:
    creds = None
    if config.GOOGLE_TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(config.GOOGLE_TOKEN_FILE), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not config.GOOGLE_CREDENTIALS_FILE.exists():
            raise RuntimeError(
                f"Google OAuth client file not found at {config.GOOGLE_CREDENTIALS_FILE}. "
                "See README → 'Google setup'."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(config.GOOGLE_CREDENTIALS_FILE), SCOPES)
        creds = flow.run_local_server(port=0)

    config.GOOGLE_TOKEN_FILE.write_text(creds.to_json())
    return creds


@lru_cache(maxsize=1)
def gmail_service():
    return build("gmail", "v1", credentials=get_credentials(), cache_discovery=False)


@lru_cache(maxsize=1)
def calendar_service():
    return build("calendar", "v3", credentials=get_credentials(), cache_discovery=False)
