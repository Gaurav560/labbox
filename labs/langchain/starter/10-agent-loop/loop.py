"""An agent, by hand: the model may ask for tools; we run them and send the results back, until it answers."""
from langchain.messages import AIMessage, ToolMessage


def run_tool_call(call: dict, tools_by_name: dict) -> ToolMessage:
    """Runs one tool call the model asked for, and wraps the result for the model."""
    # TODO (task run_tool_call): run the tool that this call asks for, and answer with its result, or with its error.
    return ToolMessage(content="", tool_call_id=call["id"])


def agent_loop(model, messages: list, tools: list, max_steps: int = 5) -> AIMessage:
    """Calls the model with the tools until it answers without asking for one (or max_steps is reached)."""
    tools_by_name = {t.name: t for t in tools}
    model_with_tools = model.bind_tools(tools)
    # TODO (task agent_loop): go on until the model answers without asking for a tool, but not for ever.
    return model_with_tools.invoke(messages)
