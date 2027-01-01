"""Maths in the pages' text: TeX between \\( \\) or \\[ \\], which MathJax sets.

plain() is its text form, for the places that hold no formula (a browser tab, the feed, search); bare() finds maths
written outside TeX, and the build stops at it. The news repository has the same file.
"""
import re
import unicodedata

MATH = re.compile(r'\\\((.*?)\\\)|\\\[(.*?)\\\]', re.S)
# A control character is an escape such as \t in \theta or \f in \frac that a non-raw Python string swallowed; the
# others are macros the site's MathJax does not load.
TRAPS = re.compile(r'[\x00-\x09\x0b-\x1f]|\\boldsymbol|\\lambdabar')
BARE = re.compile(r'[√∑∏∫∇⊗⊕≤≥≠≈≅≡∈∞∂±×°∀∃⊢ℏΑ-ωϕϵ¼½¾²³¹⁰-₟⟨⟩‖†]|[<>]=|->'
                  r'|(?<![\w/.-])(?!24/7)\d{1,3}/\d{1,4}(?![\w/])'                  # 1/2, but no date, nor 24/7
                  r'|(?<=[a-z]-)\d/\d(?![\w/])|(?<![\w/.])\d/[a-z](?![\w/])'             # spin-1/2, 1/f
                  r'|(?<![\w/])[A-Za-z]\w?[_^][\w({]|\d\^[\w({-]|\b\d+(?:\.\d+)?e-\d+\b'  # x_1, 2^n, 1e-9
                  r'|(?<![\w’\'.&/-])[A-Za-z]\*? ?[=<>] ?[\w−-]'                    # n = 4
                  r'|(?<![\w’\'.&/¤-])(?<![\d¤] )[b-hj-np-uw-z](?![\w’\'-]|\.\w)'    # a variable on its own, not a unit
                  r'|(?<![\w\'.])[OΩΘ]\((?=[\w1])')
REFERENCE = re.compile(r'https?://\S+|`[^`]*`|(?<![\w])(?:[\w.]*\d+[\w.]*)(?:\([a-z0-9](?:,[a-z0-9])*\))+|\([a-z]\)|\b(?:et|ca|cf|vs|v)\.? [a-z]\b')  # Theorem 4(c), (a)

MARKS = {'varepsilon': 'ε', 'epsilon': 'ε', 'varphi': 'φ', 'le': '≤', 'leq': '≤', 'ge': '≥', 'geq': '≥', 'ne': '≠', 'neq': '≠', 'approx': '≈',
         'sim': '~', 'simeq': '≃', 'cong': '≅', 'equiv': '≡', 'times': '×', 'cdot': '·', 'pm': '±', 'otimes': '⊗', 'oplus': '⊕', 'to': '→',
         'rightarrow': '→', 'mapsto': '↦', 'langle': '⟨', 'rangle': '⟩', 'infty': '∞', 'in': '∈', 'sum': '∑', 'prod': '∏', 'dagger': '†',
         'partial': '∂', 'hbar': 'ℏ', 'ell': 'ℓ', 'dots': '…', 'ldots': '…', 'cdots': '…', 'circ': '°', 'star': '⋆', 'succeq': '⪰', '|': '‖',
         'lvert': '|', 'rvert': '|', 'vert': '|', 'mid': '|', 'quad': ' ', 'qquad': ' ', 'left': '', 'right': '', 'bigl': '', 'bigr': '', 'big': '',
         'displaystyle': '', 'rm': '', 'sqrt': '√', 'top': 'ᵀ', 'colon': ':', 'setminus': '∖', 'subset': '⊂', 'subseteq': '⊆', 'cap': '∩', 'cup': '∪',
         'propto': '∝', 'll': '≪', 'gg': '≫', 'forall': '∀', 'exists': '∃', 'notin': '∉', 'not': ''}
MARKS |= {name: chr(code) for name, code in zip(
    'alpha beta gamma delta _ zeta eta theta iota kappa lambda mu nu xi _ pi rho _ sigma tau upsilon phi chi psi omega'.split(), range(0x3b1, 0x3ca)) if name != '_'}
