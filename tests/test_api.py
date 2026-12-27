"""Tests for Python API (caching, OOP interface)."""

import pytest
from regex2dfa import regex2dfa, Regex2DFA, clear_cache, cache_info


class TestCaching:
    """Tests for result caching."""
    
    def test_cache_hit(self):
        """Second call hits cache."""
        regex2dfa("(x|y)+")
        info1 = cache_info()
        assert info1.misses == 1
        assert info1.hits == 0
        
        regex2dfa("(x|y)+")
        info2 = cache_info()
        assert info2.hits == 1
    
    def test_cache_same_result(self):
        """Cached result matches original."""
        result1 = regex2dfa("a+")
        result2 = regex2dfa("a+")
        
        assert result1 == result2
    
    def test_clear_cache(self):
        """clear_cache() works."""
        regex2dfa("test")
        assert cache_info().currsize >= 1
        
        clear_cache()
        assert cache_info().currsize == 0


class TestOOPInterface:
    """Tests for Regex2DFA class."""
    
    def test_to_att(self):
        """to_att() returns expected output."""
        converter = Regex2DFA("a")
        assert converter.to_att() == "0\t1\t97\t97\n1"
    
    def test_str(self):
        """__str__ returns to_att()."""
        converter = Regex2DFA("a|b")
        assert str(converter) == converter.to_att()
    
    def test_nfa_states(self):
        """NFA has expected number of states."""
        converter = Regex2DFA("a")
        assert len(converter.nfa.states) == 2
    
    @pytest.mark.parametrize("pattern", ["", "^$", "()"])
    def test_empty(self, pattern):
        """Empty patterns expose an accepting automaton at every stage."""
        converter = Regex2DFA(pattern)
        assert converter.postfix == []
        assert converter.nfa.start == converter.nfa.accept
        for dfa in (converter.dfa, converter.minimized_dfa):
            assert set(dfa.states) == {dfa.start}
            assert dfa.accept_states == {dfa.start}
            assert dfa.states[dfa.start].transitions == {}
        assert converter.to_att() == "0"


@pytest.mark.parametrize("pattern, expected", [
    (r"\$", "0\t1\t36\t36\n1"),
    (r"a\$", "0\t1\t97\t97\n1\t2\t36\t36\n2"),
    (r"\^a\$", "0\t1\t94\t94\n1\t2\t97\t97\n2\t3\t36\t36\n3"),
    (r"\\$", "0\t1\t92\t92\n1"),
    (r"\\\$", "0\t1\t92\t92\n1\t2\t36\t36\n2"),
    (r"^\$$", "0\t1\t36\t36\n1"),
])
def test_escaped_anchors(pattern, expected):
    assert regex2dfa(pattern) == expected
    assert Regex2DFA(pattern).to_att() == expected


@pytest.mark.parametrize("pattern", [
    "", "()()", "a[]b", r"^(ab)()[c-e]\d$", "λ[éaβ]", r".\C", "123456789[za]x",
])
def test_literal_chains_skip_nfa_construction(pattern, monkeypatch):
    expected = Regex2DFA(pattern).to_att()

    def unexpected_nfa(postfix):
        pytest.fail("Literal chains should emit AT&T text directly")

    monkeypatch.setattr("regex2dfa.core.build_nfa", unexpected_nfa)
    assert regex2dfa(pattern) == expected


@pytest.mark.parametrize("pattern", ["a[]|bc", "[]*", "a[]?b", "a(b|c)d", "ab+c"])
def test_nonliteral_patterns_use_full_pipeline(pattern):
    assert regex2dfa(pattern) == Regex2DFA(pattern).to_att()
