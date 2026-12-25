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
    "'int' object is not iterable": "One number stands where a list belongs. Look at what you hand over there, and in which order.",
    "'int' and 'tuple'": "A whole pair stands where one number belongs. Take the number out of the pair first, by its position: [0] is the first.",
    "builtin_function_or_method": "A method was named but not called: the round brackets behind it are missing.",
    "'Encoding' object is not callable": "The tokenizer is an object. Its method encode cuts a text: a dot, and then the name.",
    "must be str, not Encoding": "Here the text was asked to encode itself. The tokenizer does it: its method encode gets the text.",
    "got an unexpected keyword argument": "That name, in front of an equals sign, is not known there. Compare it letter by letter with the lesson.",
    "expected str instance, NoneType found": "The list holds None where a text belongs. A function without return, such as print, gives back None: collect the text itself.",
    "list index out of range": "The list has nothing at that position: it may be shorter than you think, or empty.",
    "'function' object has no attribute 'name'": "Something else stands where a tool or a middleware belongs: a name in quotes, or a function without its line with @ above the def.",
    "codec can't decode byte": "The bytes of a photo are no text, so decode cannot read them. b64encode comes first, and decode then takes what it gives.",
    "input_value={}, input_type=dict": "With empty brackets behind its name, a class makes an object without its fields. Hand over the class itself: its name alone.",
    "must contain the word 'json'": "json_mode does not tell the model which fields to fill in. Leave method out, and the whole form is sent.",
    "'InMemoryVectorStore' object has no attribute 'append'": "A store is no list. Its method add_documents takes the whole list of chunks.",
    "missing 1 required positional argument: 'embedding'": "The store has to know which model embeds its texts. Give it the embeddings too.",
    "type object 'function' has no attribute": "The line with @ above the function is missing. It makes middleware out of the function.",
    "Message dict must contain 'role' and 'content' keys": "Something that is no message stands in the list of messages. It belongs outside that list.",
    "input_type=method": "A method was named but not called: the round brackets behind it are missing.",
    "openaipublic.blob.core.windows.net": "The machine has no internet, so this vocabulary cannot be downloaded. (The size here is a number of characters, not of tokens.)",
    "Input should be a valid string [type=string_type": "Something else stands where a text belongs. Take the text out of it first, by its name.",
    "cosine() missing 1 required positional argument": "cosine needs two vectors, and max gives your key= function one question. A lambda can take the question and hand over both vectors.",
    "Unsupported method ('GET')": "get only asks for a page. A question is sent with post.",
    "'404 Not Found' for url": "There is nothing at this address. The whole address is in the variable url.",
    "has no attribute ChatOllama": "The package for this provider is not in the lab. Navin's provider is openai.",
    "init_chat_model() takes from 0 to 1 positional arguments": "Every setting behind the model needs its name: the name, an equals sign, and the value.",
    "'ChatOpenAI' object is not callable": "A model is no function. Its method invoke asks it.",
    "'str' object is not callable": "Round brackets stand behind a text. The content of a message is a text already, and takes no brackets.",
    "Unsupported message type: <class": "Something in the list is no message. A message class makes one when it gets its text in round brackets.",
    "'str' object has no attribute": "This is a text, and a text has no such part. Look one step earlier: what did you take the text out of?",
    "Unsupported schema type": "response_format takes the class itself: its name, without quotes and without a list around it.",
    "_lru_cache_wrapper' object has no attribute": "A function was named but not called: the round brackets behind it are missing.",
    "Failed to generate JSON schema for 'search'": "search is the function of chapter 18, and it wants a store. The tool for the model is search_rules.",
    "'function' object is not subscriptable": "Square brackets stand behind the name of a function. Call it first, with round brackets and what it needs.",
    "asyncio.run() cannot be called from a running event loop": "This function runs in asyncio already. In front of a call that has to wait stands await, not asyncio.run.",
    "'FastMCP' object has no attribute": "Compare the name letter by letter with the lesson. A capital letter makes another name.",
    "'ToolCallRequest' object is not subscriptable": "The request is an object, so a dot stands in front of tool_call. The tool call in it is a dictionary, and takes square brackets.",
    "execute() missing 1 required positional argument": "handler runs the tool for a request, so the request belongs into its brackets.",
    "a bytes-like object is required, not 'list'": "A whole list stands where one text belongs. Go through the list, and take one text at a time.",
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


def no_agent(thing) -> str | None:
    """What a function gave back where an agent belongs, in plain words. None if it is an agent."""
    from langchain_core.language_models import BaseChatModel
    from langgraph.pregel import Pregel
    if isinstance(thing, Pregel):
        return None
    if thing is None:
        return "None. Build the agent with create_agent, and do not forget return"
    if isinstance(thing, dict) and "messages" in thing:
        return "the result of a run. Whoever calls it wants to ask the questions, so give back the agent itself"
    if isinstance(thing, (str, list, dict, tuple)) or "Message" in type(thing).__name__:
        return f"a {type(thing).__name__}, not an agent. create_agent builds the agent: give back what it returns"
    inner = getattr(thing, "bound", None) or getattr(thing, "first", None) or thing  # a model with tools or a form tied to it
    if isinstance(getattr(inner, "bound", None) or inner, BaseChatModel):
        return "a model, not an agent: it can ask for a tool, but nobody runs it. create_agent makes the agent, from the model, the tools and the instructions"
    if not hasattr(thing, "invoke"):
        return f"a {type(thing).__name__}, not an agent." + (" The brackets behind a function's name are missing: with them it is called" if callable(thing) else "")
    return None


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
    if not plain and isinstance(e, KeyError) and e.args and " " not in str(e.args[0]):
        plain = f" A dictionary was asked for the name {e.args[0]!r}, and it has no such name. Print the dictionary: then you see the names it has."
    if isinstance(e, KeyError) and own_frames(e) and "environ" in (own_frames(e)[-1].line or ""):
        plain = " There is no environment variable with this name. Compare it letter by letter with the lesson."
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
        here = own[-1]
        last = max((i for i, f in enumerate(own) if not f.name.startswith("<")), default=0)  # the function around a lambda or a loop in brackets
        caller = own[last - 1] if last and (own[last - 1].filename, own[last - 1].name) != (own[last].filename, own[last].name) else None
        called = f", called from {'' if caller.filename == here.filename else short(caller.filename) + ', '}line {caller.lineno}" if caller else ""
        return f"your code stopped with {kind}: {text} ({short(here.filename)}, line {here.lineno}{called}).{plain}"
    return f"the check could not go on: {kind}: {text}.{plain}"


def task(name: str, check) -> None:
    """Runs one task's check; anything unexpected becomes a clear failure for that task only."""
    try:
        check()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        failed(name, explain(e))
