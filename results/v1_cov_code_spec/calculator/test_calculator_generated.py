import math
import pytest
from sut.calculator import Calculator


def test_initial_state():
    calc = Calculator()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True
    assert calc.angle_mode == 'deg'


def test_display_callback_is_invoked():
    calls = []

    def callback(current, history):
        calls.append((current, history))

    calc = Calculator(callback)
    assert calls == [('0', '')]

    calc.input_number('5')
    assert calls[-1] == ('5', '')

    calc.input_operator('+')
    assert calls[-1] == ('5 + ', '')

    calc.input_number('3')
    assert calls[-1] == ('5 + 3', '')

    calc.calculate()
    assert calls[-1] == ('8', '5 + 3')


def test_input_number_new_and_append():
    calc = Calculator()
    calc.input_number('5')
    assert calc.current == '5'
    assert calc.is_new_calculation is False

    calc.input_number('3')
    assert calc.current == '53'


def test_input_number_replaces_leading_zero():
    calc = Calculator()
    calc.input_number('0')  # current '0', not new
    calc.input_number('7')
    assert calc.current == '7'


def test_input_number_decimal_after_zero():
    calc = Calculator()
    calc.input_number('0')
    calc.input_number('.')
    assert calc.current == '0.'

    calc.input_number('5')
    assert calc.current == '0.5'


def test_input_operator_new_calculation():
    calc = Calculator()
    calc.input_operator('+')
    assert calc.current == '0'
    assert calc.history == '0 + '
    assert calc.is_new_calculation is False


def test_input_operator_append_and_parentheses():
    calc = Calculator()
    calc.input_number('5')

    calc.input_operator('*')
    assert calc.current == '5 * '

    calc.input_operator('(')
    assert calc.current == '5 * ('

    calc.input_operator(')')
    assert calc.current == '5 * ()'


def test_input_operator_open_paren_on_empty():
    calc = Calculator()
    calc.input_operator('(')
    assert calc.current == '('

    # Second open paren appends because current != '0' and not new.
    calc.input_operator('(')
    assert calc.current == '(('


def test_input_operator_close_paren_on_empty():
    calc = Calculator()
    calc.input_operator(')')
    assert calc.current == '0)'


def test_input_operator_after_calculation():
    calc = Calculator()
    calc.input_number('5')
    calc.calculate()
    assert calc.is_new_calculation is True

    calc.input_operator('(')
    assert calc.current == '('  # overwrites because is_new_calculation


def test_input_function():
    calc = Calculator()
    calc.input_function('sin')
    assert calc.current == 'sin('

    calc.input_function('cos')
    assert calc.current == 'sin(cos('


def test_input_constant_new_and_append():
    calc = Calculator()
    calc.input_constant('π')
    assert calc.current == 'π'

    calc.input_constant('e')
    assert calc.current == 'πe'


def test_input_constant_replaces_zero():
    calc = Calculator()
    calc.input_number('0')
    calc.input_constant('π')
    assert calc.current == 'π'


def test_clear_all_and_clear_entry():
    calc = Calculator()
    calc.input_number('1')
    calc.input_number('2')
    calc.input_operator('+')
    calc.input_number('3')
    assert calc.current == '12 + 3'

    calc.clear_entry()
    assert calc.current == '0'

    calc.clear_all()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True


def test_delete_last():
    calc = Calculator()
    calc.input_number('1')
    calc.input_number('2')
    calc.input_number('3')
    assert calc.current == '123'

    calc.delete_last()
    assert calc.current == '12'

    calc.delete_last()
    assert calc.current == '1'

    calc.delete_last()
    assert calc.current == '0'


def test_to_radians_and_to_degrees():
    calc = Calculator()
    assert calc.to_radians(180) == pytest.approx(math.pi)
    assert calc.to_degrees(math.pi) == pytest.approx(180.0)


def test_factorial():
    calc = Calculator()
    assert math.isnan(calc.factorial(-1))
    assert math.isnan(calc.factorial(-0.5))
    assert math.isnan(calc.factorial(2.5))
    assert calc.factorial(0) == 1.0
    assert calc.factorial(1) == 1.0
    assert calc.factorial(5) == 120.0
    assert calc.factorial(6.0) == 720.0


def test_evaluate_expression_trig_deg():
    calc = Calculator()
    assert calc.evaluate_expression('sin(30)') == pytest.approx(0.5)
    assert calc.evaluate_expression('cos(60)') == pytest.approx(0.5)
    assert calc.evaluate_expression('tan(45)') == pytest.approx(1.0)


