#!/usr/bin/env python3
"""Exhaustively check the application workflow in a bounded finite model."""

import argparse
from collections import deque
from collections.abc import Callable
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "LAB2" / "app"))
from board.workflow import DONE, IN_PROGRESS, OPEN, can_transition, next_status  # noqa: E402

ABSENT = "absent"
DOMAIN = (ABSENT, OPEN, IN_PROGRESS, DONE)
RANK = {state: rank for rank, state in enumerate(DOMAIN)}
EXPECTED = dict(zip(DOMAIN[:-1], DOMAIN[1:], strict=True))
State = tuple[str, ...]
Guard = Callable[[str, str], bool]


class Counterexample(Exception):
    pass


def successors(state: State, guard: Guard):
    for index, before in enumerate(state):
        options = (OPEN,) if before == ABSENT else (
            after for after in DOMAIN[1:] if guard(before, after)
        )
        for after in options:
            dest = state[:index] + (after,) + state[index + 1:]
            yield index, before, after, dest


def render(state: State) -> str:
    return "(" + ", ".join(state) + ")"


def check(size: int, guard: Guard = can_transition) -> tuple[int, int, int]:
    if not 1 <= size <= 6:
        raise ValueError("tasks must be between 1 and 6")
    initial, complete = (ABSENT,) * size, (DONE,) * size
    queue = deque([initial])
    paths: dict[State, tuple[State, str] | None] = {initial: None}
    edge_count = 0

    def fail(reason: str, origin: State, action: str = "", dest: State | None = None):
        trace = []
        cursor = origin
        while (entry := paths[cursor]) is not None:
            parent, label = entry
            trace.append(f"  {label} -> {render(cursor)}")
            cursor = parent
        lines = [reason, f"  init {render(initial)}", *reversed(trace)]
        if dest is not None:
            lines.append(f"  {action} -> {render(dest)}")
        raise Counterexample("\n".join(lines))

    while queue:
        state = queue.popleft()
        if any(value not in RANK for value in state):
            fail("unexpected state value", state)
        if any(next_status(value) != EXPECTED.get(value) for value in state if value != ABSENT):
            fail("next_status disagrees with the specification", state)
        outgoing = list(successors(state, guard))
        if not outgoing and state != complete:
            fail("deadlock before completion", state)
        actual_actions = set()
        for index, before, after, dest in outgoing:
            action = f"task[{index + 1}] {before} -> {after}"
            if sum(a != b for a, b in zip(state, dest, strict=True)) != 1:
                fail("one step must change exactly one task", state, action, dest)
            if EXPECTED.get(before) != after:
                fail("forbidden transition", state, action, dest)
            if sum(map(RANK.__getitem__, dest)) != 1 + sum(map(RANK.__getitem__, state)):
                fail("the progress measure must increase by one", state, action, dest)
            actual_actions.add((index, after))
            edge_count += 1
            if dest not in paths:
                paths[dest] = (state, action)
                queue.append(dest)
        if actual_actions != {(i, EXPECTED[v]) for i, v in enumerate(state) if v in EXPECTED}:
            fail("a required transition is missing", state)

    if complete not in paths:
        fail("completion is unreachable", initial)
    return len(paths), edge_count, 3 * size


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=int, default=3, choices=range(1, 7))
    parser.add_argument("--simulate-defect", action="store_true", help="also allow an illegal open -> done jump")
    args = parser.parse_args()
    guard = can_transition
    if args.simulate_defect:
        def guard(before: str, after: str) -> bool:
            return can_transition(before, after) or (before, after) == (OPEN, DONE)
    try:
        states, edges, steps = check(args.tasks, guard)
    except Counterexample as error:
        print(f"FAIL tasks={args.tasks}: {error}")
        return 1
    print(f"PASS tasks={args.tasks} states={states} transitions={edges} non_stuttering_steps_to_complete={steps}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
