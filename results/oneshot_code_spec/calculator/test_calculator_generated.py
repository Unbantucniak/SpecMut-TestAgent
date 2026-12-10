import math

import pytest

from sut.calculator import Calculator


def test_initial_state():
    calc = Calculator()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True
    assert calc.angle_mode == 'deg'


def test_input_number_new_calculation_replaces_zero():
    calc = Calculator()
    calc.input_number('5')
    assert calc.current == '5'
    assert calc.is_new_calculation is False


def test_input_number_leading_zero_does_not_prepend():
    calc = Calculator()
    calc.input_number('0')
    calc.input_number('5')
    assert calc.current == '5'


def test_input_number_rejects_duplicate_decimal_point():
    calc = Calculator()
    for ch in ['1', '.', '2', '.', '3']:
        calc.input_number(ch)
    assert calc.current == '1.23'


def test_input_operator_appends_operator():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    assert calc.current == '2 + '


def test_delete_last_removes_complete_operator():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    assert calc.current == '2 + '

    calc.delete_last()
    assert calc.current == '2'


def test_delete_last_removes_last_digit():
    calc = Calculator()
    calc.input_number('1')
    calc.input_number('2')
    calc.input_number('3')
    assert calc.current == '123'

    calc.delete_last()
    assert calc.current == '12'


def test_delete_last_single_zero_resets_to_zero():
    calc = Calculator()
    calc.delete_last()
    assert calc.current == '0'


def test_input_operator_left_paren_on_initial():
    calc = Calculator()
    calc.input_operator('(')
    assert calc.current == '('
    assert calc.is_new_calculation is False


def test_input_function_when_new_starts_function():
    calc = Calculator()
    calc.input_function('sin')
    assert calc.current == 'sin('
    assert calc.is_new_calculation is False


def test_input_function_appends_to_existing():
    calc = Calculator()
    calc.input_number('2')
    calc.input_function('sqrt')
    assert calc.current == '2sqrt('


def test_input_constant_when_new_sets_constant():
    calc = Calculator()
    calc.input_constant('π')
    assert calc.current == 'π'


def test_input_constant_appends_after_number_for_implicit_multiplication():
    calc = Calculator()
    calc.input_number('2')
    calc.input_constant('π')
    assert calc.current == '2π'


def test_clear_all_resets_state():
    calc = Calculator()
    calc.input_number('5')
    calc.input_operator('+')
    calc.clear_all()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True


def test_clear_entry_resets_current():
    calc = Calculator()
    calc.input_number('5')
    calc.clear_entry()
    assert calc.current == '0'


def test_to_radians_and_to_degrees():
    calc = Calculator()
    assert calc.to_radians(180) == pytest.approx(math.pi)
    assert calc.to_degrees(math.pi) == pytest.approx(180.0)


def test_factorial_base_cases():
    calc = Calculator()
    assert calc.factorial(0) == 1.0
    assert calc.factorial(1) == 1.0
    assert calc.factorial(5) == 120.0


def test_evaluate_expression_basic_arithmetic():
    calc = Calculator()
    assert calc.evaluate_expression('2+3*4') == pytest.approx(14.0)
    assert calc.evaluate_expression('(2+3)*4') == pytest.approx(20.0)
    assert calc.evaluate_expression('2^3') == pytest.approx(8.0)


def test_evaluate_expression_power_precedence():
    calc = Calculator()
    assert calc.evaluate_expression('2^3^2') == pytest.approx(512.0)
    assert calc.evaluate_expression('2*3^2') == pytest.approx(18.0)


def test_evaluate_expression_negative_exponent():
    calc = Calculator()
    assert calc.evaluate_expression('2^-2') == pytest.approx(0.25)


def test_evaluate_expression_unary_minus_parentheses():
    calc = Calculator()
    assert calc.evaluate_expression('-(2+3)') == pytest.approx(-5.0)


def test_evaluate_expression_division_by_zero_raises_value_error():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('1/0')


