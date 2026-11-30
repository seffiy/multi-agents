"""Offline tests: no OpenAI, Google or Fireflies calls are made.

Run with:  python -m pytest tests
"""

import os

os.environ.setdefault("OPENAI_API_KEY", "test-key")

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from multi_agents import agents
from multi_agents.memory import window_memory
from multi_agents.tools import CALENDAR_TOOLS, FIREFLIES_TOOLS, GMAIL_TOOLS


class FakeToolModel(FakeMessagesListChatModel):
    """A scripted LangChain chat model: returns the given responses in order.

    create_agent calls bind_tools() on its model; the fake accepts and ignores it.
    """

    def bind_tools(self, tools, **kwargs):
        return self


def test_tool_names():
    assert [t.name for t in GMAIL_TOOLS] == [
        "get_many_messages", "send_message", "create_draft", "reply_to_message", "delete_message",
    ]
    assert [t.name for t in CALENDAR_TOOLS] == [
        "get_many_events", "create_event", "update_event", "get_availability", "delete_event",
    ]
    assert [t.name for t in FIREFLIES_TOOLS] == ["list_transcripts", "get_full_transcript"]


def test_every_tool_has_a_description_and_schema():
    for t in GMAIL_TOOLS + CALENDAR_TOOLS + FIREFLIES_TOOLS:
        assert t.description.strip(), t.name
        assert t.args, t.name


def test_window_memory_cuts_at_user_turns():
    trim = window_memory(2)
    messages = [
        HumanMessage("1", id="h1"), AIMessage("a1", id="a1"),
        HumanMessage("2", id="h2"),
        AIMessage("", id="a2", tool_calls=[{"name": "x", "args": {}, "id": "c1"}]),
        ToolMessage("r", tool_call_id="c1", id="t1"), AIMessage("a2b", id="a2b"),
        HumanMessage("3", id="h3"),
    ]
    update = trim.before_model({"messages": messages}, None)
    kept = update["messages"][1:]  # first item is the "remove all" marker
    assert [m.id for m in kept] == ["h2", "a2", "t1", "a2b", "h3"]


def test_window_memory_leaves_short_history_alone():
    trim = window_memory(5)
    assert trim.before_model({"messages": [HumanMessage("hi", id="h1")]}, None) is None


def test_orchestrator_routes_to_the_email_agent(monkeypatch):
    # Models are created in this order: email, calendar, meeting, orchestrator.
    scripts = [
        [AIMessage("You have 3 unread emails.")],  # email agent
        [AIMessage("unused")],  # calendar agent
        [AIMessage("unused")],  # meeting agent
        [  # orchestrator: call the email agent, then answer
            AIMessage("", tool_calls=[{"name": "email_agent", "args": {"request": "How many unread emails?"}, "id": "c1"}]),
            AIMessage("The Email Agent says you have 3 unread emails."),
        ],
    ]
    monkeypatch.setattr(agents, "_model", lambda: FakeToolModel(responses=scripts.pop(0)))

    orchestrator = agents.build_orchestrator("test-session")
    result = orchestrator.invoke(
        {"messages": [HumanMessage("Any unread email?")]},
        config={"configurable": {"thread_id": "test-session"}},
    )

    tool_results = [m for m in result["messages"] if isinstance(m, ToolMessage)]
    assert tool_results and tool_results[0].name == "email_agent"
    assert "3 unread" in tool_results[0].content
    assert result["messages"][-1].text == "The Email Agent says you have 3 unread emails."
