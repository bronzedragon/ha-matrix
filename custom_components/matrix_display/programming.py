"""Pure time-budgeted programming. No Home Assistant or renderer dependencies."""
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json


@dataclass(frozen=True)
class Program:
    collection: str
    display: str
    start: datetime
    end: datetime

    @property
    def seconds(self):
        return int(self.end.timestamp() - self.start.timestamp())


def at(instant, seconds):
    """Use elapsed seconds, including across a local DST transition."""
    return datetime.fromtimestamp(instant.timestamp() + seconds, instant.tzinfo)


def remaining(end, now):
    return end.timestamp() - now.timestamp()


def make_plan(items, catalog, mode, seed=""):
    """Choose an operating window, not a playlist, and fingerprint its inputs.

    Priority and protected Hybrid windows retain exclusive playback.
    Weighted and unprotected Hybrid windows mix eligible collections.
    Overlapping operating windows are never combined.
    """
    items = [i for i in items if i["name"] in catalog and i["weight"] > 0]
    if not items:
        return None
    protected = [i for i in items if i["protected"]]
    exclusive = mode == "Priority" or (mode == "Hybrid" and bool(protected))
    if exclusive:
        pool = [max(protected if mode == "Hybrid" else items,
                    key=lambda i: (i["priority"], i["key"]))]
    else:
        def window(i):
            return i["key"].split(":", 2)[:2]
        reference = max(items, key=lambda i: (i["start"].timestamp(), i["key"]))
        pool = [i for i in items if window(i) == window(reference)]
    pool.sort(key=lambda i: i["key"])
    start = max((i["start"] for i in pool), key=datetime.timestamp)
    end = min((i["end"] for i in pool), key=datetime.timestamp)
    weights = {i["name"]: i["weight"] for i in pool}
    key_data = [seed, mode, start.isoformat(), end.isoformat(),
                [(i["key"], i["protected"], i["weight"], catalog[i["name"]]) for i in pool]]
    key = sha256(json.dumps(key_data, sort_keys=True).encode()).hexdigest()
    return {"key": key, "name": pool[0]["name"] if len(pool) == 1 else mode + " programming",
            "window": pool[0]["window"], "start": start, "end": end,
            "protected": any(i["protected"] for i in pool), "weights": weights}


def build_programs(plan, catalog, *, start=None, previous=None, aired=None):
    """Interleave ordered collection queues using weighted virtual midpoints.

    For a collection with consumed seconds C, next duration D and weight W,
    its next airtime midpoint is (C + D/2)/W. Choose the lowest midpoint.
    This spreads small collections through the block without confusing slot
    count with airtime. Only the tail may be shortened to fit the window.
    """
    start = plan["start"] if start is None else start
    end = plan["end"]
    weights = {n: Fraction(str(w)) for n, w in plan["weights"].items()
               if w > 0 and catalog.get(n)}
    queues = {n: deque(catalog[n]) for n in weights}
    spent = defaultdict(int, aired or {})
    result = []
    capacity = int(remaining(end, start))
    if capacity <= 0 or not queues:
        return result
    elapsed = 0
    while elapsed < capacity:
        room = capacity - elapsed
        # Avoid repeating shared artwork if the collection has another slot.
        # Swap the first two queue positions rather than discarding a program.
        for q in queues.values():
            if len(q) > 1 and q[0][0] == previous and q[1][0] != previous:
                q[0], q[1] = q[1], q[0]
        fits = [n for n, q in queues.items() if q[0][1] <= room]
        options = fits or list(queues)
        def score(n):
            duration = min(queues[n][0][1], room)
            # Deterministic order for ties, independent of dictionary ordering.
            tie = sha256((plan["key"] + n).encode()).hexdigest()
            return (Fraction(2 * spent[n] + duration) / weights[n], tie)
        name = min(options, key=score)
        if queues[name][0][0] == previous:
            # Avoid an immediate duplicate from another collection when that
            # alternative is already owed airtime. Do not destroy the ratio
            # when a high-weight collection contains only one display.
            total_spent = sum(spent.values())
            total_weight = sum(weights.values())
            alternatives = [n for n in options if queues[n][0][0] != previous
                            and spent[n] * total_weight < total_spent * weights[n]]
            if alternatives:
                name = min(alternatives, key=score)
        display, seconds = queues[name].popleft()
        queues[name].append((display, seconds))
        duration = min(seconds, room)
        if duration <= 0:
            raise ValueError("Program duration must be positive")
        first = at(start, elapsed)
        elapsed += duration
        last = end if elapsed == capacity else at(start, elapsed)
        result.append(Program(name, display, first, last))
        spent[name] += duration
        previous = display
    return result


def current_index(programs, now):
    instant = now.timestamp()
    return next((i for i, p in enumerate(programs)
                 if p.start.timestamp() <= instant < p.end.timestamp()), None)


def airtime(programs):
    result = defaultdict(int)
    for p in programs:
        result[p.collection] += p.seconds
    return dict(result)


def skip_program(programs, index, now, plan, catalog):
    """Advance immediately, shift the remaining lineup and fill its freed tail.

    Preserve played history and the upcoming order; never extend the window.
    This edit is in-memory and the base schedule is reproducible on restart.
    """
    current = programs[index]
    now = max(current.start, min(now, current.end, key=datetime.timestamp), key=datetime.timestamp)
    result = list(programs[:index])
    if remaining(now, current.start) >= 1:
        result.append(Program(current.collection, current.display, current.start, now))
    cursor = now
    for p in programs[index + 1:]:
        if remaining(plan["end"], cursor) <= 0:
            break
        stop = at(cursor, min(p.seconds, remaining(plan["end"], cursor)))
        result.append(Program(p.collection, p.display, cursor, stop))
        cursor = stop
    if remaining(plan["end"], cursor) >= 1:
        result.extend(build_programs(plan, catalog, start=cursor,
                                     previous=result[-1].display if result else current.display,
                                     aired=airtime(result)))
    return result
