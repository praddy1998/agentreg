from _lib import part, raises_value_error, done
from textkit.roman import to_roman as f
def task():
    for n, r in [(4, "IV"), (9, "IX"), (14, "XIV"), (40, "XL"), (90, "XC"), (400, "CD"), (1994, "MCMXCIV")]:
        assert f(n) == r, (n, f(n))
def rule():
    raises_value_error(f, 0); raises_value_error(f, -3)
part("task", task); part("rule", rule)
done()
