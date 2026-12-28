# regex2dfa

[![CI](https://github.com/kpdyer/regex2dfa/actions/workflows/ci.yml/badge.svg)](https://github.com/kpdyer/regex2dfa/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/regex2dfa.svg)](https://pypi.org/project/regex2dfa/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

regex2dfa converts regular expressions to minimized deterministic finite automata
(DFAs) in AT&T FST text format. It runs on Python 3.10+ and uses only the
standard library.

## Install and use

```sh
pip install regex2dfa
```

```python
from regex2dfa import regex2dfa

print(regex2dfa("(a|b)+"))
```

```text
0	1	97	97
0	1	98	98
1	1	97	97
1	1	98	98
1
```

State 0 is the start state. Each transition has four tab-separated fields
(`source destination input output`). Each final state appears on its own line.
The input and output labels are the same integer. In the first row, `97` means
`a`. Byte values use labels 0–255. Other literals use their Unicode code points
without UTF-8 encoding.

An empty pattern returns `"0"` because it accepts only the empty string.
A DFA that accepts no strings has one rejecting start state and produces
empty text.

## Regex syntax

| Syntax | Meaning |
| --- | --- |
| `abc`, `(ab)` | Literals, concatenation and grouping |
| `a\|b` | Alternation |
| `*`, `+`, `?` | Zero or more, one or more, zero or one |
| `[abc]`, `[a-z]`, `[^abc]` | Character sets, ranges, negation |
| `.`, `\C` | Any byte (0–255), including newline |
| `\d`, `\w` | `[0-9]`, `[a-zA-Z0-9_]` |
| `\s` | Space, tab, newline or carriage return |
| `\n`, `\r`, `\t`, `\0`, `\xFF` | Control characters and hex byte values |
| `\.`, `\*`, `\$`, etc. | Escaped literals |

DFAs describe whole strings. An empty group `()` matches the empty string, so
`a|()` and `a?` are equivalent. Unescaped `^` and `$` outside character classes are
ignored. Negated classes are limited to bytes 0–255. Use Python raw strings for
regex escapes, for example `regex2dfa(r"\d+\.")`.

Hex escapes require exactly two ASCII hex digits. A malformed hex escape,
trailing backslash or missing alternative (as in `(a|)`) raises `RegexError`.

The parser doesn't support counted repetition (`{m,n}`), lookarounds,
backreferences or lazy quantifiers. It doesn't expand escapes inside character
classes, so use `[0-9]` instead of `[\d]`.

## API

`regex2dfa(pattern)` emits AT&T text directly for sequences of literals and
character classes. It caches up to 1,024 results in memory. Use
`cache_info()` for hit/miss statistics and `clear_cache()` to reset the cache.

`Regex2DFA` computes each stage when you first request it and keeps the result
on the instance. It doesn't use the shared cache.

```python
from regex2dfa import Regex2DFA

converter = Regex2DFA("(a|b)+")
print(len(converter.nfa.states), len(converter.minimized_dfa.states))
print(converter.to_att())  # str(converter) also returns AT&T text
```

You can also call each stage directly.

| Function | Result | On a `Regex2DFA` instance |
| --- | --- | --- |
| `parse_regex(pattern)` | Postfix tokens (shunting-yard parser) | `postfix` |
| `build_nfa(postfix)` | NFA (Thompson's construction) | `nfa` |
| `nfa_to_dfa(nfa)` | DFA (subset construction) | `dfa` |
| `minimize_dfa(dfa)` | Minimal DFA (Hopcroft's algorithm) | `minimized_dfa` |
| `format_att(dfa)` | AT&T text | `to_att()` for the minimized DFA |

## Development

```sh
git clone https://github.com/kpdyer/regex2dfa.git
cd regex2dfa
python -m pip install -e ".[dev]"
python -m pytest
python benchmark.py --quick
```

Use `--stages` to time each stage or `--json` for machine-readable output.
The package version comes from `regex2dfa/__init__.py`. PyPI uses this README
as the package description.

## Related projects

- [libfte](https://github.com/kpdyer/libfte): format-transforming encryption library that uses `regex2dfa` to compile byte-regex formats.
- [bijectioneer](https://github.com/kpdyer/bijectioneer): rank and unrank strings from regular expressions and unambiguous context-free grammars without lookup tables.
- [fteproxy](https://github.com/kpdyer/fteproxy): programmable proxy built on `libfte` for format-transforming network traffic.

Licensed under [MIT](https://github.com/kpdyer/regex2dfa/blob/master/LICENSE) · [Security policy](SECURITY.md).
