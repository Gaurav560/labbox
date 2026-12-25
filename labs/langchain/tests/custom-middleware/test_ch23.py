import r
from fake_openai import Reply
from langchain.agents.middleware import dynamic_prompt


def test_member_prompt(fake):
    def check():
        from agent import SYSTEM, Member, navin_agent
        agent = navin_agent()
        for member in (Member("M-104", "Ravi", "Marathi"), Member("M-221", "Asha", "English"), Member("M-300", "Sunil", "Hindi")):
            fake.script = lambda b: Reply("ok")
            try:
                agent.invoke({"messages": [{"role": "user", "content": "hello"}]}, context=member)
            except Exception as e:  # noqa: BLE001
                if "validation errors for SystemMessage" in str(e):
                    return r.failed("member_prompt", "member_prompt gives back None: the return is missing." if "input_value=None" in str(e) else
                                    "member_prompt should give back one text, the whole prompt. LangChain makes the message of it.")
                raise
            got = " ".join(" ".join(fake.texts(fake.chat_requests[-1], "system")).split())
            want = f"{SYSTEM} You are talking to {member.name}. Answer in {member.language}."
            if got == want:
                continue
            who = f"{member.name} asks, and {member.name}'s language is {member.language}."
            tail = lambda text: "... " + text[-75:]  # noqa: E731
            if got == SYSTEM:
                return r.failed("member_prompt", f"{who} The prompt is still the same for every member.", tail(want), tail(got))
            if r.without_f(got):
                return r.failed("member_prompt", f"{who} {r.NO_F.capitalize()}", tail(want), tail(got))
            if SYSTEM not in got:
                return r.failed("member_prompt", f"{who} The prompt should begin with SYSTEM, the rules that hold for every member.", want[:75] + " ...", got[:75] + " ...")
            if "Member(" in got:
                return r.failed("member_prompt", f"{who} The whole member stands in the prompt. Take only the name and the language out of it.", tail(want), tail(got))
            if member.name != "Ravi" and "talking to Ravi" in got and member.name in got:
                return r.failed("member_prompt", f"{who} The sentences for Ravi, who asked before, are still in the prompt: SYSTEM itself was changed. Give back a new text, and leave SYSTEM as it is.", tail(want), tail(got))
            if member.name == "Sunil" and member.name not in got:
                return r.failed("member_prompt", f"{who} He is a new member, and the prompt speaks of somebody else. Make both sentences from member.name and member.language, and they fit everybody.", tail(want), tail(got))
            if member.name not in got:
                return r.failed("member_prompt", f"{who} The name is missing in the prompt.", tail(want), tail(got))
            if member.language not in got.replace(SYSTEM, ""):
                return r.failed("member_prompt", f"{who} The language is not in the prompt. If it stands there as a fixed word, every member gets the same one.", tail(want), tail(got))
            if got.replace(" ", "") == want.replace(" ", ""):
                return r.failed("member_prompt", f"{who} A space is missing between two sentences.", tail(want), tail(got))
            return r.failed("member_prompt", f"{who} The two sentences after SYSTEM are not the ones of the task.", tail(want), tail(got))
        r.passed("member_prompt", "One agent, and a prompt made for each member: Ravi gets Marathi, Asha gets English.")
    r.task("member_prompt", check)


@dynamic_prompt
def plain_prompt(request):
    return "You are Navin."


