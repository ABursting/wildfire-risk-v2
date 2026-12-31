"""Run independent pieces of a calculation on several processors at once."""
from __future__ import annotations

import multiprocessing

_fn = None      # set just before the workers start, so that they inherit it (and all its data)


def _call(item):
    return _fn(item)


def fork_map(fn, items, workers: int):
    """``[fn(x) for x in items]`` in ``workers`` processes, in order. Forked workers share the
    parent's memory instead of copying it, so only the results are sent back. The result must not
    depend on the split: random numbers have to be tied to the item, not to the worker."""
    global _fn
    if workers <= 1:
        yield from map(fn, items)
        return
    _fn = fn
    try:
        with multiprocessing.get_context("fork").Pool(workers) as pool:
            yield from pool.imap(_call, items)
    finally:
        _fn = None
