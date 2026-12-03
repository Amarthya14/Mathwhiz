"""Tests for the maths judge. Run: pytest   (no API key needed)"""
import checker

STUDENT_A = ["2x^2-5x-3=0", "2x^2-6x+x-3=0", "2x(x-3)+1(x-3)=0", "(2x-1)(x-3)=0", "x=1/2 or x=3"]
STUDENT_B = ["(x+3)^2=49", "x^2+9=49", "x^2=40", "x=sqrt(40) or x=-sqrt(40)"]


def test_finds_sign_slip_in_factorising():
    assert checker.first_wrong_step(STUDENT_A)[0] == 3


def test_finds_wrong_square_expansion():
    assert checker.first_wrong_step(STUDENT_B)[0] == 1


def test_correct_working_has_no_wrong_step():
    good = ["2x^2-5x-3=0", "(2x+1)(x-3)=0", "x=-1/2 or x=3"]
    assert checker.first_wrong_step(good)[0] is None


def test_expressions_are_compared_too():
    assert checker.equivalent("(a+b)^2", "a^2+2ab+b^2") is True
    assert checker.equivalent("(a+b)^2", "a^2+b^2") is False


def test_handwriting_symbols_are_understood():
    assert checker.equivalent("x² − 4 = 0", "x = 2 or x = -2") is True


def test_finished_answer_detected():
    answer = checker.correct_answer("2x^2-5x-3=0")
    assert checker.is_solved("x=-1/2 or x=3", answer) is True
    assert checker.is_solved("(2x+1)(x-3)=0", answer) is False


def test_answer_guard_blocks_full_answer_only():
    answer = checker.correct_answer("2x^2-5x-3=0")
    assert checker.leaks_answer("So x = 3 or x = -1/2", answer)
    assert not checker.leaks_answer("Check the sign in front of 1", answer)


def test_unreadable_line_returns_none_for_ai_fallback():
    assert checker.equivalent("speed = distance/time", "speed = 360*4") is None


def test_degrees_are_understood():
    assert checker.equivalent("sin(30°)", "1/2") is True
    assert checker.equivalent("sin(30°)", "sqrt(3)/2") is False


def test_ncert_pi_and_rounding_accepted():
    assert checker.equivalent("pi*7^2", "154") is True        # π = 22/7, as in NCERT
    assert checker.equivalent("sqrt(2)", "1.41") is True      # rounded root
    assert checker.equivalent("pi*7^2", "150") is False       # but a wrong area is still wrong


def test_whole_numbers_stay_strict():
    assert checker.equivalent("100", "99") is False
    assert checker.equivalent("1/3", "1/4") is False


def test_rounded_final_answer_counts_as_finished():
    answer = checker.correct_answer("x^2=40")
    assert checker.is_solved("x=6.32 or x=-6.32", answer) is True


def test_lines_starting_with_equals_are_checked():
    working = ["2*sin(30°)+cos(60°)", "= 2*(sqrt(3)/2) + 1/2", "= sqrt(3) + 1/2"]
    assert checker.first_wrong_step(working)[0] == 1  # used sin 60° instead of sin 30°


def test_evaluate_questions_can_finish():
    answer = checker.correct_answer("2*sin(30°)+cos(60°)")
    assert checker.is_solved("= 3/2", answer) is True
    assert checker.is_solved("= 1", answer) is False  # a wrong final value
    assert checker.is_solved("= 2*(1/2) + 1/2", answer) is False  # right, but not simplified yet
    surd = checker.correct_answer("(sqrt(3)+sqrt(2))^2")
    assert checker.is_solved("5+2*sqrt(6)", surd) is True


def test_solve_answer_must_be_simplified():
    area = checker.correct_answer("A = pi*7^2")
    assert checker.is_solved("A = 22*7", area) is False
    assert checker.is_solved("A = 154", area) is True


def test_units_are_ignored():
    assert checker.equivalent("A = 22*7", "A = 154 cm²") is True
    assert checker.equivalent("A = 22*7", "A = 308 cm^2") is False
    assert checker.equivalent("5m + 2m", "7m") is True  # a single letter is still a variable


def test_plain_value_matches_named_value():
    assert checker.equivalent("A = 22/7*7*7", "22*7") is True
    assert checker.equivalent("A = 22/7*7*7", "22*14") is False


def test_given_value_is_not_the_question():
    assert checker.correct_answer("r = 7 cm") is None  # so the AI decides when the student has finished


def test_textbook_trig_notation():
    # NCERT Class 10, Exercise 8.2 Q1(ii): the answer is 2
    assert checker.correct_answer("2 tan²45° + cos²30° − sin²60°") == {2}
    assert checker.correct_answer("2tan^2(45°)+cos^2(30°)-sin^2(60°)") == {2}
    assert checker.correct_answer("cosec 30°") == {2}
    assert checker.correct_answer("2 sec 60°") == {4}  # "sec" here is a trig function, not seconds
