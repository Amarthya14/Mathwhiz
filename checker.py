"""Symbolic step checker: the LLM reads, SymPy judges.

Each step is a SymPy-style string, e.g. "2*x**2 - 5*x - 3 = 0" or "x = 3 or x = -1/2".
A step is "valid" if it has the same solution set (for equations) or the same value
(for expressions) as the step before it. The first invalid step is where thinking broke.
"""
import re
import sympy as sp
from sympy.parsing.sympy_parser import (
    parse_expr, standard_transformations, implicit_multiplication_application, convert_xor,
)

TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)


TRIG = re.compile(r"(?<![a-z])(sin|cos|tan|cot|sec|csc)\s*(\^\s*\d|\*\*\s*\d|[²³])?\s*(\([^()]*\)|\d+(?:\.\d+)?\s*°?)")


def _trig(match) -> str:
    """Textbook trig → SymPy: "tan²45°" / "tan^2(45°)" → "tan(45°)**2", "sin 30°" → "sin(30°)"."""
    name, power, arg = match.groups()
    arg = arg[1:-1] if arg.startswith("(") else arg
    power = {"²": "2", "³": "3"}.get(power, (power or "").lstrip("^*").strip())
    return f"{name}({arg})" + (f"**{power}" if power else "")


def _clean(s: str) -> str:
    s = TRIG.sub(_trig, s.replace("cosec", "csc"))  # before ² is replaced below, so tan²45° stays one unit
    s = s.strip().replace("−", "-").replace("×", "*").replace("÷", "/").replace("²", "**2").replace("³", "**3")
    s = s.replace("√", "sqrt").replace("π", "pi").replace("==", "=")
    s = s.replace("°", "*pi/180")  # sin(30°) → sin(30*pi/180): SymPy works in radians
    s = s.lstrip("= ")  # students often start a line with "= ...", which just continues the line above
    # Units after a number ("7 cm", "308 cm²") aren't maths: remove them. Single letters like m are
    # left alone, because in algebra "5m" means 5 × m.
    s = re.sub(r"(?<=[\d)])\s*(cm|mm|km|kg|min|hrs?|rs|sq)\b(\s*(\*\*|\^)\s*[23])?", "", s, flags=re.I)
    return s


def _parse(s: str):
    return parse_expr(_clean(s), transformations=TRANSFORMS, evaluate=True)


def parse_step(step: str):
    """Return ('eq', [Eq,...]) or ('expr', expr). Raises on failure."""
    s = _clean(step)
    parts = [p for p in re.split(r"\bor\b|,|;", s) if p.strip()]
    if all("=" in p for p in parts):
        eqs = []
        for p in parts:
            l, r = p.split("=", 1)
            eqs.append(sp.Eq(_parse(l), _parse(r)))
        return "eq", eqs
    return "expr", _parse(s)


def _symbols(eqs):
    syms = set()
    for e in eqs:
        syms |= e.free_symbols
    return sorted(syms, key=str)


def solution_set(eqs):
    """Union of solution sets of the (OR-ed) equations, in their single variable."""
    syms = _symbols(eqs)
    if len(syms) != 1:
        return None
    x = syms[0]
    sols = set()
    for e in eqs:
        for v in sp.solve(e, x):
            sols.add(sp.nsimplify(sp.simplify(v)))
    return x, sols


def _same_value(u, v) -> bool:
    """Exactly equal, OR a sensible approximation like NCERT's π = 22/7, √2 ≈ 1.41, 1/3 ≈ 0.33.

    Approximation is only allowed when the true value isn't a plain fraction (it has π or a root)
    or the student wrote a decimal. So 99 vs 100 is still WRONG, but 154 vs 49π is fine.
    """
    u, v = sp.sympify(u), sp.sympify(v)
    if sp.simplify(u - v) == 0:
        return True
    if u.free_symbols or v.free_symbols:
        return False
    inexact = any(not x.is_Rational or x.has(sp.Float) for x in (u, v))
    if not inexact:
        return False
    fu, fv = complex(sp.N(u)), complex(sp.N(v))
    return abs(fu - fv) <= 0.01 * max(1.0, abs(fu))  # within 1%


