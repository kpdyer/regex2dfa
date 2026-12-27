"""Regression tests for Thompson alternation fragments."""

import pytest

from regex2dfa import Regex2DFA
from regex2dfa.nfa import EPSILON


def test_character_class_targets_can_be_extended_independently():
    nfa = Regex2DFA("[ab]").nfa
    extra = nfa.new_state()
    nfa.add_transition(nfa.start, ord("a"), extra)

    transitions = nfa.states[nfa.start].transitions
    assert transitions[ord("a")] == {nfa.accept, extra}
    assert transitions[ord("b")] == {nfa.accept}


@pytest.mark.parametrize("pattern", ["a|b|c|d", "a|(b|(c|d))"])
def test_alternation_shares_one_split_and_join(pattern):
    nfa = Regex2DFA(pattern).nfa
    starts = nfa.states[nfa.start].transitions[EPSILON]
    ends = [
        state for state in nfa.states.values()
        if nfa.accept in state.transitions.get(EPSILON, ())
    ]
    assert len(starts) == len(ends) == 4


@pytest.mark.parametrize("pattern, equivalent", [
    ("(a|b|c)d|e|f", "[abc]d|[ef]"),
    ("(a|b|c)+|d|e", "[abc]+|[de]"),
    ("a|b|()|c", "[abc]?"),
    ("(a|b)|(c|d)", "[a-d]"),
])
def test_alternation_preserves_branch_boundaries(pattern, equivalent):
    assert Regex2DFA(pattern).to_att() == Regex2DFA(equivalent).to_att()