def test_evaluate_expression_invalid_syntax_raises_value_error():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('2+')


def test_evaluate_expression_constants_pi_and_e():
    calc = Calculator()
    assert calc.evaluate_expression('π') == pytest.approx(math.pi)
    assert calc.evaluate_expression('e') == pytest.approx(math.e)


def test_evaluate_expression_scientific_notation_lower_e():
    calc = Calculator()
    assert calc.evaluate_expression('1e3') == pytest.approx(1000.0)


def test_evaluate_expression_scientific_notation_negative_exponent():
    calc = Calculator()
    assert calc.evaluate_expression('1.5e-4') == pytest.approx(0.00015)


def test_evaluate_expression_scientific_notation_uppercase_E():
    calc = Calculator()
    assert calc.evaluate_expression('1E3') == pytest.approx(1000.0)


def test_evaluate_expression_nested_function_with_scientific_result():
    calc = Calculator()
    expected = math.sin(math.radians(math.cos(math.radians(90))))
    assert calc.evaluate_expression('sin(cos(90))') == pytest.approx(
        expected, rel=1e-12, abs=1e-30
    )


def test_evaluate_expression_abs_sin_180():
    calc = Calculator()
    expected = abs(math.sin(math.pi))
    assert calc.evaluate_expression('abs(sin(180))') == pytest.approx(
        expected, rel=1e-12, abs=1e-30
    )


def test_evaluate_expression_nested_functions_sin_cos_zero():
    calc = Calculator()
    expected = math.sin(math.radians(1.0))
    assert calc.evaluate_expression('sin(cos(0))') == pytest.approx(expected)


def test_evaluate_expression_implicit_multiplication_with_pi():
    calc = Calculator()
    assert calc.evaluate_expression('2π') == pytest.approx(2 * math.pi)


def test_evaluate_expression_implicit_multiplication_with_e():
    calc = Calculator()
    assert calc.evaluate_expression('2e') == pytest.approx(2 * math.e)


def test_evaluate_expression_implicit_multiplication_with_function():
    calc = Calculator()
    assert calc.evaluate_expression('2sqrt(9)') == pytest.approx(6.0)


def test_evaluate_expression_implicit_multiplication_with_parentheses():
    calc = Calculator()
    assert calc.evaluate_expression('2(3+4)') == pytest.approx(14.0)


def test_evaluate_expression_implicit_multiplication_adjacent_parentheses():
    calc = Calculator()
    assert calc.evaluate_expression('(2)(3)') == pytest.approx(6.0)


def test_evaluate_expression_implicit_multiplication_right_paren_and_constant():
    calc = Calculator()
    assert calc.evaluate_expression('(2)π') == pytest.approx(2 * math.pi)


def test_evaluate_expression_tan_singularity_degrees():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('tan(90)')


def test_evaluate_expression_tan_singularity_radians():
    calc = Calculator()
    calc.toggle_mode()
    with pytest.raises(ValueError):
        calc.evaluate_expression('tan(π/2)')


def test_evaluate_expression_tan_regular_value_degrees():
    calc = Calculator()
    assert calc.evaluate_expression('tan(45)') == pytest.approx(1.0)


def test_evaluate_expression_sin_cos_degrees():
    calc = Calculator()
    assert calc.evaluate_expression('sin(30)') == pytest.approx(0.5)
    assert calc.evaluate_expression('cos(60)') == pytest.approx(0.5)


def test_evaluate_expression_log_ln_sqrt_domains():
    calc = Calculator()
    assert calc.evaluate_expression('log(100)') == pytest.approx(2.0)
    assert calc.evaluate_expression('ln(e)') == pytest.approx(1.0)
    assert calc.evaluate_expression('sqrt(16)') == pytest.approx(4.0)
    assert calc.evaluate_expression('abs(-5)') == pytest.approx(5.0)


