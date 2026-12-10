import math

import pytest

from sut.calculator import Calculator


# ---------------------------------------------------------------------------
# Construction / display callback
# ---------------------------------------------------------------------------

def test_init_defaults():
    calc = Calculator()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True
    assert calc.angle_mode == 'deg'
    assert calc.display_callback is None


def test_update_display_without_callback():
    # Branch: callable(callback) is False -> nothing happens
    calc = Calculator()
    calc.update_display()
    assert calc.current == '0'


def test_display_callback_not_callable_ignored():
    # Branch: callback present but not callable -> safely ignored
    calc = Calculator(display_callback=123)
    calc.update_display()
    assert calc.current == '0'


def test_display_callback_is_invoked():
    # Branch: callable(callback) is True -> callback invoked
    calls = []

    def cb(current, history):
        calls.append((current, history))

    calc = Calculator(display_callback=cb)
    assert calls[-1] == ('0', '')
    calc.input_number('5')
    assert calls[-1] == ('5', '')


# ---------------------------------------------------------------------------
# input_number
# ---------------------------------------------------------------------------

def test_input_number_first_digit_when_new():
    # Branch: is_new_calculation True -> replace current
    calc = Calculator()
    calc.input_number('7')
    assert calc.current == '7'
    assert calc.is_new_calculation is False


def test_input_number_replaces_zero():
    # Branch: not new, current == '0', num != '.' -> replace
    calc = Calculator()
    calc.input_number('0')
    assert calc.current == '0'
    calc.input_number('5')
    assert calc.current == '5'


def test_input_number_appends_when_not_zero():
    # Branch: not new, current != '0' -> append
    calc = Calculator()
    calc.input_number('4')
    calc.input_number('2')
    assert calc.current == '42'


def test_input_number_decimal_onto_zero():
    # Branch: not new, current == '0' but num == '.' -> append
    calc = Calculator()
    calc.input_number('0')
    calc.input_number('.')
    assert calc.current == '0.'


# ---------------------------------------------------------------------------
# input_operator
# ---------------------------------------------------------------------------

def test_input_operator_new_calculation_sets_history():
    # Branch: is_new_calculation and operator not paren
    calc = Calculator()
    calc.input_operator('+')
    assert calc.history == '0 + '
    assert calc.current == '0'
    assert calc.is_new_calculation is False


def test_input_operator_open_paren_at_start():
    # Branch: operator '(' and (current == '0' or is_new)
    calc = Calculator()
    calc.input_operator('(')
    assert calc.current == '('
    assert calc.is_new_calculation is False


def test_input_operator_open_paren_appends():
    # Branch: operator '(' but current != '0' and not new -> append
    calc = Calculator()
    calc.input_number('5')
    calc.input_operator('(')
    assert calc.current == '5('


def test_input_operator_close_paren():
    # Branch: operator == ')' -> append
    calc = Calculator()
    calc.input_operator('(')
    calc.input_number('5')
    calc.input_operator(')')
    assert calc.current == '(5)'


def test_input_operator_appends_operator_when_not_new():
    # Branch: not new, ordinary operator -> append with spaces
    calc = Calculator()
    calc.input_number('5')
    calc.input_operator('+')
    assert calc.current == '5 + '


# ---------------------------------------------------------------------------
# input_function
# ---------------------------------------------------------------------------

def test_input_function_when_new():
    calc = Calculator()
    calc.input_function('sin')
    assert calc.current == 'sin('
    assert calc.is_new_calculation is False


def test_input_function_appends():
    calc = Calculator()
    calc.input_number('2')
    calc.input_function('sin')
    assert calc.current == '2sin('


# ---------------------------------------------------------------------------
# input_constant
# ---------------------------------------------------------------------------

def test_input_constant_when_new():
    calc = Calculator()
    calc.input_constant('π')
    assert calc.current == 'π'
    assert calc.is_new_calculation is False


def test_input_constant_replaces_zero():
    calc = Calculator()
    calc.input_number('0')
    calc.input_constant('e')
    assert calc.current == 'e'


def test_input_constant_appends_when_not_zero():
    calc = Calculator()
    calc.input_number('2')
    calc.input_constant('π')
    assert calc.current == '2π'


# ---------------------------------------------------------------------------
# Clearing / deleting
# ---------------------------------------------------------------------------

def test_clear_all():
    calc = Calculator()
    calc.input_number('5')
    calc.input_operator('+')
    calc.clear_all()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True


def test_clear_entry():
    calc = Calculator()
    calc.input_number('5')
    calc.clear_entry()
    assert calc.current == '0'


def test_delete_last_reduces():
    calc = Calculator()
    calc.input_number('1')
    calc.input_number('2')
    calc.input_number('3')
    calc.delete_last()
    assert calc.current == '12'


def test_delete_last_single_char():
    calc = Calculator()
    calc.input_number('7')
    calc.delete_last()
    assert calc.current == '0'


# ---------------------------------------------------------------------------
# Angle conversion helpers
# ---------------------------------------------------------------------------

def test_to_radians():
    calc = Calculator()
    assert calc.to_radians(180) == pytest.approx(math.pi)


def test_to_degrees():
    calc = Calculator()
    assert calc.to_degrees(math.pi) == pytest.approx(180.0)


# ---------------------------------------------------------------------------
# factorial
# ---------------------------------------------------------------------------

def test_factorial_negative_nan():
    calc = Calculator()
    assert math.isnan(calc.factorial(-1))


def test_factorial_non_integer_nan():
    calc = Calculator()
    assert math.isnan(calc.factorial(2.5))


