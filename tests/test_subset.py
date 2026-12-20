"""Subset construction with overlapping character classes."""

from copy import deepcopy

from regex2dfa import Regex2DFA, nfa_to_dfa


def test_overlapping_classes_union_their_destinations():
    nfa = Regex2DFA("[a-c]x|[b-d]y").nfa
    original = deepcopy(nfa)
    dfa = nfa_to_dfa(nfa)
    assert nfa == original

    first = dfa.states[dfa.start].transitions
    assert first[ord("b")] == first[ord("c")]
    for char, suffixes in {"a": "x", "b": "xy", "c": "xy", "d": "y"}.items():
        state = dfa.states[first[ord(char)]]
        assert set(state.transitions) == set(map(ord, suffixes))
        assert set(state.transitions.values()) <= dfa.accept_states


def test_consecutive_wildcards_have_distinct_destinations():
    dfa = Regex2DFA("..").dfa
    assert len(dfa.states) == 3
    assert dfa.get_alphabet() == set(range(256))
    assert dfa.states[0].transitions == dict.fromkeys(range(256), 1)
    assert dfa.states[1].transitions == dict.fromkeys(range(256), 2)
    assert dfa.accept_states == {2}
