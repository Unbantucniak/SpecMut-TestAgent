import math
import pytest

from sut.calculator import Calculator


# ---------- Initialisation & display ----------

def test_initial_state():
    calc = Calculator()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True
    assert calc.angle_mode == 'deg'


def test_display_callback_called_on_init_and_updates():
    calls = []
    calc = Calculator(display_callback=lambda c, h: calls.append((c, h)))
    assert calls == [('0', '')]

    calc.input_number('5')
    assert calls[-1] == ('5', '')

    calc.clear_all()
    assert calls[-1] == ('0', '')


# ---------- Number input ----------

def test_input_number_fresh_replaces_current():
    calc = Calculator()
    calc.input_number('7')
    assert calc.current == '7'
    assert calc.is_new_calculation is False


def test_input_number_appends_digits():
    calc = Calculator()
    calc.input_number('1')
    calc.input_number('2')
    calc.input_number('3')
    assert calc.current == '123'


def test_input_number_replaces_leading_zero():
    calc = Calculator()
    calc.input_number('0')
    calc.input_number('5')
    assert calc.current == '5'


def test_input_number_allows_decimal_point_after_leading_zero():
    calc = Calculator()
    calc.input_number('0')
    calc.input_number('.')
    calc.input_number('5')
    assert calc.current == '0.5'


def test_input_number_starts_new_calculation_after_calculate():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    calc.input_number('3')
    calc.calculate()
    assert calc.current == '5'
    calc.input_number('9')
    assert calc.current == '9'


# ---------- Operator input ----------

def test_input_operator_after_number_appends_spaced_operator():
    calc = Calculator()
    calc.input_number('5')
    calc.input_operator('+')
    assert calc.current == '5 + '
    calc.input_number('3')
    assert calc.current == '5 + 3'


def test_input_operator_on_fresh_sets_history():
    calc = Calculator()
    calc.input_operator('+')
    assert calc.history == '0 + '
    assert calc.current == '0'
    assert calc.is_new_calculation is False


def test_input_operator_open_paren_on_fresh_starts_expression():
    calc = Calculator()
    calc.input_operator('(')
    assert calc.current == '('
    calc.input_number('5')
    calc.input_operator(')')
    assert calc.current == '(5)'


def test_input_operator_open_paren_after_number_appends():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('(')
    assert calc.current == '2('


def test_input_operator_close_paren_appends():
    calc = Calculator()
    calc.input_function('sin')
    calc.input_number('30')
    calc.input_operator(')')
    assert calc.current == 'sin(30)'


# ---------- Function input ----------

def test_input_function_on_fresh_starts_function():
    calc = Calculator()
    calc.input_function('sin')
    assert calc.current == 'sin('
    assert calc.is_new_calculation is False


def test_input_function_appends_after_existing_content():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    calc.input_function('cos')
    assert calc.current == '2 + cos('


# ---------- Constant input ----------

def test_input_constant_on_fresh_replaces_current():
    calc = Calculator()
    calc.input_constant('π')
    assert calc.current == 'π'
    assert calc.is_new_calculation is False


def test_input_constant_replaces_leading_zero():
    calc = Calculator()
    calc.input_number('0')
    calc.input_constant('e')
    assert calc.current == 'e'


def test_input_constant_appends_after_nonzero():
    calc = Calculator()
    calc.input_number('2')
    calc.input_constant('π')
    assert calc.current == '2π'


# ---------- Clearing / deleting ----------

def test_clear_all_resets_state():
    calc = Calculator()
    calc.input_number('123')
    calc.input_operator('+')
    calc.clear_all()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True


def test_clear_entry_only_resets_current():
    calc = Calculator()
    calc.input_number('123')
    calc.clear_entry()
    assert calc.current == '0'
    assert calc.is_new_calculation is False


def test_delete_last_removes_character():
    calc = Calculator()
    calc.input_number('123')
    calc.delete_last()
    assert calc.current == '12'


