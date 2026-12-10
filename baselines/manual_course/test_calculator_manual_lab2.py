# Manual test suite grounded in Lab 2 (Scientific Calculator test cases)
import math
import pytest
from sut.calculator import Calculator


def test_basic_precedence_and_arithmetic():
    c = Calculator()
    c.current = "3 + 5 * 2"
    c.calculate()
    assert c.current == "13"


def test_division_by_zero_and_sqrt_negative():
    c = Calculator()
    c.current = "1 / 0"
    c.calculate()
    assert c.current == "错误"

    c.current = "sqrt(-1)"
    c.calculate()
    assert c.current == "错误"


def test_log_ln_factorial_and_abs():
    c = Calculator()
    assert c.evaluate_expression("log(100) + ln(1) + abs(-3) + factorial(4)") == pytest.approx(29.0)
    with pytest.raises(ValueError):
        c.evaluate_expression("log(0)")
    with pytest.raises(ValueError):
        c.evaluate_expression("ln(-2)")
    with pytest.raises(ValueError):
        c.evaluate_expression("factorial(-1)")
    with pytest.raises(ValueError):
        c.evaluate_expression("factorial(2.5)")


def test_angle_mode_and_trig_functions():
    c = Calculator()
    assert c.evaluate_expression("sin(30)") == pytest.approx(0.5)
    assert c.evaluate_expression("cos(0)") == pytest.approx(1.0)
    assert c.evaluate_expression("tan(45)") == pytest.approx(1.0)
    c.toggle_mode()
    assert c.angle_mode == "rad"
    assert c.evaluate_expression("sin(π / 2)") == pytest.approx(1.0)
    assert c.to_degrees(math.pi) == pytest.approx(180.0)


def test_clear_all_clear_entry_and_formatting():
    c = Calculator()
    c.input_number("12")
    c.clear_entry()
    assert c.current == "0"
    c.clear_all()
    assert c.current == "0"
    assert c.history == ""
    assert c.format_result(1e16).endswith("e+16")
    assert c.format_result(1.0 / 3.0) == "0.3333333333"


def test_scientific_notation_and_nested_trig():
    # Exposes CA-B1
    c = Calculator()
    assert c.evaluate_expression("1e3") == pytest.approx(1000.0)
    c.current = "sin(cos(90))"
    c.calculate()
    assert c.current != "错误"


def test_continue_after_equals():
    # Exposes CA-B2
    c = Calculator()
    c.input_number("2")
    c.input_operator("+")
    c.input_number("3")
    c.calculate()
    assert c.current == "5"
    c.input_operator("+")
    c.input_number("4")
    c.calculate()
    assert c.current == "9"


def test_tan_90_undefined_error():
    # Exposes CA-B3
    c = Calculator()
    c.current = "tan(90)"
    c.calculate()
    assert c.current == "错误"


def test_implicit_multiplication():
    # Exposes CA-B4
    c = Calculator()
    assert c.evaluate_expression("2π") == pytest.approx(2 * math.pi)
    assert c.evaluate_expression("2sqrt(9)") == pytest.approx(6.0)
    assert c.evaluate_expression("2(3 + 4)") == pytest.approx(14.0)


def test_backspace_operator_and_duplicate_decimal():
    # Exposes CA-B5
    c = Calculator()
    c.input_number("2")
    c.input_operator("+")
    c.delete_last()
    assert c.current == "2"

    c2 = Calculator()
    for ch in ("1", ".", "2", ".", "3"):
        c2.input_number(ch)
    assert c2.current == "1.23"
