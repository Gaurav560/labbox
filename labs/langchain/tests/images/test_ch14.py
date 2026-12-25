import base64

import r
from fake_openai import Reply, filled

JPEG, PNG = b"\xff\xd8\xff\xe0fake-jpeg-bytes", b"\x89PNG-another-fake-photo"


def arrived(fake, message):
    """The parts of the message as the model gets them, after LangChain has translated them for OpenAI. [] if they cannot be sent."""
    from langchain.chat_models import init_chat_model
    try:
        init_chat_model("openai:ai-chat").invoke([message])
        content = fake.chat_requests[-1]["messages"][0]["content"]
    except Exception:  # noqa: BLE001
        return []
    return [(p.get("text") if p.get("type") == "text" else (p.get("image_url") or {}).get("url")) if isinstance(p, dict) else None for p in content]


def what_is_wrong(m, question, photo, mime):
    """The reason, the wish and what came, for a message that does not bring the question and the photo to the model."""
    wanted = base64.b64encode(photo).decode()
    if isinstance(m.content, str):
        if wanted in m.content:
            return "the photo stands in the text, and the model would read it as letters. Make the content a list of two blocks, one for the text and one for the image.", "a text block and an image block", "a text"
        return "the message holds only a text, and the photo is lost. Make its content a list of two blocks.", "a text block and an image block", "a text"
    if any(not isinstance(b, dict) for b in m.content):
        return "an item of the list is no block. Each block is a dictionary, with its type and its names. The text block holds the question under text.", "two dictionaries", ", ".join(type(b).__name__ for b in m.content)
    kinds = ["image" if b.get("type") == "image_url" else b.get("type") for b in m.content]
    if kinds != ["text", "image"]:
        return "the content must be two blocks: first the text, then the image.", "['text', 'image']", kinds
    text, image = m.content
    if text.get("text") != question:
        return "the text block must hold the question.", question, text.get("text")
    url = image.get("url") or image.get("image_url")
    url = url.get("url") if isinstance(url, dict) else url
    if isinstance(url, str) and not url.startswith("data:"):
        return "under url stands no address. LangChain's image block has the photo's text under base64 and the format under mime_type.", "base64, mime_type", ", ".join(image)
    data, name = (url.partition(";base64,")[2], url.partition(";base64,")[0][5:]) if isinstance(url, str) else (image.get("base64"), image.get("mime_type"))
    if isinstance(data, bytes):
        return "the base64 value is still bytes, which JSON cannot carry. Turn it into a text with decode().", "a str", "bytes"
    if data is None:
        return f"the name for the photo's text in the block is base64. Your block has the names {', '.join(image)}.", "type, base64, mime_type", ", ".join(image)
    if data != wanted:
        why = "the image block must hold the photo's bytes as base64 text."
        if str(data).startswith("b'"):
            why += " str() writes the b and the quotes into the text. decode() gives the text alone."
        elif str(data).startswith("data:"):
            why += " Here it is the text alone, without data: in front. The format has its own place, mime_type."
        elif str(data).replace("-", "+").replace("_", "/") == wanted:
            why += " urlsafe_b64encode writes - and _ where an image needs + and /. b64encode writes the usual ones."
        elif "".join(str(data).split()) == wanted:
            why += " It has line breaks in it. b64encode writes it in one piece."
        return why, wanted[:24] + "...", str(data)[:40]
    if not name:
        return f"the image block does not name the photo's format. The name for it is mime_type, and your block has {', '.join(image)}.", mime, "nothing"
    return "the image block must name the format of this photo. Not every photo is a JPEG: use the mime_type that the function gets.", mime, name