def test_delete_last_on_single_character_becomes_zero():
    calc = Calculator()
    calc.input_number('5')
    calc.delete_last()
    assert calc.current == '0'


# ---------- Angle conversions ----------

def test_to_radians():
    calc = Calculator()
    assert calc.to_radians(0) == 0.0
    assert calc.to_radians(180) == pytest.approx(math.pi)
    assert calc.to_radians(90) == pytest.approx(math.pi / 2)


def test_to_degrees():
    calc = Calculator()
    assert calc.to_degrees(0) == 0.0
    assert calc.to_degrees(math.pi) == pytest.approx(180.0)
    assert calc.to_degrees(math.pi / 2) == pytest.approx(90.0)


# ---------- Factorial ----------

def test_factorial_small_values():
    calc = Calculator()
    assert calc.factorial(0) == 1.0
    assert calc.factorial(1) == 1.0
    assert calc.factorial(5) == 120.0
    assert calc.factorial(5.0) == 120.0


def test_factorial_negative_returns_nan():
    calc = Calculator()
    assert math.isnan(calc.factorial(-1))


def test_factorial_non_integer_returns_nan():
    calc = Calculator()
    assert math.isnan(calc.factorial(2.5))


# ---------- evaluate_function ----------

def test_evaluate_function_returns_expression_when_no_functions():
    calc = Calculator()
    assert calc.evaluate_function('2+3') == '2+3'


def test_evaluate_function_replaces_power_operator():
    calc = Calculator()
    assert calc.evaluate_function('2^3') == '2**3'


def test_evaluate_function_replaces_constant_pi():
    calc = Calculator()
    out = calc.evaluate_function('π')
    assert float(out) == pytest.approx(math.pi)


def test_evaluate_function_evaluates_abs():
    calc = Calculator()
    assert calc.evaluate_function('abs(-3.5)') == '3.5'


# ---------- evaluate_expression: trig functions ----------

def test_evaluate_expression_sin_in_degrees():
    calc = Calculator()
    assert calc.evaluate_expression('sin(90)') == pytest.approx(1.0)
    assert calc.evaluate_expression('sin(30)') == pytest.approx(0.5)


def test_evaluate_expression_cos_zero():
    calc = Calculator()
    assert calc.evaluate_expression('cos(0)') == pytest.approx(1.0)


def test_evaluate_expression_tan_45_degrees():
    calc = Calculator()
    assert calc.evaluate_expression('tan(45)') == pytest.approx(1.0)


def test_evaluate_expression_sin_in_radians():
    calc = Calculator()
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    assert calc.evaluate_expression('sin(π/2)') == pytest.approx(1.0)


def test_evaluate_expression_multiple_functions():
    calc = Calculator()
    assert calc.evaluate_expression('sin(0)+cos(0)') == pytest.approx(1.0)


def test_evaluate_expression_nested_functions():
    calc = Calculator()
    assert calc.evaluate_expression('sin(cos(0))') == pytest.approx(
        math.sin(math.radians(1.0))
    )


# ---------- evaluate_expression: log / sqrt / factorial ----------

def test_evaluate_expression_log_base10():
    calc = Calculator()
    assert calc.evaluate_expression('log(1000)') == pytest.approx(3.0)


def test_evaluate_expression_ln():
    calc = Calculator()
    assert calc.evaluate_expression('ln(e)') == pytest.approx(1.0)


def test_evaluate_expression_log_nonpositive_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('log(0)')
    with pytest.raises(ValueError):
        calc.evaluate_expression('log(-5)')


def test_evaluate_expression_ln_nonpositive_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('ln(0)')


def test_evaluate_expression_sqrt():
    calc = Calculator()
    assert calc.evaluate_expression('sqrt(16)') == pytest.approx(4.0)


def test_evaluate_expression_sqrt_negative_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('sqrt(-4)')


def test_evaluate_expression_factorial():
    calc = Calculator()
    assert calc.evaluate_expression('factorial(5)') == pytest.approx(120.0)


