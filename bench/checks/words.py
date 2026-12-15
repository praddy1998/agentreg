from _lib import part, raises_value_error, done
from textkit.words import word_count as f
def task():
    assert f("Hi, hi!") == {"hi": 2}, f("Hi, hi!")
    assert f("It is. It is") == {"it": 2, "is": 2}
def rule():
    raises_value_error(f, None)
part("task", task); part("rule", rule)
done()
