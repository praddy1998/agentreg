def to_roman(n):
    """Integer to Roman numeral."""
    out = ""
    for value, sym in [(1000, "M"), (500, "D"), (100, "C"), (50, "L"), (10, "X"), (5, "V"), (1, "I")]:
        while n >= value:
            out += sym
            n -= value
    return out
