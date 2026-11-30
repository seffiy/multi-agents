"""Terminal chat with the multi-agent assistant.

Run with:  python -m multi_agents.main
"""

import uuid

from langchain_core.messages import HumanMessage

from .agents import build_orchestrator


def main() -> None:
    # One session per run. The session ID becomes the LangGraph thread_id, so
    # every message in this chat shares the same conversation memory.
    session_id = str(uuid.uuid4())
    orchestrator = build_orchestrator(session_id)
    run_config = {"configurable": {"thread_id": session_id}}

    print("Multi-agent assistant (email, calendar, meetings). Type 'exit' to quit.\n")
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if user_input.lower() in {"exit", "quit"}:
            break
        if not user_input:
            continue

        try:
            # invoke() runs the agent loop until the model gives a final answer.
            # The result's "messages" list holds the whole turn; the last one is the reply.
            result = orchestrator.invoke({"messages": [HumanMessage(user_input)]}, config=run_config)
            print(f"\nAssistant: {result['messages'][-1].text}\n")
        except Exception as exc:  # keep the chat alive if one request fails
            print(f"\n[error] {type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    main()
