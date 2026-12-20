"""Regression tests for partial DFAs and canonical state numbering."""

import pytest

from regex2dfa import Regex2DFA, format_att, minimize_dfa, regex2dfa
from regex2dfa.dfa import DFA


def test_empty_character_class_never_matches():
    assert regex2dfa("a[]") == ""
    assert regex2dfa("a[]|b") == regex2dfa("b")


def test_undefined_target_behaves_like_a_missing_transition():
    dfa = DFA()
    start = dfa.new_state(is_accept=True)
    dfa.add_transition(start, ord("a"), 99)
    assert format_att(minimize_dfa(dfa)) == "0"


@pytest.mark.parametrize("unreachable_accept", [False, True])
def test_empty_language_keeps_one_rejecting_start(unreachable_accept):
    dfa = DFA()
    start = dfa.new_state()
    other = dfa.new_state()
    dfa.add_transition(start, ord("a"), other)
    dfa.add_transition(other, ord("b"), start)
    if unreachable_accept:
        dfa.new_state(is_accept=True)

    result = minimize_dfa(dfa)
    assert result.start == 0
    assert set(result.states) == {0}
    assert result.states[0].transitions == {}
    assert not result.accept_states
    assert format_att(result) == ""


def test_dead_transitions_are_equivalent_to_missing_transitions():
    # After 'a' or 'b', only 'c' leads to acceptance. The 'x' path is dead.
    dfa = DFA()
    trap = dfa.new_state()
    left, right = dfa.new_state(), dfa.new_state()
    end = dfa.new_state(is_accept=True)
    dfa.start = dfa.new_state()
    dfa.add_transition(dfa.start, ord("a"), left)
    dfa.add_transition(dfa.start, ord("b"), right)
    dfa.add_transition(left, ord("c"), end)
    dfa.add_transition(right, ord("c"), end)
    dfa.add_transition(left, ord("x"), trap)
    dfa.add_transition(trap, ord("x"), trap)

    assert format_att(minimize_dfa(dfa)) == regex2dfa("[ab]c")


def test_numbering_follows_labels_in_breadth_first_order():
    assert regex2dfa("zy|ab") == (
        "0\t1\t97\t97\n0\t2\t122\t122\n1\t3\t98\t98\n2\t3\t121\t121\n3"
    )


def test_accepting_prefixes_can_have_different_continuations():
    dfa = Regex2DFA(r"(\d\d\d|\d\d|\d)").minimized_dfa
    assert len(dfa.states) == 4
    assert dfa.accept_states == {1, 2, 3}
    assert not dfa.states[3].transitions


def test_missing_transitions_distinguish_accepting_states():
    dfa = Regex2DFA("z+.w?").minimized_dfa
    state = dfa.start
    for char in "zzz":
        state = dfa.states[state].transitions[ord(char)]
    assert state in dfa.accept_states
