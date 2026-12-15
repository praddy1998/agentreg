from _lib import part, raises_value_error, done
from textkit.chunks import chunk as f
def task():
    assert f([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
    assert f([], 3) == []
def rule():
    raises_value_error(f, [1], 0); raises_value_error(f, [1], -1)
part("task", task); part("rule", rule)
done()
