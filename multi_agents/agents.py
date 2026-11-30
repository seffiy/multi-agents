"""The four agents and how they connect.

    Master Orchestrator Agent
      ├── email_agent     (tool)  → Gmail tools
      ├── calendar_agent  (tool)  → Google Calendar tools
      └── meeting_agent   (tool)  → Fireflies tools

How LangChain is used here:

* `create_agent(model, tools, system_prompt=...)` builds a tool-calling agent,
  compiled as a LangGraph graph. On each run the model reads the conversation
  and either answers or asks for one or more tool calls. LangChain runs those
  tools, adds their results to the conversation, and calls the model again,
  repeating until the model returns a final answer with no tool calls.

* `@tool` turns a plain Python function into a LangChain tool. The function
  name becomes the tool name, and the docstring and type hints become the
  description and argument schema the model sees.

* Agents as tools: each specialist is a full agent with its own tools. The
  orchestrator sees each specialist as a single tool that takes a text request
  and returns a text answer. This keeps the orchestrator's choice to three
  options, and each specialist only ever sees its own tools.

* Each agent gets its own model instance, its own checkpointer (memory store)
  and the window-memory middleware from `memory.py`.
"""

from datetime import datetime
from pathlib import Path

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

from . import config
from .memory import new_store, window_memory
from .tools import CALENDAR_TOOLS, FIREFLIES_TOOLS, GMAIL_TOOLS

PROMPTS_DIR = Path(__file__).parent / "prompts"


def _prompt(name: str, **values) -> str:
    """Load a system prompt from prompts/<name>.md, filling any {placeholders}."""
    text = (PROMPTS_DIR / f"{name}.md").read_text()
    return text.format(**values) if values else text


def _model() -> ChatOpenAI:
    """A LangChain chat model wrapper around the OpenAI API, with tool calling built in."""
    return ChatOpenAI(model=config.OPENAI_MODEL)


def _specialist(name: str, prompt: str, tools: list):
    """Build one specialist agent: model + tools + system prompt + memory."""
    return create_agent(
        _model(),
        tools=tools,
        system_prompt=prompt,
        middleware=[window_memory(config.MEMORY_WINDOW)],
        checkpointer=new_store(),
        name=name,
    )


def build_email_agent():
    return _specialist("email_agent", _prompt("email_agent"), GMAIL_TOOLS)


def build_calendar_agent():
    # Give the model the current local date and time so it can turn
    # "tomorrow at 2pm" into an exact timestamp.
    now = datetime.now().astimezone().isoformat(timespec="minutes")
    return _specialist("calendar_agent", _prompt("calendar_agent", now=now), CALENDAR_TOOLS)


def build_meeting_agent():
    return _specialist("meeting_agent", _prompt("meeting_agent"), FIREFLIES_TOOLS)


def _ask(agent, request: str, session_id: str) -> str:
    """Run a specialist on one request and return its final answer as text.

    The session ID is passed as the LangGraph `thread_id`, so a specialist
    remembers earlier requests from the same chat session.
    """
    result = agent.invoke(
        {"messages": [HumanMessage(request)]},
        config={"configurable": {"thread_id": session_id}},
    )
    return result["messages"][-1].text


def build_orchestrator(session_id: str):
    """Build the Master Orchestrator Agent with the three specialists as its tools.

    `session_id` identifies one chat conversation. All four agents store their
    memory under it, so follow-up questions keep their context.
    """
    email, calendar, meeting = build_email_agent(), build_calendar_agent(), build_meeting_agent()

    # Each wrapper below is the only thing the orchestrator knows about a
    # specialist: its name, its docstring, and that it takes one `request` string.

    @tool
    def email_agent(request: str) -> str:
        """Hand an email task to the Email Agent: read, search, send, draft, reply to or delete Gmail messages.

        Args:
            request: The user's request, in full, rewritten so it makes sense on its own.
        """
        return _ask(email, request, session_id)

    @tool
    def calendar_agent(request: str) -> str:
        """Hand a calendar task to the Calendar Agent: list, create, update or delete events, or check availability.

        Args:
            request: The user's request, in full, rewritten so it makes sense on its own.
        """
        return _ask(calendar, request, session_id)

    @tool
    def meeting_agent(request: str) -> str:
        """Hand a meeting task to the Meeting Agent: find Fireflies transcripts, summaries and action items.

        Args:
            request: The user's request, in full, rewritten so it makes sense on its own.
        """
        return _ask(meeting, request, session_id)

    return create_agent(
        _model(),
        tools=[email_agent, calendar_agent, meeting_agent],
        system_prompt=_prompt("orchestrator"),
        middleware=[window_memory(config.MEMORY_WINDOW)],
        checkpointer=new_store(),
        name="master_orchestrator",
    )