def _same_sets(a: set, b: set) -> bool:
    if len(a) != len(b):
        return False
    return all(any(_same_value(x, y) for y in b) for x in a)


def _value_of(kind, value):
    """The number a line stands for: "22*7" → 154, "A = 154" → 154. None if it isn't a plain value."""
    if kind == "expr":
        return None if value.free_symbols else value
    if len(value) == 1 and value[0].lhs.is_Symbol and not value[0].rhs.free_symbols:
        return value[0].rhs
    return None


def equivalent(a: str, b: str):
    """True / False if decidable, None if SymPy can't decide (fall back to the LLM)."""
    try:
        ka, va = parse_step(a)
        kb, vb = parse_step(b)
    except Exception:
        return None
    try:
        if ka == "expr" and kb == "expr":
            return _same_value(va, vb)
        if ka == "eq" and kb == "eq":
            sa, sb = solution_set(va), solution_set(vb)
            if sa is None or sb is None:
                return None
            return _same_sets(sa[1], sb[1])
        # "A = 22/7*7*7" next to just "22*7": compare the values
        va, vb = _value_of(ka, va), _value_of(kb, vb)
        if va is not None and vb is not None:
            return _same_value(va, vb)
        return None
    except Exception:
        return None


def first_wrong_step(steps):
    """steps[0] should be the question as given. Returns (index, verdicts)."""
    verdicts = []
    for i in range(1, len(steps)):
        verdicts.append(equivalent(steps[i - 1], steps[i]))
    for i, v in enumerate(verdicts, start=1):
        if v is False:
            return i, verdicts
    return None, verdicts


def correct_answer(question: str):
    """Correct answer (set of roots, or simplified value) so we can block it from hints."""
    try:
        k, v = parse_step(question)
        if k == "eq":
            if len(v) == 1 and v[0].lhs.is_Symbol and v[0].rhs.is_Number and _written_simply(question.split("=", 1)[1]):
                return None  # "r = 7" is a given value, not what the question asks: let the AI judge
            r = solution_set(v)
            return r[1] if r else None
        return {sp.simplify(v)}
    except Exception:
        return None


def _written_simply(text: str) -> bool:
    """Is the answer written in its simplest form? "3/2" yes; "2*(1/2) + 1/2" or "22*7" not yet.
    Compares the number of operations as written with the number after simplifying."""
    written = parse_expr(_clean(text), transformations=TRANSFORMS, evaluate=False)
    return sp.count_ops(written) <= sp.count_ops(sp.simplify(_parse(text)))


def is_solved(line: str, answer):
    """True if the line is a finished answer matching the correct answer:
    "x = 3 or x = -1/2" for "solve" questions, or just "3/2" / "5 + 2√6" for "evaluate" questions.
    None if SymPy can't tell (word problems etc.)."""
    if not answer:
        return None
    try:
        kind, value = parse_step(line)
        if kind == "expr":  # an "evaluate" question: the line must be the simplified value itself
            target = sp.simplify(list(answer)[0])
            if value.free_symbols:
                return False
            return _same_value(value, target) and _written_simply(line)
        if not all(e.lhs.is_Symbol and not e.rhs.free_symbols for e in value):
            return False
        right_sides = [part.split("=", 1)[1] for part in re.split(r"\bor\b|,|;", _clean(line)) if "=" in part]
        return _same_sets({e.rhs for e in value}, set(answer)) and all(_written_simply(r) for r in right_sides)
    except Exception:
        return None


def leaks_answer(text: str, answer) -> bool:
    """Does a hint reveal the final answer? Checks for every root written as 'x = value'."""
    if not answer:
        return False
    t = text.replace(" ", "")
    hits = 0
    for v in answer:
        forms = {str(v), sp.latex(v), str(sp.N(v, 4)).rstrip("0").rstrip(".")}
        if any(re.search(r"=\s*" + re.escape(f.replace(" ", "")) + r"(?![\d/])", t) for f in forms):
            hits += 1
    return hits == len(answer) and hits > 0
