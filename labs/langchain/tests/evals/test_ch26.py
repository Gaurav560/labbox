import json

import r
from fake_openai import Reply

RETURN = "pass_rate gives back None: a return is missing."


def test_golden_eval():
    def check():
        from evals import pass_rate

        def rate(answers, golden):
            try:
                return pass_rate(answers, golden)
            except AttributeError as e:
                if "'NoneType' object has no attribute 'lower'" in str(e):
                    raise ValueError("a golden entry has three parts: the question, the phrase, and the rule's file. You took the last one, and it can be None") from e
                raise

        def bad(case, why, want, got):
            return r.failed("golden_eval", f"{case} {why}", want, got)
        # 1. One answer, with its phrase in it
        case = "One answer, and it contains its phrase."
        got = rate(["Go to stand 3, please."], [("Where does the bus stop?", "stand 3", "bus.txt")])
        if got is None:
            return bad(case, RETURN, 1, got)
        if not isinstance(got, (int, float)):
            return bad(case, "pass_rate should give back a number.", 1, f"{got!r}")
        if got == 100:
            return bad(case, "That is a percentage. Give back the share: 1 for all, 0.5 for the half. main.py makes a percentage of it.", 1, got)
        if got == 0:
            return bad(case, "Your function did not find it. The phrase is the second part of a golden entry, and it only has to stand somewhere in the answer. Use the golden set that your function gets.", 1, got)
        if got != 1:
            return bad(case, "Divide by the number of questions in the golden set that your function gets.", 1, got)
        # 2. Capital letters
        for answer, phrase in (("Wait 10 DAYS.", "10 days"), ("It needs the manager's approval.", "Approval")):
            if rate([answer], [("a question", phrase, None)]) != 1:
                return bad(f"The answer is {answer!r} and the phrase is {phrase!r}.", "Capital letters should not count, neither in the answer nor in the phrase.", 1, 0)
        # 3. The phrase of another question
        got = rate(["It leaves at 05:30.", "Go to stand 3."], [("Where does the bus stop?", "stand 3", None), ("When does it leave?", "05:30", None)])
        if got != 0:
            return bad("Two answers, and each one contains the phrase of the other question.", "An answer counts only when its own phrase is in it.", 0, got)
        got = rate(["The bus leaves in 10 minutes. On other days it leaves at 9."], [("How long after spraying?", "10 days", None)])
        if got != 0:
            return bad("The answer has the words 10 and days in it, but not the phrase '10 days'.", "The phrase has to stand in the answer in one piece.", 0, got)
        # 4. Three of four
        case = "4 answers, and 3 of them contain their phrase."
        got = rate(["Wait 10 days.", "It needs the manager's approval.", "It costs Rs 1000.", "Within 3 working days."],
                   [("How long after spraying?", "10 days", None), ("80 crates?", "approval", None), ("What does it cost to join?", "1,000", None), ("When do I get my money?", "3 working days", None)])
        if got is None:
            return bad(case, RETURN, 0.75, got)
        if got == 3:
            return bad(case, "You give back how many there are. The share is that number divided by the number of questions.", 0.75, got)
        if got == 0:
            return bad(case, "Did you divide with two strokes? 3 // 4 is 0, and 3 / 4 is 0.75.", 0.75, got)
        if got == 0.25:
            return bad(case, "Your function stops after the first answer. The return belongs behind the loop, not inside it.", 0.75, got)
        if got == 1:
            return bad(case, "Each answer counts, with its own phrase. 'Rs 1000' does not contain '1,000': the comma belongs to the phrase, and the letters decide here.", 0.75, got)
        if got == 0.8:
            return bad(case, "The share is rounded. Leave it as it comes: main.py rounds when it prints.", 0.75, got)
        if abs(got - 0.75) > 1e-9:
            return bad(case, "Count them, and divide by the number of questions.", 0.75, got)
        r.passed("golden_eval", "\"Rs 1000\" failed the phrase \"1,000\", although it is right. A phrase check costs nothing, and it is strict in its own way.")
    r.task("golden_eval", check)