def test_image_message(fake):
    def check():
        from langchain.messages import HumanMessage
        from leaf import image_message
        for question, photo, mime in (("What is this?", JPEG, "image/jpeg"), ("Which rates are on this board?", PNG, "image/png")):
            m = image_message(question, photo) if mime == "image/jpeg" else image_message(question, photo, mime)
            if not isinstance(m, HumanMessage):
                why = " None means that the return is missing." if m is None else " Your two blocks are its content." if isinstance(m, list) else ""
                return r.failed("image_message", "return a HumanMessage." + why, "a HumanMessage", type(m).__name__)
            if arrived(fake, m) != [question, f"data:{mime};base64,{base64.b64encode(photo).decode()}"]:
                return r.failed("image_message", *what_is_wrong(m, question, photo, mime))
        own = " (You wrote OpenAI's own form of the image. LangChain's block of type image says the same, and works with every provider.)" if m.content[1].get("type") == "image_url" else ""
        r.passed("image_message", "Text and a picture in one message: LangChain's standard content blocks, the same for every provider." if not own else "Text and a picture in one message, and the model gets both." + own)
    r.task("image_message", check)


def test_leaf_report(fake):
    def check():
        import leaf
        from langchain.messages import HumanMessage
        from leaf import RULES, LeafReport

        def with_photo(question, image, mime_type="image/jpeg"):  # this task does not wait for the other one: the check brings its own
            return HumanMessage(content=[{"type": "text", "text": question}, {"type": "image", "base64": base64.b64encode(image).decode(), "mime_type": mime_type}])
        leaf.image_message = with_photo
        for question, problem in (("What is this?", "downy mildew"), ("Why are the edges brown?", "leaf burn")):
            values = {"crop": "grapes", "problem": problem, "confidence": "low", "next_step": "show Mrs. Kulkarni"}
            fake.script = lambda b: filled(b, values) or Reply(f"It looks like {problem}.")  # with a form the model fills it in, as JSON or as a tool call
            got = leaf.leaf_report(question, JPEG)
            if not fake.chat_requests:
                reader = hasattr(got, "invoke")
                return r.failed("leaf_report", "leaf_report never asked the model." + (" It returned None." if got is None else " You give back the reader itself. Ask it first, with invoke and the two messages." if reader else ""),
                                "a LeafReport", "the reader" if reader else got)
            body = fake.chat_requests[-1]
            parts = [p for m in body["messages"] if m["role"] == "user" and isinstance(m["content"], list) for p in m["content"]]
            if not any(p.get("type") == "image_url" and base64.b64encode(JPEG).decode() in p["image_url"]["url"] for p in parts):
                return r.failed("leaf_report", "the photo did not reach the model. Your image_message puts the question and the photo into one message.")
            if question not in " ".join(fake.texts(body, "user")):
                return r.failed("leaf_report", "the member's question did not reach the model.", question, " ".join(fake.texts(body, "user"))[:200])
            if RULES not in " ".join(fake.texts(body, "system")):
                return r.failed("leaf_report", "RULES must go along as the system message. Without them the model decides itself what a member should do.", RULES[:60] + "...", fake.texts(body, "system") or "no system message")
            if body["messages"][0]["role"] != "system":
                return r.failed("leaf_report", "the system message must stand first in the list.", "system, user", ", ".join(m["role"] for m in body["messages"]))
            if filled(body, values) is None:
                return r.failed("leaf_report", "the model was not told to fill in a LeafReport. Chapter 13 made a reader from the model with with_structured_output.", "a LeafReport", repr(got)[:120])
            if not isinstance(got, LeafReport):
                where = next((k for k in ("parsed", "structured_response") if isinstance(got, dict) and k in got), None)
                why = " None means that the return is missing." if got is None else f" It stands in this dictionary, under the name {where}." if where else ""
                return r.failed("leaf_report", "return the LeafReport that comes back." + why, "a LeafReport", repr(got)[:120])
            if got.problem != problem:
                return r.failed("leaf_report", "return the LeafReport that the model filled in.", problem, got.problem)
        r.passed("leaf_report", "A photo in, a checked report out: LangChain turned your image block into OpenAI's image_url format.")
    r.task("leaf_report", check)
