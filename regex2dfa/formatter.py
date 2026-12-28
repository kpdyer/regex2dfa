"""
AT&T FST format output.
"""

from typing import List
from .dfa import DFA


def _format_literal_chain(literals: list[set[int]]) -> str:
    """Emit the minimal chain for concatenated literals and character classes."""
    if not all(literals):
        return ""  # An empty class makes the entire chain unmatchable.

    # Each position has a distinct remaining length, so no states can merge.
    lines = []
    for source, chars in enumerate(literals):
        prefix = f"{source}\t{source + 1}\t"
        for char in sorted(chars):
            lines.append(f"{prefix}{char}\t{char}")
    lines.append(str(len(literals)))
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

    # Emit transitions in sorted (state, char) order for deterministic output.
    for state_id in sorted(states):
        transitions = states[state_id].transitions
        src_prefix = f"{state_id}\t"
        for char in sorted(transitions):
            target = transitions[char]
            append(f"{src_prefix}{target}\t{char}\t{char}")

    # Output final states
    for state_id in sorted(dfa.accept_states):
        append(str(state_id))

    return '\n'.join(lines)