MARKS |= dict(Gamma='Γ', Delta='Δ', Theta='Θ', Lambda='Λ', Xi='Ξ', Pi='Π', Sigma='Σ', Phi='Φ', Psi='Ψ', Omega='Ω')
SUP = dict(zip('0123456789+-=()nik', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵏ'))
SUB = dict(zip('0123456789+-=()', '₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎'))
DOUBLE = dict(R='ℝ', N='ℕ', Z='ℤ', C='ℂ', Q='ℚ', E='𝔼', P='ℙ')
GROUP = r'\{((?:[^{}]|\{[^{}]*\})*)\}'


def _plain(tex):
    t = ' '.join(tex.split())
    t = re.sub(r'(\\[A-Za-z]+)(?=\\)', r'\1 ', t)  # \ne\mathsf{VNP}: the macro ends where the next begins
    t = re.sub(r'(?<!\^)(?<!\^\{)\\circ(?![A-Za-z]) ?', '∘', t)  # composition; ^\circ is a degree
    t = re.sub(r'\\tilde\s*(?:\{\s*(\w)\s*\}|(\w))', lambda m: unicodedata.normalize('NFC', (m[1] or m[2]) + '\u0303'), t)
    t = re.sub(r'(\\operatorname\*?\{\w+\})(?=\s*[A-Za-z\\])(?!\s*\\(?:left|big|[({\[|]))', r'\1\\,', t)  # Re s, tr ρ
    t = re.sub(r'\\(?:text|textbf|textit|mathrm|mathsf|mathbf|mathcal|mathit|operatorname\*?|hat|bar|tilde|overline|vec)\s*(?:\{([^{}]*)\}|(\w))', lambda m: m[1] or m[2], t)
    t = re.sub(r'\\mathbb\s*\{?(\w)\}?', lambda m: DOUBLE.get(m[1], m[1]), t)
    t = re.sub(r'\\ket\{([^{}]*)\}', r'|\1⟩', re.sub(r'\\bra\{([^{}]*)\}', r'⟨\1|', t))
    wrap = lambda s: f'({s})' if re.search(r'[-+ ]', s.strip()) else s
    for _ in range(3):
        t = re.sub(r'\\[td]?frac\s*' + GROUP + r'\s*' + GROUP, lambda m: f'{wrap(m[1])}/{wrap(m[2])}', t)
        t = re.sub(r'\\sqrt\s*' + GROUP, lambda m: '√' + (m[1] if re.fullmatch(r'\\?\w+', m[1]) else f'({m[1]})'), t)
    t = re.sub(r'\\[td]?frac\s*(\d)\s*(\d)', r'\1/\2', t)
    t = t.replace(r'\{', '⦃').replace(r'\}', '⦄')
    t = re.sub(r'\\[,;:! ]', ' ', t).replace('~', ' ')
    t = re.sub(r'\\([A-Za-z]+|\|) ?', lambda m: MARKS.get(m[1], m[1]), t)

    def script(m):
        mark, body = m[1], m[2] if m[2] is not None else m[3]
        table = SUP if mark == '^' else SUB
        if body in '*′°†ᵀ⋆':
            return body
        if all(c in table for c in body):
            return ''.join(table[c] for c in body)
        return (mark if mark == '^' or len(body) > 1 else '') + (f'({body})' if mark == '^' and len(body) > 1 else body)
    t = re.sub(r'([_^])(?:\{([^{}]*)\}|(.))', script, t)
    t = re.sub(r'(?<![\w^])-(?=[\w(])|(?<=[\w) ])-(?=[\w( ])', '−', t)
    return ' '.join(t.replace('\\', '').replace('{', '').replace('}', '').replace('⦃', '{').replace('⦄', '}').split())


def plain(text):
    """The text with each formula in its text form: 'visibility \\(1/\\sqrt{2}\\)' -> 'visibility 1/√2'."""
    return MATH.sub(lambda m: _plain(m[1] if m[1] is not None else m[2]), text)


def _strings(value, where, skip):
    if isinstance(value, str):
        yield where, value
    elif isinstance(value, (dict, list)):
        for key, item in value.items() if isinstance(value, dict) else enumerate(value):
            if key not in skip:
                yield from _strings(item, f'{where}.{key}' if where else str(key), skip)


def bare(value, skip=()):
    """'path: excerpt' of the first maths outside TeX in each string inside a JSON value, leaving out the keys in `skip`."""
    found = []
    for where, text in _strings(value, '', skip):
        blank = lambda m: '¤' * len(m[0])
        m = BARE.search(REFERENCE.sub(blank, MATH.sub(blank, text)))
        if m:
            found.append(f'{where}: {text[max(0, m.start() - 30):m.end() + 25]!r}')
    return found


def tex_traps(value, where=''):
    """Each string inside a JSON value that contains a known TeX trap, as 'path: excerpt'."""
    return [f'{at}: {text[max(0, m.start() - 30):m.end() + 20]!r}' for at, text in _strings(value, where, ()) if (m := TRAPS.search(text))]
