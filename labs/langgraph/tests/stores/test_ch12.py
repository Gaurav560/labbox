import json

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
