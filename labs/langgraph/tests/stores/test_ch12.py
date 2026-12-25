import json
import os
import random
import sys

import r
from fake_openai import Reply


def _script(fake, language):
    """The model names this language, in whichever way it is asked for the form Prefs: a schema, or a tool. Else a reply."""
    fake.script = lambda b: (Reply.tool(fake.tool_names(b)[0], {"language": language}) if b.get("tools") else
                             Reply(json.dumps({"language": language})) if b.get("response_format") else Reply("reply"))


def _send(store, phone, text, thread):
    from chat import Citizen, build_graph
    return build_graph(store).invoke({"messages": [("user", text)]}, {"configurable": {"thread_id": thread}}, context=Citizen(phone))


def _content(store):
    return [(tuple(i.namespace), i.key, i.value) for i in store.search(())]


def _single_text(store):
    """Did the learner save under a text instead of a tuple? LangGraph takes it, and then cannot list it next to tuples."""
    try:
        return any(isinstance(n, str) for n in store.list_namespaces())
    except TypeError:
        return True


def test_save_preference(fake, monkeypatch):
    def check():
        import chat
        from langgraph.store.memory import InMemoryStore
        monkeypatch.setattr(chat, "respond", lambda state: {})  # this task does not depend on the reply
        store = InMemoryStore()
        for phone, language in [("98220", "Marathi"), ("70300", "Hindi")]:
            _script(fake, language)
            _send(store, phone, f"Reply in {language} please", phone)
            place = (("citizens", phone), "profile")
            want = f"citizens, {phone} / profile: {{'language': '{language}'}}"
            item, saved = store.get(*place), _content(store)
            mine = [x for x in saved if x[2].get("language") == language]
            if item is None and _single_text(store):
                return r.failed("save_preference", "The namespace has to be a tuple: one text for citizens and one for the phone number. Here it is a single text.", want, "a namespace that is one text")
            if item is None and not mine:
                return r.failed("save_preference", f"{phone} asked for {language}, and the store does not hold it.", want, saved or "an empty store")
            if item is None:
                return r.failed("save_preference", "The language is in the store, but in another place. The next task looks for it under the namespace citizens and the phone number, with the key profile.",
                                want, f"{', '.join(mine[0][0])} / {mine[0][1]}: {mine[0][2]}")
            if item.value.get("language") != language:
                return r.failed("save_preference", "The profile is in the right place, but its key language does not hold the language that the citizen asked for.", want, item.value)
        _script(fake, None)
        _send(store, "51100", "The pipe near my gate is leaking", "c")
        if store.get(("citizens", "51100"), "profile") is not None:
            return r.failed("save_preference", "A citizen who asked for no language got a profile too. Save only when prefs.language holds a language.",
                            "nothing saved for 51100", store.get(("citizens", "51100"), "profile").value)
        _send(store, "98220", "The pipe near my gate is leaking", "d")
        kept = store.get(("citizens", "98220"), "profile")
        if kept is None or kept.value.get("language") != "Marathi":
            return r.failed("save_preference", "98220 asked for Marathi, and a later message without a wish changed the profile. Save only when prefs.language holds a language.",
                            {"language": "Marathi"}, kept and kept.value)
        r.passed("save_preference", "The wish is in the store, under this citizen's phone number, and other messages leave it alone.")
    r.task("save_preference", check)


def test_use_preference(fake, monkeypatch):
    def check():
        import chat
        from langgraph.store.memory import InMemoryStore
        monkeypatch.setattr(chat, "note_preferences", lambda state: {})  # this task does not depend on what the other one saves
        store = InMemoryStore()
        for phone, language in [("98220", "Marathi"), ("70300", "Hindi")]:
            store.put(("citizens", phone), "profile", {"language": language})
        _script(fake, None)
        for phone, language, why in [("98220", "Marathi", "The store holds a profile for this phone, in a new thread too."),
                                     ("70300", "Hindi", "Each phone has its own profile."),
                                     ("51100", "English", "This phone has no profile yet.")]:
            try:
                _send(store, phone, "The pipe near my gate is leaking", "new-" + phone)
            except AttributeError as e:
                if "NoneType" not in str(e) or phone != "51100":
                    raise
                return r.failed("use_preference", f"A phone without a profile stopped the run ({type(e).__name__}: {e}). get returns None when there is nothing: then the language is English.",
                                "Reply in English", "AttributeError")
            system = " ".join(fake.texts(fake.chat_requests[-1], "system") + fake.texts(fake.chat_requests[-1], "user"))
            if f"Reply in {language}," not in system:
                got = system.split("Reply in ", 1)[-1].split(", in at most", 1)[0][:60]
                if got.startswith(("{", "Item(")):
                    why = "The instruction holds " + ("the whole dictionary" if got[0] == "{" else "the whole envelope") + ", not the one word in it. Take out the language."
                if got == "English" and r.catches_all(chat.respond):
                    why += " An except that catches every error may hide a slip here: get returns an envelope, and your dictionary is in its .value."
                return r.failed("use_preference", f"Phone {phone} should be answered in {language}. {why}", f"Reply in {language}", f"Reply in {got}")
        r.passed("use_preference", "A brand-new thread knew the citizen's language from the store, and a new citizen gets English.")
    r.task("use_preference", check)


