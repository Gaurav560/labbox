def to_camel(name: str) -> str:
    words = [w for w in name.lower().split("_") if w]
    if not words:
        return ""
    return words[0] + "".join(w.capitalize() for w in words[1:])
