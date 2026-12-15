import re


def parse_duration(text):
    """Parse '1h30m', '45s', '2h' into seconds."""
    total = 0
    for num, unit in re.findall(r"(\d+)([hms])", text):
        total += int(num) * {"h": 3600, "m": 60}[unit]
    return total
