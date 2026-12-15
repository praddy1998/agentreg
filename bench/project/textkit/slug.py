def slugify(text):
    """'Hello World' -> 'hello-world'."""
    out = ""
    for ch in text.lower():
        out += ch if ch.isalnum() else "-"
    return out