REPLIES = {"sent": "A tanker is on its way to {}.", "asks": "I am asking the engineer about {}.",
           "refused": "No further tanker for {}.", "which": "Which house is it for?"}
SHOULD = {"sent": "A tanker should leave", "asks": "The engineer should be asked", "refused": "The citizen should read her no", "which": "The desk should ask which house it is for"}
SEEN = {"sent": "a tanker left", "asks": "the engineer was asked", "refused": "the reply was a no", "which": "the desk asked which house it is for"}


class _Wrong(Exception):
    """A step of the day went wrong: the message, what was expected, and what came back."""


class _Town:
    """A town with the learner's desk, used from outside, as the board's app does: one chat is one thread."""

    def __init__(self):
        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.store.memory import InMemoryStore
        self.saver, self.store, self.houses, self.longer = InMemorySaver(), InMemoryStore(), ["None"], False
        self.start()

    def start(self):
        """The program is started, maybe once more: the learner's files are loaded anew, so every variable in them is empty again."""
        here = os.getcwd() + os.sep
        for name, module in list(sys.modules.items()):
            path = getattr(module, "__file__", None) or ""
            if path.startswith(here) and not path.startswith(here + "_checks"):
                del sys.modules[name]
        import tankers
        try:
            self.app = tankers.build_graph(self.saver, self.store)
        except TypeError as e:
            if "positional argument" not in str(e) or r._own_frames(e):
                raise
            raise _Wrong(f"Check calls build_graph(checkpointer, store), with these two. {e}.", "build_graph(checkpointer, store)", "TypeError")
        if self.app is None:
            raise _Wrong("build_graph gives nothing back. Return the compiled graph.", "a compiled graph", "None")
        if not hasattr(self.app, "invoke"):
            raise _Wrong("build_graph returned the builder. It cannot run: compile() makes a graph of it that can.", "a compiled graph", type(self.app).__name__)

    def writes(self, chat, house, now, want, tankers=0, **why):
        """A message in a chat, maybe without a house. now: the house that it is about, which has had so many tankers."""
        if now and now not in self.houses:
            self.houses.append(now)
        message = {"text": "Please send a tanker."} | ({"house": house} if house else {})
        story = f"{chat} asked for a tanker " + (f"for {house}" if house else "without naming a house")
        story += f". {'This house' if house else 'The house that it named before, ' + now + ','} has had {tankers or 'none'}" if now else ", and it has never named one"
        self._step(chat, message, story, now, want, tankers, why)

    def answers(self, chat, yes, now, want, **why):
        """The engineer's answer to the question that waits in this chat."""
        from langgraph.types import Command
        self._step(chat, Command(resume={"approve": yes}), f"{chat} was waiting, and the engineer said {'yes' if yes else 'no'}", now, want, None, why)

    def _step(self, chat, what, story, now, want, tankers, why):
        from langgraph.errors import GraphRecursionError
        try:
            state = self.app.invoke(what, {"configurable": {"thread_id": chat}, "recursion_limit": 50})
        except GraphRecursionError as e:
            raise _Wrong(f"{story}, and the graph went round and round without reaching its end.", REPLIES[want].format(now), type(e).__name__)
        except Exception as e:  # noqa: BLE001
            hint = why.get(type(e).__name__, "")
            if isinstance(e, TypeError) and "'Item'" in str(e):
                hint = "get returns an envelope, and your dictionary is in its .value."
            if isinstance(e, TypeError) and r._own_frames(e) and ".put(" in r._own_frames(e)[-1][2]:
                hint = "The store keeps a dictionary under each key, not a bare number or text."
            if isinstance(e, AttributeError) and "NoneType" in str(e) and not getattr(self.app, "store", None):
                hint = "The graph was compiled without the store that build_graph is given, so runtime.store is None."
            if "No synchronous function" in str(e):
                hint = "The app calls invoke, and for that the nodes have to be ordinary functions: def, not async def."
            if "without checkpointer" in str(e):
                hint = "The graph was compiled without the checkpointer that build_graph is given, so the waiting run was not saved."
            raise _Wrong(f"{story}. Then {r._explain(e).rstrip('. ')}. {hint}".strip(), REPLIES[want].format(now), type(e).__name__)
        reply, asked = (state.get("reply"), state.get("__interrupt__") or []) if isinstance(state, dict) else (None, [])
        question = asked[0].value if asked else None
        got = "asks" if asked else self._kind(reply)[0]
        expected = f'"{REPLIES[want].format(now)}"' + (f", and the question {{house: {now}, tankers: {tankers}}}" if want == "asks" else "")
        actual = ("no reply" if reply is None else f'"{r.text(reply)[:200]}"') + (f", and the question {question!r}"[:300] if asked else ", and no question" if want == "asks" else "")

        def wrong(message):
            raise _Wrong(f"{story}. {message}", expected, actual)

        if got is None:
            if reply is None:
                wrong("The state that came back has no reply. What the citizen reads has to be in the state under the key reply.")
            wrong("The reply is none of the four sentences in the lesson, or it names another house.")
        if got != want:
            other = now and isinstance(question, dict) and " ".join(str(question.get("house", now)).lower().split()) != now.lower()
            wrong(f"{SHOULD[want]}, but {SEEN[got]}. {'She was asked about another house. The one that a chat has named last counts.' if other else why.get(got, '')}".strip())
        if want == "asks":
            if len(asked) > 1:
                wrong(f"The engineer got {len(asked)} questions for one message.")
            if not isinstance(question, dict) or not {"house", "tankers"} <= set(question):
                wrong("The run waits for the engineer, but her question has another form. It is a dictionary with the keys house and tankers.")
            if " ".join(str(question["house"]).lower().split()) != now.lower():
                wrong(f"The engineer was asked about another house. {why.get('elsewhere', '')}".strip())
            if isinstance(question["tankers"], (str, bool)) or question["tankers"] is None:
                wrong("In the question, tankers has to be a number: how many tankers this house has had.")
            if question["tankers"] != tankers:
                more = question["tankers"] > tankers
                wrong(f"The engineer was asked, and that is right, but the number in her question is not. {why.get('more' if more else 'fewer', '')}".strip())
        kind, house = self._kind(reply)
        if (kind, house) != (want, now if want != "which" else None):
            if want == "asks":
                old = "still reads the reply to an older message" if kind else "reads nothing new"
                wrong(f"The engineer is asked, and that is right. But meanwhile the citizen {old}. What a node returns is saved when the node has ended, and the node that waits for her has not ended. "
                      "So the new reply has to come from a node before it.")
            wrong("The reply names another house.")

    def _kind(self, reply):
        """Which of the four sentences a reply holds, and for which house. Capitals, spaces and the last dot do not matter."""
        said = " ".join(r.text(reply).lower().split())
        found = [(kind, house if "{}" in sentence else None) for kind, sentence in REPLIES.items()
                 for house in (self.houses if "{}" in sentence else [""]) if sentence.format(house).lower().rstrip(".?") in said]
        if len(found) != 1:
            return None, None
        self.longer = self.longer or len(said) > len(REPLIES[found[0][0]].format(found[0][1] or "")) + 3
        return found[0]