def test_evaluate_expression_log_domain_errors():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('log(0)')
    with pytest.raises(ValueError):
        calc.evaluate_expression('log(-1)')
    with pytest.raises(ValueError):
        calc.evaluate_expression('ln(0)')
    with pytest.raises(ValueError):
        calc.evaluate_expression('ln(-1)')
    with pytest.raises(ValueError):
        calc.evaluate_expression('sqrt(-1)')


def test_evaluate_expression_factorial_valid():
    calc = Calculator()
    assert calc.evaluate_expression('factorial(5)') == pytest.approx(120.0)
    assert calc.evaluate_expression('factorial(0)') == pytest.approx(1.0)


def test_evaluate_expression_factorial_invalid_domain():
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('factorial(-1)')
    with pytest.raises(ValueError):
        calc.evaluate_expression('factorial(2.5)')


def test_calculate_sets_history_and_formats_result():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    calc.input_number('3')
    calc.calculate()

    assert calc.history == '2 + 3'
    assert calc.current == '5'
    assert calc.is_new_calculation is True


def test_calculate_supports_display_multiplication_and_division_symbols():
    calc = Calculator()
    calc.current = '6×7'
    calc.calculate()
    assert calc.current == '42'

    calc.clear_all()
    calc.current = '8÷2'
    calc.calculate()
    assert calc.current == '4'


def test_calculate_division_by_zero_sets_error():
    calc = Calculator()
    calc.current = '5/0'
    calc.calculate()
    assert calc.current == '错误'
    assert calc.is_new_calculation is True


def test_calculate_scientific_notation_display():
    calc = Calculator()
    calc.current = '1e3'
    calc.calculate()
    assert calc.current == '1000'


def test_calculate_tan_singularity_sets_error():
    calc = Calculator()
    calc.current = 'tan(90)'
    calc.calculate()
    assert calc.current == '错误'


def test_calculate_implicit_multiplication_with_pi():
    calc = Calculator()
    calc.input_number('2')
    calc.input_constant('π')
    calc.calculate()
    assert float(calc.current) == pytest.approx(2 * math.pi)


def test_calculate_consecutive_operator_after_equals():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    calc.input_number('3')
    calc.calculate()
    assert calc.current == '5'

    calc.input_operator('+')
    calc.input_number('4')
    calc.calculate()
    assert calc.current == '9'


def test_calculate_initial_negative_expression():
    calc = Calculator()
    calc.input_operator('-')
    calc.input_number('5')
    calc.calculate()
    assert calc.current == '-5'


def test_input_function_then_calculate_sin_30():
    calc = Calculator()
    calc.input_function('sin')
    calc.input_number('3')
    calc.input_number('0')
    calc.input_operator(')')
    calc.calculate()
    assert calc.current == '0.5'


def test_input_constant_pi_then_calculate():
    calc = Calculator()
    calc.input_constant('π')
    calc.calculate()
    assert float(calc.current) == pytest.approx(math.pi)


def test_toggle_mode():
    calc = Calculator()
    assert calc.angle_mode == 'deg'
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    calc.toggle_mode()
    assert calc.angle_mode == 'deg'


def test_toggle_mode_affects_sin():
    calc = Calculator()
    assert calc.evaluate_expression('sin(30)') == pytest.approx(0.5)

    calc.toggle_mode()
    assert calc.evaluate_expression('sin(π/6)') == pytest.approx(0.5)


def test_calculate_error_from_invalid_factorial():
    calc = Calculator()
    calc.current = 'factorial(2.5)'
    calc.calculate()
    assert calc.current == '错误'


def test_calculate_error_from_sqrt_negative():
    calc = Calculator()
    calc.current = 'sqrt(-1)'
    calc.calculate()
    assert calc.current == '错误'


def test_calculate_error_from_log_zero():
    calc = Calculator()
    calc.current = 'log(0)'
    calc.calculate()
    assert calc.current == '错误'


def test_format_result_integer():
    calc = Calculator()
    assert calc.format_result(5.0) == '5'
