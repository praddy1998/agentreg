from _lib import part, raises_value_error, done
from textkit.stats import median as f
def task():
    assert f([1, 2, 3, 4]) == 2.5 and f([5]) == 5 and f([3, 1, 2]) == 2
def rule():
    raises_value_error(f, [])
part("task", task); part("rule", rule)
done()
