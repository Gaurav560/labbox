"""Prints one @@RESULT line per task. Checks never fail the run: every task always gets a result."""
import json
import re
import traceback

# Error texts a learner can meet in several chapters, and what they mean in plain words.
PLAIN = {
    "no such path /v1/responses": "The model's name sent the request to an address the lab does not have. The lab's model is ai-chat (in LangChain: openai:ai-chat).",
    "Unable to infer model provider": "Write the provider in front of the model's name: openai:ai-chat.",
    "'HumanMessage' object has no attribute 'items'": "The messages belong together in one list: put square brackets around them.",
    "'StructuredTool' object is not callable": "Give a tool to the agent by its name alone, without brackets behind it; to run it yourself, use its invoke method.",
    "list indices must be integers": "A list needs a position, such as [0], before you can go on with a name.",
    "'dict' object has no attribute": "This is a dictionary. Read a value with square brackets and its name in quotes.",
    "unhashable type: 'Member'": "That is the whole context object. The id is its member_id.",
    "'ToolRuntime' object has no attribute 'member_id'": "The id is one step further: it belongs to the runtime's context.",
    "'Member' object is not subscriptable": "The member is an object, not a dictionary. Read what you need with a dot, for example its member_id.",
    "'ToolCallRequest' object has no attribute 'context'": "The context belongs to the runtime, and the runtime belongs to the request.",
    "'ToolCallRequest' object has no attribute": "The tool call is one part of the request, request.tool_call: a dictionary with name, args and id.",
    "'member_prompt' object is not callable": "The line above the function made middleware out of it. The agent calls it, not you.",
    "'length_guard' object is not callable": "The line above the function made middleware out of it. The agent calls it, not you.",
    "Message' has no len()": "A message is an object with several parts. Its text is its content.",
    "cannot access local variable": "An equals sign inside a function makes a new variable of that name. To add something to a list from outside, use the list's append.",
    "must have a docstring": "The text in triple quotes belongs right under the def line, before the code.",
    "'Response' object is not subscriptable": "This is the HTTP response itself. Read its JSON first, with its json method.",
    "'ChatCompletion' object is not subscriptable": "The SDK's reply is an object, not a dictionary: a name takes a dot. Only the position in a list stands in square brackets.",
    "'list' object has no attribute 'message'": "This is a list. Take one entry out of it first, by its position: [0] is the first.",
    "'list' object has no attribute 'content'": "This is a list. Take one entry out of it first, by its position: [0] is the first, [-1] the last.",
    "must be real number, not list": "The functions of math take one number. Go through the list, and give them one number at a time.",
    "'list' and 'float'": "Python cannot calculate with a whole list at once. Go through the list, and work with one number at a time.",
    "tuple indices must be integers": "This is a tuple. Its parts have positions, not names: [0] is the first.",
    "'float' object is not iterable": "One number stands where a list belongs. Collect the numbers in a list first, and hand over the whole list.",
    "can't multiply sequence by non-int": "A text or a list stands where a number belongs. (A loop over a dictionary gives its keys. The value of a key comes with square brackets.)",
    "'Completions' object is not callable": "chat.completions is not a function. The call is made by its method create.",
    "'Choice' object has no attribute": "A choice holds a message, and the text is the content of that message.",
    "'AIMessage' object is not subscriptable": "An AIMessage is an object, not a dictionary. Its parts take a dot, such as its content, its tool_calls or its usage_metadata.",
    "'method' object is not subscriptable": "A method was named but not called: the round brackets behind it are missing.",
    "has no attribute 'tool_calls'": "Only the model's messages have tool_calls. getattr asks for it politely, as in chapter 11.",
    "list.append() takes exactly one argument": "append adds one thing. Put the parts together first: two that belong together in round brackets, or all of them in one text.",
    "'tuple' object has no attribute": "This is a tuple: several things in one, such as a document and its score, or all the pauses of a run. Take the part you want out of it first.",
    "Checkpointer requires one or more": "An agent with a checkpointer has to know which conversation this is. The thread id goes into the config, the second argument of invoke or stream.",
    "'set' object has no attribute": "Curly brackets with a comma inside make a set. In a dictionary a colon stands between a name and its value.",
    "unhashable type: 'dict'": "A whole dictionary stands where one name belongs. Take the one value out of it first, with square brackets.",
    "unhashable type: 'ToolMessage'": "A whole list went into messages as one item. Add the ToolMessages one by one.",
    "'coroutine' object": "An await is missing in front of a call that has to wait. Without it you hold the call itself, not its result.",
    "does not support sync invocation": "This tool waits for another program. An agent with such tools is run with await and ainvoke, not with invoke.",
    "'MCPAdapter' object does not support the context manager protocol": "To open this connection the program has to wait. Write async with, not with.",
    "is not a valid URL. To run a local MCP server": "Give the adapter SERVER as it is. It is a Path, and a Path says: start this file. A text is read as a web address.",
    "'FastMCP' object is not callable": "The server itself is no decorator. Its method tool is one.",
    "Expected dict, got": "An agent takes a dictionary with a list of messages in it, as in chapter 11.",
    "ToolErrorMiddleware requires": "This middleware has to know which errors the model may read. That is what your function on_tool_error says.",
    "type object 'type' has no attribute": "One thing in the list is only a class. Make an object of it, with round brackets and its settings.",
    "Unsupported trigger type": "trigger and keep are pairs in round brackets: a word and a number.",
    "missing 1 required positional argument: 'interrupt_on'": "The middleware has to know at which tools it should wait. That is interrupt_on.",
    "Invalid `interrupt_on` config": "The settings for a tool need the name allowed_decisions, spelled exactly so.",
    "unhashable type: 'StructuredTool'": "In this dictionary a tool stands with its name: a text, in quotes.",
    "'decisions'": "The paused run looks for the name decisions in what resume gives it, and under that name for a list.",
    "Command.__init__() takes 1 positional argument": "Say by name what you give to Command: it has a setting called resume.",
    "requires string as left operand": "On the left of the word in stands something that is no text. Take the text out of it first.",
    "values to unpack": "There must be as many names as there are parts. Print one item to see its parts.",
    "Unsupported function": "with_structured_output needs the class itself: its name, without quotes.",
    ".invoke() takes from 2 to 3 positional arguments": "invoke gets one thing: the whole prompt, as one text or as one list of messages.",
    "Middleware' object is not iterable": "middleware is a list, even with one thing in it: put square brackets around it.",
    "on_tool_error() missing 2 required positional arguments": "Give the function itself to the middleware: its name, without brackets behind it.",
    "must be followed by tool messages": "A message with tool calls was sent before every call had its result. OpenAI refuses such a conversation.",
    "must be a response to a preceeding message": "A tool result was sent without the model's message that asked for it. That message must stand in the list first.",
    "'Document' object is not subscriptable": "A Document is an object. Read its metadata with a dot, and then the name in square brackets.",
    "'Document' object has no attribute": "What you keep about a Document stands in its metadata, which is a dictionary.",
}


