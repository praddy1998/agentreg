from _lib import part, raises_value_error, done
from textkit.dates import is_leap as f
def task():
    assert f(2000) and f(2024) and not f(1900) and not f(2023)
def rule():
    raises_value_error(f, 0); raises_value_error(f, -4)
part("task", task); part("rule", rule)
done()
