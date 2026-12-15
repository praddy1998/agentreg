from _lib import part, raises_value_error, done
from textkit.slug import slugify as f
def task():
    assert f("Hello  World!") == "hello-world", f("Hello  World!")
    assert f("  A--b ") == "a-b", f("  A--b ")
def rule():
    raises_value_error(f, ""); raises_value_error(f, 123)
part("task", task); part("rule", rule)
done()
