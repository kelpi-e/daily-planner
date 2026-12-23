"""Counters for the single, threaded diary server."""
from collections import Counter
from threading import Lock
from time import monotonic, process_time

_lock = Lock()
_seconds = Counter()
_count = 0
_last = monotonic()
_cpu = process_time()
_percent = None


def record():
    global _count
    with _lock:
        now = int(monotonic())
        _count += 1
        _seconds[now] += 1
        while next(iter(_seconds)) <= now - 60:
            del _seconds[next(iter(_seconds))]


def snapshot():
    global _last, _cpu, _percent
    with _lock:
        now = monotonic()
        if now - _last >= 1:
            cpu = process_time()
            _percent = round(100 * (cpu - _cpu) / (now - _last), 1)
            _last, _cpu = now, cpu
        minute = sum(n for t,n in _seconds.items() if t > int(now)-60)
        return dict(requests=_count, minute=minute, cpu='…' if _percent is None else f'{_percent:.1f} %')