def test_evaluate_expression_trig_rad():
    calc = Calculator()
    calc.angle_mode = 'rad'
    assert calc.evaluate_expression('sin(0)') == pytest.approx(0.0)
    assert calc.evaluate_expression('cos(0)') == pytest.approx(1.0)
    assert calc.evaluate_expression('tan(0)') == pytest.approx(0.0)


def test_evaluate_expression_log_ln():
    calc = Calculator()
    assert calc.evaluate_expression('log(100)') == pytest.approx(2.0)
    assert calc.evaluate_expression('ln(e)') == pytest.approx(1.0)

    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('log(0)')

    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('ln(-1)')


def test_evaluate_expression_sqrt_factorial_abs():
    calc = Calculator()
    assert calc.evaluate_expression('sqrt(9)') == pytest.approx(3.0)
    assert calc.evaluate_expression('factorial(5)') == pytest.approx(120.0)
    assert calc.evaluate_expression('abs(-5)') == pytest.approx(5.0)

    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('sqrt(-1)')

    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('factorial(-1)')

    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('factorial(2.5)')


def test_evaluate_expression_constants_and_power():
    calc = Calculator()
    assert calc.evaluate_expression('π') == pytest.approx(math.pi)
    assert calc.evaluate_expression('e') == pytest.approx(math.e)
    assert calc.evaluate_expression('2^3') == pytest.approx(8.0)

    calc.angle_mode = 'rad'
    assert calc.evaluate_expression('sin(π/2)') == pytest.approx(1.0)


def test_evaluate_expression_multiple_functions():
    calc = Calculator()
    assert calc.evaluate_expression('sin(30) + cos(60)') == pytest.approx(1.0)

    calc.angle_mode = 'rad'
    assert calc.evaluate_expression('sin(cos(0))') == pytest.approx(math.sin(1.0))


def test_evaluate_expression_error_cases():
    calc = Calculator()
    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('abc')

    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('"abc"')

    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('1/0')

    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('1 +')


def test_calculate_success():
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    calc.input_number('3')
    calc.calculate()
    assert calc.current == '5'
    assert calc.history == '2 + 3'
    assert calc.is_new_calculation is True


def test_calculate_with_display_operators():
    calc = Calculator()
    calc.input_number('6')
    calc.input_operator('×')
    calc.input_number('2')
    calc.calculate()
    assert calc.current == '12'
    assert calc.history == '6 × 2'

    calc = Calculator()
    calc.input_number('8')
    calc.input_operator('÷')
    calc.input_number('2')
    calc.calculate()
    assert calc.current == '4'
    assert calc.history == '8 ÷ 2'


def test_calculate_error_division_by_zero():
    calc = Calculator()
    calc.input_number('1')
    calc.input_operator('÷')
    calc.input_number('0')
    calc.calculate()
    assert calc.current == '错误'
    assert calc.history == '1 ÷ 0'
    assert calc.is_new_calculation is True


def test_calculate_inf_and_nan():
    calc = Calculator()
    calc.current = '1E309'
    calc.calculate()
    assert calc.current == '错误'

    calc = Calculator()
    calc.current = '1E309 - 1E309'
    calc.calculate()
    assert calc.current == '错误'


def test_format_result():
    calc = Calculator()
    assert calc.format_result(1e16) == '1.000000e+16'
    assert calc.format_result(1e-12) == '1.000000e-12'
    assert calc.format_result(0.0) == '0'
    assert calc.format_result(5.0) == '5'
    assert calc.format_result(2.5) == '2.5'
    assert calc.format_result(1 / 3) == '0.3333333333'
    assert calc.format_result(2.00000000001) == '2'
    assert calc.format_result(2.50000000001) == '2.5'
    assert calc.format_result(1.234567890123) == '1.2345678901'


def test_toggle_mode():
    calc = Calculator()
    assert calc.angle_mode == 'deg'
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    calc.toggle_mode()
    assert calc.angle_mode == 'deg'


def test_aliases_match_methods():
    calc = Calculator()
    calc.inputNumber('7')
    calc.inputOperator('+')
    calc.inputNumber('3')
    assert calc.evaluateExpression('7+3') == pytest.approx(10.0)
    calc.toggleMode()
    assert calc.angle_mode == 'rad'


def test_evaluate_expression_unknown_function_raises_error():
    calc = Calculator()
    with pytest.raises(ValueError, match='计算错误'):
        calc.evaluate_expression('foo(1)')


def test_format_result_small_number_without_decimal_point():
    calc = Calculator()
    # 1e-5 is above the 1e-10 scientific-notation threshold, and
    # str(1e-5) yields '1e-05', which contains no decimal point.
    assert calc.format_result(1e-5) == '1e-05'
