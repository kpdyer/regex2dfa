"""Convert an NFA to a DFA by exploring reachable subsets in breadth-first order."""

from collections import deque

from .dfa import DFA
from .nfa import EPSILON, NFA


def nfa_to_dfa(nfa: NFA) -> DFA:
    """Each DFA state represents an epsilon-closed set of NFA states."""
    dfa = DFA()
    closure = nfa.epsilon_closure
    start = frozenset(closure({nfa.start}))
    dfa.start = dfa.new_state(nfa.accept in start)
    state_map = {start: dfa.start}
    pending = deque([start])

    while pending:
        current = pending.popleft()
        source = state_map[current]

        # Union transitions by character without mutating the NFA's sets.
        moves: dict[int, set[int]] = {}
        for state in current:
            st = nfa.states.get(state)
            if st is None:
                continue
            for char, targets in st.transitions.items():
                if char == EPSILON:
                    continue
                if char in moves:
                    moves[char].update(targets)
                else:
                    moves[char] = targets.copy()

        # Adjacent characters often share a destination (e.g. a byte range).
        # Compute their closure once without sorting or retaining a second map.
        source_transitions = dfa.states[source].transitions
        previous = None
        target = None
        for char, targets in moves.items():
            if target is None or targets != previous:
                destination = frozenset(closure(targets))
                target = state_map.get(destination)
                if target is None:
                    target = dfa.new_state(nfa.accept in destination)
                    state_map[destination] = target
                    pending.append(destination)
                previous = targets
            source_transitions[char] = target

    return dfa