def test_judge_answer(fake):
    def check():
        from evals import JUDGE, Grade, judge
        for question, answer, rule, grade in [
                ("Can I store 80 crates?", "Yes, at the counter.", "Bookings of more than 50 crates need the manager's approval.", {"correct": False, "reason": "The rule asks for the manager's approval."}),
                ("When do I get my money?", "Within 3 working days.", "Payment reaches the member's account within 3 working days.", {"correct": True, "reason": "It agrees with the rule."})]:
            fake.reset()
            fake.script = lambda b: Reply.tool("Grade", grade) if "Grade" in fake.tool_names(b) else Reply(json.dumps(grade))
            try:
                got = judge(question, answer, rule)
            except KeyError as e:
                if e.args[0] in ("rule", "question", "answer"):
                    return r.failed("judge_answer", f"JUDGE has a place with the name {e.args[0]}, and format got nothing for this name. Give it all three by name: rule=, question= and answer=.")
                raise
            except AttributeError as e:
                if str(e) == "invoke":
                    return r.failed("judge_answer", "Grade is only the form of the answer. You ask the model, and tell it to use this form.")
                raise
            except ValueError as e:
                if type(e).__name__ == "ValidationError" and not fake.chat_requests:
                    return r.failed("judge_answer", "you made an empty Grade yourself. with_structured_output needs the class alone, without round brackets behind it.")
                raise
            if got is None:
                why = "The model was asked, but its grade is lost: the return is missing." if fake.chat_requests else "The model was never asked."
                return r.failed("judge_answer", f"judge gives back None. {why}")
            if not fake.chat_requests:
                return r.failed("judge_answer", "the model was never asked. invoke asks it, and gives back its answer.", "a Grade", type(got).__name__)
            if type(got).__name__ == "AIMessage":
                return r.failed("judge_answer", "judge gives back an AIMessage, a free text. main.py needs a Grade, with correct and reason. Tell the model which form its answer must have, as in chapter 13.", "a Grade", "AIMessage")
            if not isinstance(got, Grade):
                return r.failed("judge_answer", "judge should give back the whole Grade, with correct and reason.", "a Grade", f"{type(got).__name__}: {str(got)[:80]}")
            if len(fake.chat_requests) > 1:
                return r.failed("judge_answer", f"one answer was judged {len(fake.chat_requests)} times, and each time is paid for. Keep the Grade in a variable, print it if you like, and return it.", 1, len(fake.chat_requests))
            sent = " ".join(m["content"] if isinstance(m["content"], str) else json.dumps(m["content"]) for m in fake.chat_requests[0]["messages"])
            for name, text in (("rule", rule), ("question", question), ("answer", answer)):
                if text not in sent:
                    if "{" + name + "}" in sent:
                        return r.failed("judge_answer", f"the judge read {{{name}}}, and not the {name} itself. The places in JUDGE are still empty: format fills them.")
                    return r.failed("judge_answer", f"the judge did not get the {name}. It needs all three: the rule, the question and the answer.")
            if f"Question: {answer}" in sent or f"Answer: {question}" in sent:
                return r.failed("judge_answer", "the question and the answer are exchanged: the judge marks the member's question now. In format each name gets the variable with the same name.",
                                f"Question: {question} Answer: {answer}", f"Question: {answer} Answer: {question}")
            if JUDGE[:40] in sent and JUDGE.format(rule=rule, question=question, answer=answer) not in sent:
                return r.failed("judge_answer", "all three texts reached the judge, but not each in its own place. In format each name gets the variable with the same name.",
                                f"Rule: {rule[:40]}... Question: {question} Answer: {answer}", sent[sent.find("Rule:"):][:200])
            if got.correct is not grade["correct"] or got.reason != grade["reason"]:
                return r.failed("judge_answer", "judge changed the grade. Give it back as the model gave it.", grade, got)
        r.passed("judge_answer", "A second model reads each answer next to the rule, and says why it is right or wrong.")
    r.task("judge_answer", check)