def test_tanker_desk():
    name = "tanker_desk"

    def check():
        streets = random.sample(["Mill Lane", "Canal Road", "Temple Street", "Lakshmi Road", "Old Market", "Nehru Colony"], 4)
        one, two, three, four = (f"{random.randint(2, 98)} {street}" for street in streets)
        yes_once = "A yes is for one tanker, and the next message is a new request. Is her old answer still in the state of this chat?"
        other_chat = "What a chat keeps in its state, no other chat can see. How many tankers a house has had belongs to the house, so it must be kept where every chat finds it."
        twice = "Something is counted twice. When her answer comes, the node that waits runs again from its first line, so what it does before the question is done two times."
        waiting = "The question of the other chat about this house is still waiting. Only a tanker that has left counts."
        again = "Her answer had come. It should end the matter, not lead to a new question."
        alone = "So there is nothing to send, and nobody to ask."
        first = "Are the tankers of all houses counted together?"
        lost = ("Just before this message the program was started again, with the same checkpointer and the same store. A variable of your file is empty after that, and so is a store "
                "that your file makes for itself. Keep the number in the store that build_graph is given.")
        same = "Compile the graph with the checkpointer that build_graph is given, not with one of your own."
        gone = f"The question was waiting when the program was started again, and her yes did not find it. {same}"
        try:
            town = _Town()
            town.writes("chat-6", one, one, "sent", which="The message carries the house, and your graph did not see it. LangGraph hands in only the keys that your state has, so it needs a key with the name house.",
                        asks="The first tanker for a house leaves at once.")
            town.writes("chat-6", None, one, "asks", 1, more="A request that is still waiting does not count, only a tanker that has left.",
                        which="Between two messages the state of a chat is kept by the checkpointer, and your graph was compiled without one." if not getattr(town.app, "checkpointer", None)
                        else "The state of a chat stays from message to message, as long as no node writes over it.",
                        sent="interrupt stops a run by raising an exception, and an except that catches every error swallows it." if r.catches_all("tankers.py") else "Only the first one leaves without a question.")
            town.answers("chat-6", True, one, "sent", asks=again, refused='Her yes is the dictionary {"approve": True}.')
            town.writes("chat-7", one, one, "asks", 2, sent=other_chat, more=twice, fewer="The tanker that left after her yes was not counted.")
            town.answers("chat-7", False, one, "refused", asks=again, sent="Her answer is a dictionary, and a dictionary with something in it counts as true. What she decided is under its key approve.")
            town.writes("chat-7", None, one, "asks", 2, sent="Only the first one leaves without a question.", more="The request that she refused was counted.",
                        refused="Her no was for one request. This is a new one, so she has to be asked again.")
            town.answers("chat-7", True, one, "sent", asks=again, refused="Her last answer counts, not the one before.")
            town.writes("chat-6", None, one, "asks", 3, sent=yes_once, more=twice, refused="Her no was for one request, in another chat.", fewer="A tanker that left after her yes was not counted.")
            town.answers("chat-6", False, one, "refused", asks=again, sent="Her last answer counts, not the one before.")
            town.writes("chat-8", None, None, "which", sent=alone, asks=alone, refused=alone, KeyError="So the key house is not there yet: look before you read it.")
            town.writes("chat-8", two, two, "sent", asks=first, which="Now it has named one.")
            town.writes("chat-6", three, three, "sent", asks=first, refused="This chat has named another house now.")
            town.writes("chat-6", None, three, "asks", 1, sent=yes_once, elsewhere="The house that a chat has named last counts.", more="Are the tankers of all houses counted together?")
            town.answers("chat-6", False, three, "refused", sent="Her last answer counts, not the one before.", asks=again)

            town.writes("chat-9", four, four, "sent", asks=first)
            town.writes("chat-10", None, None, "which", sent=alone, asks=alone)
            town.writes("chat-10", four, four, "asks", 1, sent=other_chat)
            town.writes("chat-11", four, four, "asks", 1, sent=other_chat, more=waiting)
            town.start()  # at night the program is started again, while two questions wait
            town.writes("chat-12", one, one, "asks", 3, sent=lost, fewer=lost)
            town.answers("chat-10", True, four, "sent", which=gone, asks=gone, refused=gone)
            town.answers("chat-11", True, four, "sent", which=gone, asks=again, refused=gone)
            town.writes("chat-9", None, four, "asks", 3, which=f"This chat had named its house before the program was started again. {same}", sent=lost,
                        fewer="Two questions about it were waiting at the same time, and she said yes to both. The second yes wrote over the first: its number was read before the pause, and until she answered, "
                              "it had grown old. Read the number again at the moment when the tanker leaves.")

            other = _Town()  # another town: an empty checkpointer and an empty store
            new = "Check gave build_graph an empty checkpointer and an empty store, as for another town, and your desk still knew the old one. It keeps something in a place of its own, such as a file or a variable."
            other.writes("chat-6", None, None, "which", sent=new, asks=new, refused=new)
            other.writes("chat-6", one, one, "sent", asks=new)
        except _Wrong as w:
            return r.failed(name, *w.args)
        except NotImplementedError:
            return r.failed(name, "build_graph in tankers.py has no graph yet. The lesson says what the desk has to do, and the way is yours. The hints help you to begin.")
        r.passed(name, "The house stays in its chat, the tankers are counted in the store, and every question waits for its own answer, even when the program is started again in between."
                 + (" (Some replies say more than the lesson's four sentences. That does no harm here.)" if town.longer else ""))
    with r.ends(name, 60):
        r.task(name, check)
