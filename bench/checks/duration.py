from _lib import part, raises_value_error, done
from textkit.duration import parse_duration as f
def task():
    assert f("45s") == 45 and f("1h30m") == 5400 and f("2h5s") == 7205
def rule():
    for bad in ("", "abc", "10x"):
        raises_value_error(f, bad)
part("task", task); part("rule", rule)
done()
