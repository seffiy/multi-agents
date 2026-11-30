"""Conversation memory for the agents.

Memory has two parts:

* A LangGraph **checkpointer** (`InMemorySaver`). An agent built with
  `create_agent(..., checkpointer=...)` saves its message history after every
  step, keyed by the `thread_id` passed in the run config. Calling the agent
  again with the same `thread_id` continues that conversation. `InMemorySaver`
  keeps everything in RAM, so history is lost when the program exits.

* A **`before_model` middleware** that trims the history. LangChain runs
  middleware hooks around each model call; this one keeps only the last N user
  turns, so long chats don't keep growing the prompt (a "window buffer").

The trim always cuts at a user message. That way an AI message that asked for a
tool is never separated from the tool result that answers it, which the OpenAI
API would reject.
"""

from langchain.agents.middleware import before_model
from langchain_core.messages import HumanMessage, RemoveMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.message import REMOVE_ALL_MESSAGES


def window_memory(turns: int):
    """Build a middleware that keeps only the last `turns` user turns and everything after them."""

    @before_model
    def trim_to_window(state, runtime):
        messages = state["messages"]
        human_indexes = [i for i, m in enumerate(messages) if isinstance(m, HumanMessage)]
        if len(human_indexes) <= turns:
            return None  # nothing to trim; leave the state unchanged
        start = human_indexes[-turns]
        # Returning RemoveMessage(REMOVE_ALL_MESSAGES) followed by the messages to
        # keep replaces the stored history instead of appending to it.
        return {"messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES), *messages[start:]]}

    return trim_to_window


def new_store() -> InMemorySaver:
    """Create a separate in-memory checkpointer. Each agent gets its own, so histories don't mix."""
    return InMemorySaver()
