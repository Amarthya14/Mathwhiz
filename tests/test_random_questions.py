"""The checker is not tied to any example: it works out every new question from scratch.

These tests make up random questions that nobody has seen, plant a typical student mistake on a
random line, and check that the checker points at exactly that line. Correct working must never
be flagged. The seed is fixed so the same questions are made on every run.
"""
import random

import checker

random.seed(2026)
NONZERO = [i for i in range(-9, 10) if i]


def random_quadratic():
    """(ax + b)(cx + d) = 0, worked out by factorising."""
    a, c = random.choice([1, 2, 3]), random.choice([1, 2])
    b, d = random.choice(NONZERO), random.choice(NONZERO)
    return [f"{a*c}x^2 + ({a*d + b*c})x + ({b*d}) = 0",
            f"({a}x + ({b}))({c}x + ({d})) = 0",
            f"x = {-b}/{a} or x = {-d}/{c}"], (a, b, c, d)


def random_linear():
    """ax + b = c, solved for x."""
    a, x, b = random.randint(2, 9), random.randint(-12, 12), random.choice([i for i in range(-20, 21) if i])
    c = a * x + b
    return [f"{a}x + ({b}) = {c}", f"{a}x = {c} - ({b})", f"{a}x = {c - b}", f"x = {x}"], (a, b, c, x)


def test_correct_working_is_never_flagged():
    for _ in range(50):
        assert checker.first_wrong_step(random_quadratic()[0])[0] is None
        assert checker.first_wrong_step(random_linear()[0])[0] is None


def test_sign_slip_in_a_factor_is_found():
    for _ in range(50):
        lines, (a, b, c, d) = random_quadratic()
        lines[1] = f"({a}x - ({b}))({c}x + ({d})) = 0"
        assert checker.first_wrong_step(lines)[0] == 1


def test_moving_a_term_without_changing_its_sign_is_found():
    for _ in range(50):
        lines, (a, b, c, x) = random_linear()
        lines[1] = f"{a}x = {c} + ({b})"
        assert checker.first_wrong_step(lines)[0] == 1


def test_wrong_final_division_is_found():
    for _ in range(50):
        lines, (a, b, c, x) = random_linear()
        lines[3] = f"x = {x + 1}"
        assert checker.first_wrong_step(lines)[0] == 3