def test_audit_tools(fake, monkeypatch):
    def check():
        import agent as own
        runs, real = [], own.storage_cost.func

        def counted(crates, days):
            runs.append((crates, days))
            return real(crates, days)
        monkeypatch.setattr(own.storage_cost, "func", counted)
        monkeypatch.setattr(own, "member_prompt", plain_prompt)  # this task does not depend on the other one
        agent = own.navin_agent()
        book = own.AUDIT
        own.AUDIT.clear()  # a line at the bottom of the file may have asked something already
        fake.script = lambda b: (Reply(tools=[("storage_cost", {"crates": 25, "days": 8}), ("mandi_price", {"crop": "onion"})])
                                 if len(fake.chat_requests) == 1 else Reply("Rs 400 and Rs 1,850."))
        try:
            agent.invoke({"messages": [{"role": "user", "content": "What does storing 25 crates for 8 days cost, and what is the onion rate?"}]},
                         context=own.Member("M-221", "Asha", "English"))
        except Exception as e:  # noqa: BLE001
            if "Unsupported message type" in str(e) and "NoneType" not in str(e):
                return r.failed("audit_tools", "audit_tools has to give back exactly what handler(request) gives, a ToolMessage. Let the handler run the tool: it knows how.")
            if "Unsupported message type: <class 'NoneType'>" in str(e):
                if runs:
                    return r.failed("audit_tools", "the tool ran, but audit_tools gave back nothing, and the run stopped. The return in front of handler(request) is missing.")
                return r.failed("audit_tools", "audit_tools gave back nothing, and the tool never ran. End with return handler(request), as the file did at the start.")
            if "must be followed by tool messages" in str(e):
                return r.failed("audit_tools", "audit_tools has to give back exactly what handler(request) gives, a ToolMessage. The model cannot use anything else.")
            raise
        if len(runs) != 1:
            return r.failed("audit_tools", "the model asked for storage_cost once. Each time you call handler(request), the tool runs again. With a booking that would be two bookings.", "1 run", f"{len(runs)} runs")
        want = ["M-221 storage_cost {'crates': 25, 'days': 8}", "M-221 mandi_price {'crop': 'onion'}"]
        got = list(own.AUDIT)
        if not got:
            return r.failed("audit_tools", "Asha's question used two tools, and AUDIT is still empty.", want[0], "nothing")
        if any(not isinstance(line, str) for line in got):
            return r.failed("audit_tools", "each line of the audit log is one text. Put the three parts into one f-string.", want[0], repr(got[0]))
        if len(got) != 2:
            why = " An equals sign puts a new list in the place of the old one, and the older lines are gone. append adds a line." if own.AUDIT is not book else " Each call gets one line." if len(got) > 2 else ""
            return r.failed("audit_tools", "Asha's question used two tools, so AUDIT needs two new lines." + why, 2, len(got))
        if sorted(got) != sorted(want):
            line = got[0] if "storage_cost" in got[0] or "storage_cost" not in got[1] else got[1]
            if r.without_f(line):
                return r.failed("audit_tools", r.NO_F, want[0], line)
            if "Member(" in line:
                return r.failed("audit_tools", "the whole member stands in the line. The auditor needs only the id, member_id.", want[0], line)
            if "M-221" not in line:
                return r.failed("audit_tools", "the line does not say for whom the tool ran. The id is in the context of the run, request.runtime.context.", want[0], line)
            if "'id':" in line:
                return r.failed("audit_tools", "the whole tool call stands in the line. Take its name and its args.", want[0], line)
            return r.failed("audit_tools", "a line is the member's id, the name of the tool and its arguments, with one space between them.", want[0], line)
        own.AUDIT.clear()
        fake.script = lambda b: Reply.tool("mandi_price", {"crop": "garlic"}) if len(fake.chat_requests) == 1 else Reply("We do not trade garlic.")
        try:
            agent.invoke({"messages": [{"role": "user", "content": "What is the garlic rate?"}]}, context=own.Member("M-104", "Ravi", "Marathi"))
        except ValueError:
            pass  # the co-op has no rate for garlic: the tool fails, and without ToolErrorMiddleware the run stops
        if len(own.AUDIT) == 1 and own.AUDIT[0].endswith("mandi_price {'crop': 'garlic'}") and not own.AUDIT[0].startswith("M-104"):
            return r.failed("audit_tools", "now Ravi (M-104) asked, and the line names another member. Take the id from request.runtime.context each time.", "M-104 mandi_price {'crop': 'garlic'}", own.AUDIT[0])
        if own.AUDIT != ["M-104 mandi_price {'crop': 'garlic'}"]:
            return r.failed("audit_tools", "Ravi asked for garlic, the tool failed, and AUDIT has no line about it. Write the line before the tool runs: the auditor wants to see attempts too.", "M-104 mandi_price {'crop': 'garlic'}", own.AUDIT or "nothing")
        r.passed("audit_tools", "Every tool call is on record, with who asked, also when the tool fails. And no tool was changed for it.")
    r.task("audit_tools", check)
