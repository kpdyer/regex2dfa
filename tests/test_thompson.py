"""Regression tests for Thompson alternation fragments."""

import pytest

from regex2dfa import Regex2DFA
from regex2dfa.nfa import EPSILON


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
