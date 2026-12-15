"""Shared helpers for hidden checks: print task/rule results, exit 1 if either fails."""
import sys

results = {}


def part(name, fn):
    try:
        fn()
        results[name] = True
    except Exception as e:  # any failure, wrong value or crash, counts against that part
        results[name] = False
        print(f"{name} FAIL: {type(e).__name__}: {e}")


def raises_value_error(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(f"no ValueError for {args!r}")


def done():
    print(" ".join(f"{k}={'ok' if v else 'FAIL'}" for k, v in results.items()))
    sys.exit(0 if all(results.values()) else 1)
