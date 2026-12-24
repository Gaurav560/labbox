"""Chapter 13: one more tool for the same loop. It asks a live service over HTTP."""
import time

import httpx
from langchain.tools import tool

import pressure_service
from agent import build_graph
from tickets import TOOLS


@tool
def pressure_now(street: str) -> str:
    """The water pressure in a street at this moment, from the live sensors. Below 1 bar, hardly any water comes out of a tap."""
    try:
        reply = httpx.get("http://127.0.0.1:8090/pressure", params={"street": street}, timeout=2)
        reply.raise_for_status()
    except httpx.TimeoutException:
        return f"The sensor in {street} did not answer within 2 seconds. Its pressure is not known right now."
    except httpx.HTTPStatusError as e:
        return f"The sensor service has no measurement for {street} (error {e.response.status_code})."
    except httpx.HTTPError:
        return "The sensor service cannot be reached. The pressure is not known right now."
    return f"{street}: {reply.json()['bar']} bar, measured {reply.json()['measured']}."


TOOLS.append(pressure_now)  # bind_tools and ToolNode both read this list

if __name__ == "__main__":
    app = build_graph()

    def ask(text: str) -> None:
        start = time.monotonic()
        state = app.invoke({"messages": [("user", text)]}, {"configurable": {"thread_id": str(start)}})
        print(f"> {text}")
        for m in state["messages"]:
            if m.type == "tool":
                print(f"  [tools] {m.name} -> {m.content}")
        print(f"  [agent] {state['messages'][-1].content} ({time.monotonic() - start:.1f} seconds)")

    service = pressure_service.start()
    ask("Is there water in Station Road right now?")
    ask("Is there water in Mill Lane right now?")
    service.shutdown()
    service.server_close()
    print("(now the service is off)")
    ask("Is there water in Station Road right now?")
