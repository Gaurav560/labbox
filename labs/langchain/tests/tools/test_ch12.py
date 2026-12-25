import re

import r
from fake_openai import Reply


def test_loan_tool():
    def check():
        from langchain_core.tools import BaseTool
        from member_tools import crop_loan_limit
        if not isinstance(crop_loan_limit, BaseTool):
            return r.failed("loan_tool", "crop_loan_limit is still a plain function. Put @tool on the line above def, so that it becomes a tool object.")
        about = crop_loan_limit.description or ""
        says = " ".join(about.lower().split())  # the docstring is the learner's own text: any words for the three things will do
        if not re.search(r"(?<!\d)(?<!\d[,.])(?:50[ ,._]?000(?!\d)|50[ -]?(?:k|thousand|hazaa?r)\b)|fifty[ -]?thousand|(?:0?\.5|half(?: an?| of an?)?) ?lakh", says):
            return r.failed("loan_tool", "the docstring must tell the model the co-op's rule: Rs 50,000 per acre.", "...(Rs 50,000 per acre).", about)
        if "acre" not in says:
            return r.failed("loan_tool", "the docstring names the 50,000, and not that it counts for each acre. The model would take it for the limit of every loan, whatever a member farms.", "...(Rs 50,000 per acre).", about)
        if not re.search(r"loan|\blone\b|borrow|\blen[dt]|credit|financ|advance|fund|debt|karz", says) and not ("crop" in says and re.search(r"amount|money|limit|max|most|sum\b|get", says)):
            return r.failed("loan_tool", "the docstring must say what the tool gives back: the most crop loan a member can get.", "a sentence about the crop loan", about)
        if not re.search(r"rup[ae]|\brs(?![a-z])|\binr\b|\u20b9", says):
            return r.failed("loan_tool", "the docstring must say in which unit the number comes back: rupees. Without the unit the model has to guess it.", "the unit of the number", about)
        if crop_loan_limit.args.get("acres", {}).get("type") != "number":
            return r.failed("loan_tool", "keep the type hint acres: float, so that the model is told to send a number.", "acres: number", crop_loan_limit.args)
        for acres, want in ((2.5, 125000), (3, 150000), (0.75, 37500)):
            try:
                got = crop_loan_limit.invoke({"acres": acres})
            except NotImplementedError:
                return r.failed("loan_tool", "async in front of def makes a tool that has to be awaited, and Navin's program does not do that. This tool has nothing to wait for: take async away.")
            if got is None:
                return r.failed("loan_tool", "the tool returned None. Is the return missing?", want, None)
            if got != want:
                why = (" The tool gives back a text. A number is wanted; the description names the unit." if isinstance(got, str) else
                       " A part of an acre is lost: multiply first, and make a whole number of the result." if got in (int(acres) * 50000, round(acres) * 50000) else "")
                return r.failed("loan_tool", f"{acres} acres at Rs 50,000 each must give {want:,} rupees.{why}", want, got)
            if not isinstance(got, int):
                return r.failed("loan_tool", "the number is right, but it has a fraction part. The co-op counts whole rupees: turn it into an int.", want, got)
        r.passed("loan_tool", "The docstring became the description, the type hint the schema: that is all the model sees of your function.")
    r.task("loan_tool", check)


def test_member_tool(fake):
    def check():
        import member_tools
        from langchain.agents import create_agent
        from member_tools import MEMBERS, Member, my_storage
        agent = create_agent("openai:ai-chat", tools=[my_storage], context_schema=Member)  # only this tool: the task does not wait for the other one
        added = {"M-300": ("Sunil Gaikwad", 4.0, 12)}  # a member of the check's own
        for member_id, (name, acres, crates) in {**{k: MEMBERS[k] for k in ("M-104", "M-221")}, **added}.items():
            member_tools.MEMBERS[member_id] = (name, acres, crates)
            fake.reset()
            fake.script = lambda b: Reply.tool("my_storage", {}) if len(fake.chat_requests) == 1 else Reply("ok")
            agent.invoke({"messages": [{"role": "user", "content": "I am M-104. How many crates do I have?"}]}, context=Member(member_id))
            sees = fake.chat_requests[0]["tools"][0]["function"]["parameters"].get("properties")
            if sees:
                return r.failed("member_tool", f"the model would fill in {', '.join(sees)} from the conversation, so a member could ask for somebody else's crates. "
                                "my_storage takes the runtime and nothing else.", "no parameters for the model", ", ".join(sees))
            got = next((m["content"] for m in fake.chat_requests[-1]["messages"] if m["role"] == "tool"), None)
            want = f"{name} has {crates} crates in cold storage."
            if got == want:
                continue
            why = f"{member_id} is logged in. Read the id from runtime.context, and take the name and the crates from that member's record."
            if got in ("null", "None", None, ""):
                why = "my_storage returned None. Is the return missing?" + (f" {name} has 0 crates, and an if that asks for the crates is false at 0." if crates == 0 else "")
            elif got.startswith(("[", "(")):
                why = "the whole record came back. Take the name and the crates out of it, and put them into the sentence."
            elif got == "unknown":
                why = "my_storage still says unknown. " + why
            elif "{" in got:
                why = "the curly brackets are still in the sentence. An f in front of the opening quote makes Python fill them in."
            elif str(acres) in got:
                why = "that number is the acres. A record is (name, acres, crates), so the crates stand last."
            elif name in got and any(other[0] in got for other in member_tools.MEMBERS.values() if other[0] != name):
                why = f"{member_id} is logged in, and the answer tells the crates of other members too. One member may read only their own record."
            elif "Ravi" in got and name != "Ravi Patil":
                why = (f"{member_id} is logged in, but the answer is about Ravi. The id must come from runtime.context, not from an id typed into the code, "
                       "and not from the conversation either: there anybody can write \"I am M-104\".")
            elif name in got and str(crates) in got:
                why = "the right record, but not the sentence that the task asks for."
            return r.failed("member_tool", why, want, got)
        r.passed("member_tool", "The app says who is asking, through the context; the model cannot change it, so Ravi never sees Asha's crates.")
    r.task("member_tool", check)
