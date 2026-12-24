import base64
import json

import r
from fake_openai import Reply

JPEG, PNG = b"\xff\xd8\xff\xe0fake-jpeg-bytes", b"\x89PNG-another-fake-photo"


def test_image_message():
    def check():
        from langchain.messages import HumanMessage
        from leaf import image_message
        for question, photo, mime in (("What is this?", JPEG, "image/jpeg"), ("Which rates are on this board?", PNG, "image/png")):
            m = image_message(question, photo) if mime == "image/jpeg" else image_message(question, photo, mime)
            if not isinstance(m, HumanMessage):
                return r.failed("image_message", "return a HumanMessage." + (" None means that the return is missing." if m is None else ""), "a HumanMessage", type(m).__name__)
            blocks = m.content if isinstance(m.content, list) else []
            kinds = [b.get("type") for b in blocks if isinstance(b, dict)]
            if not blocks:
                return r.failed("image_message", "the message holds only a text, and the photo is lost. Make its content a list of two blocks.", "a text block and an image block", "a text")
            if "image_url" in kinds:
                return r.failed("image_message", "that is OpenAI's own form of an image. Use LangChain's block of type image, which works with every provider.", "type image", "type image_url")
            if kinds != ["text", "image"]:
                return r.failed("image_message", "the content must be two blocks: first the text, then the image.", "['text', 'image']", kinds)
            text, image = blocks
            if text.get("text") != question:
                return r.failed("image_message", "the text block must hold the question.", question, text.get("text"))
            data = image.get("base64")
            if isinstance(data, bytes):
                return r.failed("image_message", "the base64 value is still bytes, which JSON cannot carry. Turn it into a text with decode().", "a str", "bytes")
            if data is None and "data" in image:
                return r.failed("image_message", "the name for the photo's text in the block is base64.", "base64", ", ".join(image))
            if data != base64.b64encode(photo).decode():
                got = str(data)[:40]
                return r.failed("image_message", "the image block must hold the photo's bytes as base64 text.", base64.b64encode(photo).decode()[:24] + "...", got)
            if image.get("mime_type") != mime:
                return r.failed("image_message", "the image block must name the format of this photo. Not every photo is a JPEG: use the mime_type that the function gets.", mime, image.get("mime_type"))
        r.passed("image_message", "Text and a picture in one message: LangChain's standard content blocks, the same for every provider.")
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
            fake.script = lambda b: Reply(json.dumps({"crop": "grapes", "problem": problem, "confidence": "low", "next_step": "show Mrs. Kulkarni"}))
            got = leaf.leaf_report(question, JPEG)
            if not fake.chat_requests:
                return r.failed("leaf_report", "leaf_report never asked the model." + (" It returned None." if got is None else ""), "a LeafReport", got)
            body = fake.chat_requests[-1]
            parts = [p for m in body["messages"] if m["role"] == "user" and isinstance(m["content"], list) for p in m["content"]]
            if not any(p.get("type") == "image_url" and base64.b64encode(JPEG).decode() in p["image_url"]["url"] for p in parts):
                return r.failed("leaf_report", "the photo did not reach the model. Your image_message puts the question and the photo into one message.")
            if question not in " ".join(fake.texts(body, "user")):
                return r.failed("leaf_report", "the member's question did not reach the model.", question, " ".join(fake.texts(body, "user"))[:200])
            if fake.texts(body, "system") != [RULES]:
                return r.failed("leaf_report", "RULES must go along as the system message. Without them the model decides itself what a member should do.", RULES[:60] + "...", fake.texts(body, "system") or "no system message")
            if body["messages"][0]["role"] != "system":
                return r.failed("leaf_report", "the system message must stand first in the list.", "system, user", ", ".join(m["role"] for m in body["messages"]))
            if (body.get("response_format") or {}).get("type") != "json_schema":
                return r.failed("leaf_report", "the model was not told to fill in a LeafReport. Chapter 13 made a reader from the model with with_structured_output.", "a LeafReport", repr(got)[:120])
            if not isinstance(got, LeafReport):
                return r.failed("leaf_report", "return the LeafReport that comes back." + (" None means that the return is missing." if got is None else ""), "a LeafReport", repr(got)[:120])
            if got.problem != problem:
                return r.failed("leaf_report", "return the LeafReport that the model filled in.", problem, got.problem)
        r.passed("leaf_report", "A photo in, a checked report out: LangChain turned your image block into OpenAI's image_url format.")
    r.task("leaf_report", check)
