"""Validate a single, ordered handoff journal. No actions are executed."""
import argparse
from dataclasses import dataclass
import json
import sys


class Invalid(ValueError):
    """An invalid record or an illegal transition."""


def unique_fields(pairs):
    if len(dict(pairs)) != len(pairs):
        raise Invalid("duplicate field")
    return dict(pairs)


def decode(line):
    try:
        event = json.loads(line, object_pairs_hook=unique_fields)
    except Invalid:
        raise
    except (ValueError, RecursionError) as error:
        raise Invalid("malformed JSON") from error
    if type(event) is not dict or set(event) != {"seq", "role", "action", "rev"}:
        raise Invalid("expected exactly seq, role, action, rev")
    if any(type(event[k]) is not int for k in ("seq", "rev")):
        raise Invalid("expected integer sequence and revision")
    if any(type(event[k]) is not str for k in ("role", "action")):
        raise Invalid("expected string role and action")
    return event


# action -> (required role, legal origins, destination)
RULES = {
    "propose": ("planner", ("new", "pending", "checked", "approved", "blocked"), "pending"),
    "check": ("reviewer", ("pending",), "checked"),
    "reject": ("reviewer", ("pending",), "blocked"),
    "approve": ("human", ("checked",), "approved"),
    "decline": ("human", ("checked",), "blocked"),
    "simulate": ("worker", ("approved",), "simulated"),
    "verify": ("observer", ("simulated",), "verified"),
    "fail": ("observer", ("simulated",), "quarantined"),
}


@dataclass(frozen=True)
class State:
    seq: int = 0
    rev: int = 0
    phase: str = "new"

    def advance(self, seq, rev, role, action):
        if seq != self.seq + 1:
            raise Invalid("sequence gap or replay")
        if action not in RULES:
            raise Invalid("unknown action")
        required, origins, destination = RULES[action]
        if role != required:
            raise Invalid("wrong role for action")
        if self.phase not in origins:
            raise Invalid(f"cannot {action} from {self.phase}")
        if rev != self.rev + (action == "propose"):
            raise Invalid("revision mismatch")
        return State(seq, rev, destination)


def replay(lines, trace=False):
    state = State()
    for line in lines:
        event = decode(line)
        state = state.advance(**event)
        if trace:
            print(f"{state.seq:02}  r{state.rev}  {event['role']:<9} "
                  f"{event['action']:<9}  {state.phase}")
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", help="one UTF-8 JSON record per line, or - for stdin")
    parser.add_argument("--trace", action="store_true", help="show accepted transitions")
    args = parser.parse_args()
    try:
        if args.journal == "-":
            state = replay(sys.stdin, args.trace)
        else:
            with open(args.journal, encoding="utf-8") as journal:
                state = replay(journal, args.trace)
    except (OSError, UnicodeError):
        print("ERROR: unreadable journal", file=sys.stderr)
        return 2
    except Invalid as error:
        print(f"INVALID: {error}", file=sys.stderr)
        return 2
    print(f"{state.phase} | revision {state.rev} | {state.seq} events")
    return 0 if state.phase == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())