def test_evaluate_expression_factorial_negative_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('factorial(-1)')


def test_evaluate_expression_factorial_non_integer_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('factorial(5.5)')


# ---------- evaluate_expression: plain arithmetic & errors ----------

def test_evaluate_expression_arithmetic_precedence():
    calc = Calculator()
    assert calc.evaluate_expression('2+3*4') == pytest.approx(14.0)


def test_evaluate_expression_power():
    calc = Calculator()
    assert calc.evaluate_expression('2^10') == pytest.approx(1024.0)


def test_evaluate_expression_division_by_zero_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('1/0')


def test_evaluate_expression_invalid_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('abc')


def test_evaluate_expression_empty_raises():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('')


# ---------- calculate ----------

def test_calculate_basic_addition():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    calc.input_number('3')
    calc.calculate()
    assert calc.current == '5'
    assert calc.history == '2 + 3'
    assert calc.is_new_calculation is True


def test_calculate_replaces_multiply_symbol():
    calc = Calculator()
    calc.input_number('6')
    calc.input_operator('×')
    calc.input_number('7')
    calc.calculate()
    assert calc.current == '42'


def test_calculate_division():
    calc = Calculator()
    calc.input_number('10')
    calc.input_operator('÷')
    calc.input_number('4')
    calc.calculate()
    assert calc.current == '2.5'


def test_calculate_negative_result():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('-')
    calc.input_number('5')
    calc.calculate()
    assert calc.current == '-3'


def test_calculate_error_sets_message():
    calc = Calculator()
    calc.input_number('1')
    calc.input_operator('÷')
    calc.input_number('0')
    calc.calculate()
    assert calc.current == '错误'
    assert calc.is_new_calculation is True


def test_calculate_after_error_new_number_replaces():
    calc = Calculator()
    calc.input_number('1')
    calc.input_operator('÷')
    calc.input_number('0')
    calc.calculate()
    calc.input_number('5')
    assert calc.current == '5'


def test_calculate_function_expression():
    calc = Calculator()
    calc.input_function('sin')
    calc.input_number('90')
    calc.input_operator(')')
    calc.calculate()
    assert calc.current == '1'
    assert calc.history == 'sin(90)'


def test_calculate_constant_pi():
    calc = Calculator()
    calc.input_constant('π')
    calc.calculate()
    assert calc.current == '3.1415926536'


# ---------- format_result ----------

def test_format_result_integer_float():
    calc = Calculator()
    assert calc.format_result(5.0) == '5'
    assert calc.format_result(123.0) == '123'


def test_format_result_simple_decimal():
    calc = Calculator()
    assert calc.format_result(5.5) == '5.5'


def test_format_result_zero():
    calc = Calculator()
    assert calc.format_result(0.0) == '0'


def test_format_result_large_scientific():
    calc = Calculator()
    assert calc.format_result(1e16) == '1.000000e+16'


def test_format_result_small_scientific():
    calc = Calculator()
    assert calc.format_result(1e-11) == '1.000000e-11'


def test_format_result_rounds_long_decimal():
    calc = Calculator()
    assert calc.format_result(0.1 + 0.2) == '0.3'


def test_format_result_one_third():
    calc = Calculator()
    assert calc.format_result(1.0 / 3.0) == '0.3333333333'


def test_format_result_boundary_large_not_scientific():
    calc = Calculator()
    assert calc.format_result(1e15) == '1000000000000000'


# ---------- Mode & aliases ----------

def test_toggle_mode_roundtrip():
    calc = Calculator()
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    calc.toggle_mode()
    assert calc.angle_mode == 'deg'


def test_camel_case_aliases_work():
    calc = Calculator()
    calc.inputNumber('7')
    calc.inputOperator('+')
    calc.inputNumber('8')
    assert calc.current == '7 + 8'
    calc.calculate()
    assert calc.current == '15'
