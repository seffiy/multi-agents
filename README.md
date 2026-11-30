# Multi Agents: email, calendar and meeting assistant

A personal assistant you chat with in the terminal. A master orchestrator agent decides which specialist should handle each request: Email (Gmail), Calendar (Google Calendar) or Meetings (Fireflies.ai). It can also combine several of them for a single request.

```
You (terminal chat)
  └─ Master Orchestrator Agent ─┬─ email_agent    → Gmail: get / send / draft / reply / delete
                                ├─ calendar_agent → Calendar: get / create / update / availability / delete
                                └─ meeting_agent  → Fireflies: list transcripts / get full transcript
```

Built with **LangChain 1.x** (`create_agent`), **LangGraph** memory and **OpenAI `gpt-5-mini`**.

## How it works

- **Agents:** `create_agent` builds a tool-calling agent. The model reads the conversation and either answers or asks for tool calls. LangChain runs the tools, passes their results back, and repeats until the model gives a final answer.
- **Tools:** each Gmail, Calendar and Fireflies function is decorated with `@tool`. Its name, docstring and type hints become the tool description and argument schema the model sees.
- **Agents as tools:** each specialist is a full agent with its own tools. The orchestrator sees each one as a single tool that takes a text request and returns a text answer.
- **Memory:** every agent has its own LangGraph `InMemorySaver`, keyed by a session ID, so follow-up questions keep their context. A `before_model` middleware keeps only the last 5 user turns (set by `MEMORY_WINDOW`). Memory lasts until the program exits.

## Project layout

```
multi-agents/
├── multi_agents/
│   ├── main.py          # terminal chat loop
│   ├── agents.py        # orchestrator + 3 specialist agents
│   ├── memory.py        # per-agent conversation memory with a turn window
│   ├── google_auth.py   # Google OAuth for Gmail + Calendar
│   ├── config.py        # settings from .env
│   ├── prompts/         # one system prompt per agent
│   └── tools/           # gmail.py, calendar.py, fireflies.py
├── tests/test_offline.py
├── requirements.txt
└── .env.example
```

## Setup

Requires Python 3.11 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in your keys
```

### Google setup (one time)

1. In [Google Cloud Console](https://console.cloud.google.com/), create or pick a project and enable the **Gmail API** and the **Google Calendar API**.
2. Under **APIs & Services → OAuth consent screen**, set it up as *External* and add your own Gmail address as a test user.
3. Under **APIs & Services → Credentials**, create an **OAuth client ID** of type *Desktop app*. Download the JSON and save it as `credentials.json` in the project folder.
4. The first time you run the app, a browser window opens so you can approve access. The token is saved to `token.json` and reused after that.

`credentials.json`, `token.json` and `.env` are all git-ignored, so they never reach GitHub.

## Run

```bash
python -m multi_agents.main
```

```
You: Summarize my unread emails and tell me if I'm free tomorrow 2-3pm
Assistant: ...
```

## Test (no API keys needed)

```bash
pip install pytest
python -m pytest tests
```

The tests check the tool definitions, the memory window, and that the orchestrator routes a request to the right specialist (using a scripted fake model).

## Behavior notes

- **Deleting an email** moves it to Trash, where it can be recovered for 30 days.
- **Updating an event** changes only the fields given (title, description, start, end).
- **Fireflies queries** are fixed in code. The model supplies only the transcript ID, and the API key never appears in anything the model sees.
- **The Calendar Agent** is given the current date and time at startup, so relative dates like "tomorrow at 2pm" resolve correctly.
- **The calendar used** is set by `GOOGLE_CALENDAR_ID` (default: `primary`, the signed-in account's main calendar).
