"""
AT&T FST format output.
"""

from typing import List
from .dfa import DFA


_LABELS: tuple[str, ...] = tuple(f"{i}\t{i}" for i in range(256))


def _format_literal_chain(literals: list[set[int]]) -> str:
    """Emit the minimal chain for concatenated literals and character classes."""
    if not all(literals):
        return ""  # An empty class makes the entire chain unmatchable.

    # Each position has a distinct remaining length, so no states can merge.
    lines: list[str] = []
    append = lines.append
    labels = _LABELS
    for source, chars in enumerate(literals):
        prefix = f"{source}\t{source + 1}\t"
        ordered = (next(iter(chars)),) if len(chars) == 1 else sorted(chars)
        for char in ordered:
            label = labels[char] if 0 <= char < 256 else f"{char}\t{char}"
            append(f"{prefix}{label}")
    append(str(len(literals)))
    return "\n".join(lines)


def format_att(dfa: DFA) -> str:
    """
    Format a DFA in AT&T FST format.

    Format:
    - Transitions: src<TAB>dst<TAB>input<TAB>output
    - Final states: state_id (one per line, at the end)

    Labels are integer character values (input and output are identical).
    """
    lines: List[str] = []
    append = lines.append
    states = dfa.states
    labels = _LABELS

    # Emit transitions in sorted (state, char) order for deterministic output.
    for state_id in sorted(states):
        transitions = states[state_id].transitions
        if not transitions:
            continue
        if len(transitions) == 1:
            char, target = next(iter(transitions.items()))
            label = labels[char] if 0 <= char < 256 else f"{char}\t{char}"
            append(f"{state_id}\t{target}\t{label}")
            continue
        src_prefix = f"{state_id}\t"
        for char in sorted(transitions):
            target = transitions[char]
            label = labels[char] if 0 <= char < 256 else f"{char}\t{char}"
            append(f"{src_prefix}{target}\t{label}")

    # Output final states
    for state_id in sorted(dfa.accept_states):
        append(str(state_id))

    return '\n'.join(lines)
