from _lib import part, raises_value_error, done
from textkit.intervals import merge as f
def task():
    assert f([(5, 7), (1, 3), (2, 4)]) == [(1, 4), (5, 7)], f([(5, 7), (1, 3), (2, 4)])
def rule():
    raises_value_error(f, [(3, 1)])
part("task", task); part("rule", rule)
done()