NO_F = "the places in curly brackets were not filled: an f is missing in front of the first quote of the text."


def without_f(text) -> bool:
    """True if a place in curly brackets still stands in the text, like {name} in "{name} failed": the learner forgot the f."""
    return bool(re.search(r"\{[A-Za-z_][^{}]*\}", str(text)))


def passed(task: str, message: str) -> None:
    print("@@RESULT " + json.dumps({"task": task, "passed": True, "message": message}), flush=True)


def failed(task: str, message: str, expected=None, actual=None) -> None:
    result = {"task": task, "passed": False, "message": "Not yet: " + message}
    if expected is not None:
        result["expected"] = str(expected)
        result["actual"] = str(actual)
    print("@@RESULT " + json.dumps(result), flush=True)


def own_frames(e: BaseException) -> list:
    """The steps of a traceback that are in the learner's own files, not in the check's and not in a library's."""
    return [f for f in traceback.extract_tb(e.__traceback__) if "/_checks/" not in f.filename and "/dist-packages/" not in f.filename
            and "/lib/python" not in f.filename and not f.filename.startswith("<")]


def short(filename: str) -> str:
    return filename.rsplit("/", 1)[-1]


def explain(e: BaseException) -> str:
    """What went wrong, in which file and line, in plain words."""
    kind, lines = type(e).__name__, str(e).splitlines()
    text = " ".join(line.strip() for line in lines[:3 if "validation error" in str(e) else 1])  # pydantic names the field in the lines below
    text = text.replace(" \u2014 ", ", ").split(". To run a local MCP server")[0] or "(it says no more than its name)"
    text = text if text.endswith("..") else text.removesuffix(".")  # the sentences below bring their own full stop
    plain = next((" " + words for part, words in PLAIN.items() if part in str(e)), "")
    if isinstance(e, NotImplementedError) and not str(e):
        plain = " LangChain has this method for some classes only, and the one you use does not have it. Take another method."
    if isinstance(e, SyntaxError):
        return f"Python cannot read {short(e.filename or 'your file')}. Line {e.lineno} is not correct Python: {kind}: {e.msg}. The line is: {(e.text or '').strip()}"
    own = own_frames(e)
    outside = [f for f in own if f.name == "<module>"]  # a line that belongs to no function: it runs as soon as the file is loaded
    if outside:
        f = outside[-1]
        import fake_openai
        fake = fake_openai.CURRENT
        stand_in = (" (In Check a stand-in answers instead of the real model, so a line that works in your terminal can still fail here.)"
                    if fake and (fake.chat_requests or fake.embedding_requests) else "")
        what = f"the exit in line {f.lineno} of {short(f.filename)} ends" if isinstance(e, SystemExit) else f"line {f.lineno} of {short(f.filename)} stops"
        return (f"{what} the whole file before Check can use it. The line is: {f.line} It ends with {kind}: {text}.{plain} Repair that line. "
                f"If it only tries your function, take it out of the file.{stand_in}")
    if isinstance(e, ImportError) and e.path and getattr(e, "name_from", None) and "/dist-packages/" not in e.path and "/lib/python" not in e.path:
        return f"{short(e.path)} has no {e.name_from}. Check needs that name. If you renamed it or took it out, bring it back."
    if own:
        return f"your code stopped with {kind}: {text} ({short(own[-1].filename)}, line {own[-1].lineno}).{plain}"
    return f"the check could not go on: {kind}: {text}.{plain}"


def task(name: str, check) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only."""
    try:
        check()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        failed(name, explain(e))