def test_factorial_zero():
    calc = Calculator()
    assert calc.factorial(0) == 1.0


def test_factorial_one():
    calc = Calculator()
    assert calc.factorial(1) == 1.0


def test_factorial_five():
    calc = Calculator()
    assert calc.factorial(5) == 120.0


def test_factorial_float_integer():
    calc = Calculator()
    assert calc.factorial(5.0) == 120.0


# ---------------------------------------------------------------------------
# evaluate_expression / evaluate_function (happy paths)
# ---------------------------------------------------------------------------

def test_evaluate_expression_addition():
    assert Calculator().evaluate_expression('1+1') == 2.0


def test_evaluate_expression_power():
    assert Calculator().evaluate_expression('2^3') == 8.0


def test_evaluate_expression_sqrt():
    assert Calculator().evaluate_expression('sqrt(16)') == 4.0


def test_evaluate_expression_nested_sqrt():
    assert Calculator().evaluate_expression('sqrt(sqrt(16))') == pytest.approx(2.0)


def test_evaluate_expression_abs():
    assert Calculator().evaluate_expression('abs(-5)') == 5.0


def test_evaluate_expression_factorial():
    assert Calculator().evaluate_expression('factorial(5)') == 120.0


def test_evaluate_expression_log():
    assert Calculator().evaluate_expression('log(100)') == pytest.approx(2.0)


def test_evaluate_expression_ln():
    assert Calculator().evaluate_expression('ln(e)') == pytest.approx(1.0)


def test_evaluate_expression_sin_deg():
    calc = Calculator()
    assert calc.evaluate_expression('sin(30)') == pytest.approx(0.5)


def test_evaluate_expression_cos_deg():
    calc = Calculator()
    assert calc.evaluate_expression('cos(60)') == pytest.approx(0.5)


def test_evaluate_expression_tan_deg():
    calc = Calculator()
    assert calc.evaluate_expression('tan(45)') == pytest.approx(1.0)


def test_evaluate_expression_sin_rad():
    calc = Calculator()
    calc.toggle_mode()  # rad
    assert calc.evaluate_expression('sin(π/2)') == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# evaluate_expression / evaluate_function (error paths)
# ---------------------------------------------------------------------------

def test_evaluate_expression_log_nonpositive():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('log(0)')


def test_evaluate_expression_ln_nonpositive():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('ln(-1)')


def test_evaluate_expression_sqrt_negative():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('sqrt(-4)')


def test_evaluate_expression_factorial_noninteger():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('factorial(2.5)')


def test_evaluate_expression_invalid_syntax():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('1+')


def test_evaluate_expression_unknown_function_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('foo(5)')


def test_evaluate_expression_non_numeric_result_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression("'abc'")


# ---------------------------------------------------------------------------
# calculate
# ---------------------------------------------------------------------------

def test_calculate_addition():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    calc.input_number('3')
    calc.calculate()
    assert calc.current == '5'
    assert calc.history == '2 + 3'
    assert calc.is_new_calculation is True


def test_calculate_with_multiply_symbol():
    calc = Calculator()
    calc.input_number('6')
    calc.input_operator('×')
    calc.input_number('7')
    calc.calculate()
    assert calc.current == '42'


def test_calculate_with_divide_symbol():
    calc = Calculator()
    calc.input_number('8')
    calc.input_operator('÷')
    calc.input_number('2')
    calc.calculate()
    assert calc.current == '4'


def test_calculate_division_by_zero_error():
    calc = Calculator()
    calc.input_number('1')
    calc.input_operator('÷')
    calc.input_number('0')
    calc.calculate()
    assert calc.current == '错误'
    assert calc.is_new_calculation is True


def test_calculate_infinite_result_becomes_error():
    calc = Calculator()
    calc.input_function('factorial')
    calc.input_number('1')
    calc.input_number('7')
    calc.input_number('0')
    calc.input_operator(')')
    calc.input_operator('×')
    calc.input_number('1')
    calc.input_number('0')
    calc.input_number('0')
    calc.calculate()
    assert calc.current == '错误'
    assert calc.is_new_calculation is True


# ---------------------------------------------------------------------------
# format_result
# ---------------------------------------------------------------------------

def test_format_result_integer():
    assert Calculator().format_result(42.0) == '42'


def test_format_result_decimal():
    assert Calculator().format_result(3.5) == '3.5'


def test_format_result_large_scientific():
    assert Calculator().format_result(1e16) == '1.000000e+16'


def test_format_result_small_scientific():
    assert Calculator().format_result(1e-12) == '1.000000e-12'


def test_format_result_zero():
    assert Calculator().format_result(0.0) == '0'


def test_format_result_rounds_many_decimals():
    calc = Calculator()
    assert calc.format_result(1.0 / 3.0) == '0.3333333333'


def test_format_result_rounds_to_integer():
    calc = Calculator()
    assert calc.format_result(0.99999999999) == '1'


def test_format_result_small_number_without_decimal_point():
    calc = Calculator()
    assert calc.format_result(1e-5) == '1e-05'


# ---------------------------------------------------------------------------
# toggle_mode & camelCase aliases
# ---------------------------------------------------------------------------

def test_toggle_mode():
    calc = Calculator()
    assert calc.angle_mode == 'deg'
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    calc.toggle_mode()
    assert calc.angle_mode == 'deg'


def test_camelcase_aliases():
    calc = Calculator()
    calc.inputNumber('5')
    assert calc.current == '5'
    calc.toggleMode()
    assert calc.angle_mode == 'rad'
    assert calc.evaluateExpression('1+1') == 2.0
    assert calc.formatResult(2.0) == '2'
