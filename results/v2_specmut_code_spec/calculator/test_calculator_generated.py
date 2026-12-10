"""
Pytest suite for sut/calculator.py, driven strictly by the Requirement Specification.

Oracle source: the specification document. Where the current implementation
deviates from the spec, tests intentionally assert the spec's expected
behaviour (they will fail against the buggy SUT, which is the point).
"""

import math

import pytest

from sut.calculator import Calculator


# ---------------------------------------------------------------------------
# Initial state
# ---------------------------------------------------------------------------

def test_initial_state_matches_spec():
    """Spec 1: initial current='0', history='', is_new_calculation=True, angle_mode='deg'."""
    calc = Calculator()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True
    assert calc.angle_mode == 'deg'

def test_addition_basic():
    """Spec 2.1: '+' yields arithmetic sum."""
    calc = Calculator()
    assert calc.evaluate_expression('2+3') == pytest.approx(5.0)

def test_subtraction_basic():
    """Spec 2.1: '-' yields arithmetic difference."""
    calc = Calculator()
    assert calc.evaluate_expression('10-4') == pytest.approx(6.0)

def test_multiplication_basic():
    """Spec 2.1: '*' yields product."""
    calc = Calculator()
    assert calc.evaluate_expression('6*7') == pytest.approx(42.0)

def test_division_basic():
    """Spec 2.1: '/' yields quotient."""
    calc = Calculator()
    assert calc.evaluate_expression('10/4') == pytest.approx(2.5)

def test_division_by_zero_evaluate_raises():
    """Spec 2.1: division-by-zero -> evaluate_expression raises ValueError."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('1/0')

def test_division_by_zero_calculate_sets_error_display():
    """Spec 2.1: divide-by-zero via calculate() -> current == '错误'."""
    calc = Calculator()
    calc.current = '1/0'
    calc.calculate()
    assert calc.current == '错误'

def test_multiplication_symbol_is_division_equivalent():
    """Spec 2.1: '×' symbol mapped to multiplication."""
    calc = Calculator()
    calc.current = '6×7'
    calc.calculate()
    assert calc.current == '42'

def test_division_symbol_is_division_equivalent():
    """Spec 2.1: '÷' symbol mapped to division."""
    calc = Calculator()
    calc.current = '10÷4'
    calc.calculate()
    assert calc.current == '2.5'

def test_power_operator():
    """Spec 2.1: '^' means exponentiation."""
    calc = Calculator()
    assert calc.evaluate_expression('2^10') == pytest.approx(1024.0)

def test_power_precedence_over_multiplication():
    """Spec 2.1: standard precedence -> power binds tighter than '*'. 2*3^2 == 18."""
    calc = Calculator()
    assert calc.evaluate_expression('2*3^2') == pytest.approx(18.0)

def test_parentheses_override_precedence():
    """Spec 2.1: parentheses group -> (2+3)*4 == 20."""
    calc = Calculator()
    assert calc.evaluate_expression('(2+3)*4') == pytest.approx(20.0)

def test_invalid_expression_raises_valueerror():
    """Spec 2.1: invalid expression -> ValueError."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('abc')

def test_standalone_e_replace_to_eulers_number():
    """Spec 2.1: standalone 'e' -> math.e."""
    calc = Calculator()
    assert calc.evaluate_expression('e') == pytest.approx(math.e)

def test_scientific_notation_negative_exponent_uppercase():
    """Spec 2.1: '1.5E-4' == 0.00015 (uppercase E allowed)."""
    calc = Calculator()
    assert calc.evaluate_expression('1.5E-4') == pytest.approx(1.5e-4)

def test_scientific_notation_uppercase_E():
    """Spec 2.1: '1E3' must evaluate to 1000.0."""
    calc = Calculator()
    assert calc.evaluate_expression('1E3') == pytest.approx(1000.0)

def test_sin_zero_degrees():
    """Spec 2.3.1: sin(0) in deg mode == 0."""
    calc = Calculator()
    assert calc.evaluate_expression('sin(0)') == pytest.approx(0.0, abs=1e-12)

def test_sin_90_degrees():
    """Spec 2.3.1: sin(90) in deg mode == 1."""
    calc = Calculator()
    assert calc.evaluate_expression('sin(90)') == pytest.approx(1.0, abs=1e-12)

def test_sin_rad_mode_uses_radians():
    """Spec 2.3.1 + toggle_mode: in rad mode sin(90) uses radians (sin 90)."""
    calc = Calculator()
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    assert calc.evaluate_expression('sin(90)') == pytest.approx(math.sin(90.0))

def test_cos_zero_degrees():
    """Spec 2.3.1: cos(0) in deg mode == 1."""
    calc = Calculator()
    assert calc.evaluate_expression('cos(0)') == pytest.approx(1.0)

def test_tan_45_degrees():
    """Spec 2.3.1: tan(45) in deg mode == 1."""
    calc = Calculator()
    assert calc.evaluate_expression('tan(45)') == pytest.approx(1.0, abs=1e-9)

def test_log_base10_of_100():
    """Spec 2.3.1: log is base-10 -> log(100) == 2."""
    calc = Calculator()
    assert calc.evaluate_expression('log(100)') == pytest.approx(2.0)

def test_ln_of_one():
    """Spec 2.3.1: ln(1) == 0."""
    calc = Calculator()
    assert calc.evaluate_expression('ln(1)') == pytest.approx(0.0)

def test_ln_of_e():
    """Spec 2.3.1 + 2.1: ln(e) == 1 (constant 'e' replaced with math.e)."""
    calc = Calculator()
    assert calc.evaluate_expression('ln(e)') == pytest.approx(1.0)

def test_sqrt_of_sixteen():
    """Spec 2.3.1: sqrt(16) == 4."""
    calc = Calculator()
    assert calc.evaluate_expression('sqrt(16)') == pytest.approx(4.0)

def test_factorial_of_five():
    """Spec 2.3.1: factorial(5) == 120."""
    calc = Calculator()
    assert calc.evaluate_expression('factorial(5)') == pytest.approx(120.0)

def test_factorial_zero_is_one():
    """Spec 2.3.1: factorial(0) == 1 (0! == 1)."""
    calc = Calculator()
    assert calc.evaluate_expression('factorial(0)') == pytest.approx(1.0)

def test_factorial_float_integral_value_accepted():
    """Spec 2.3.1: factorial(5.0) == 120 (integral float is acceptable)."""
    calc = Calculator()
    assert calc.evaluate_expression('factorial(5.0)') == pytest.approx(120.0)

def test_abs_negative():
    """Spec 2.3.1: abs(-7) == 7."""
    calc = Calculator()
    assert calc.evaluate_expression('abs(-7)') == pytest.approx(7.0)

def test_nested_sin_cos():
    """Spec 2.3.1: sin(cos(0)) in deg mode evaluates correctly."""
    calc = Calculator()
    expected = math.sin(math.radians(math.cos(math.radians(0))))
    assert calc.evaluate_expression('sin(cos(0))') == pytest.approx(expected)

def test_log_negative_raises():
    """Spec 2.3.2: log(x) requires x > 0 -> log(-1) raises."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('log(-1)')

def test_log_zero_raises():
    """Spec 2.3.2: log(x) requires x > 0 -> log(0) raises."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('log(0)')

def test_ln_negative_raises():
    """Spec 2.3.2: ln(x) requires x > 0 -> ln(-1) raises."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('ln(-1)')

def test_ln_zero_raises():
    """Spec 2.3.2: ln(x) requires x > 0 -> ln(0) raises."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('ln(0)')

def test_sqrt_negative_raises():
    """Spec 2.3.2: sqrt(x) requires x >= 0 -> sqrt(-1) raises."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('sqrt(-1)')

def test_sqrt_zero_is_valid():
    """Spec 2.3.2 boundary: sqrt(0) == 0 (allowed)."""
    calc = Calculator()
    assert calc.evaluate_expression('sqrt(0)') == pytest.approx(0.0)

def test_factorial_negative_raises():
    """Spec 2.3.2: factorial requires n >= 0 -> factorial(-1) raises."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('factorial(-1)')

def test_factorial_non_integer_raises():
    """Spec 2.3.2: factorial(2.5) is invalid -> raises."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('factorial(2.5)')

def test_to_radians():
    """Spec 1: 180 degrees == π radians."""
    calc = Calculator()
    assert calc.to_radians(180) == pytest.approx(math.pi)

def test_to_degrees():
    """Spec 1: π radians == 180 degrees."""
    calc = Calculator()
    assert calc.to_degrees(math.pi) == pytest.approx(180.0)

def test_toggle_mode_cycles():
    """Spec 1: toggle_mode() flips deg <-> rad."""
    calc = Calculator()
    assert calc.angle_mode == 'deg'
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    calc.toggle_mode()
    assert calc.angle_mode == 'deg'

def test_format_result_integer():
    """Spec: integer-valued results display without decimal point."""
    calc = Calculator()
    assert calc.format_result(5.0) == '5'

def test_format_result_zero():
    """Spec: 0.0 -> '0'."""
    calc = Calculator()
    assert calc.format_result(0.0) == '0'

def test_format_result_decimal():
    """Spec: 3.14 -> '3.14' (short decimal preserved)."""
    calc = Calculator()
    assert calc.format_result(3.14) == '3.14'

def test_format_result_above_large_threshold_uses_sci():
    """Spec 2.1: abs(result) > 1e15 -> scientific notation."""
    calc = Calculator()
    result = calc.format_result(1e16)
    assert 'e' in result.lower()

def test_format_result_at_large_threshold_is_integer():
    """Spec 2.1 boundary: abs == 1e15 is NOT > 1e15 -> integer formatting."""
    calc = Calculator()
    assert calc.format_result(1e15) == '1000000000000000'

def test_format_result_below_small_threshold_uses_sci():
    """Spec 2.1: nonzero abs(result) < 1e-10 -> scientific notation."""
    calc = Calculator()
    result = calc.format_result(1e-11)
    assert 'e' in result.lower()

def test_clear_all_resets_state():
    """Spec 1: clear_all() resets current, history, is_new_calculation."""
    calc = Calculator()
    calc.input_number('5')
    calc.input_operator('+')
    calc.input_number('3')
    calc.clear_all()
    assert calc.current == '0'
    assert calc.history == ''
    assert calc.is_new_calculation is True

def test_clear_entry_resets_current_only():
    """Spec 1: clear_entry() resets current display to '0'."""
    calc = Calculator()
    calc.input_number('5')
    calc.clear_entry()
    assert calc.current == '0'

def test_delete_last_on_single_char_resets_to_zero():
    """Spec: delete_last() on a single-char current yields '0'."""
    calc = Calculator()
    calc.input_number('7')
    assert calc.current == '7'
    calc.delete_last()
    assert calc.current == '0'

def test_display_callback_receives_updates():
    """Spec 1: display_callback is called on state changes with (current, history)."""
    calls = []

    def cb(current, history):
        calls.append((current, history))

    calc = Calculator(display_callback=cb)
    assert calls == [('0', '')]
    calc.input_number('5')
    assert calls[-1] == ('5', '')

def test_input_number_replaces_leading_zero_with_nonzero_digit():
    """Spec: entering a nonzero digit after a lone leading zero replaces it."""
    calc = Calculator()
    calc.input_number('0')
    assert calc.current == '0'
    calc.input_number('7')
    assert calc.current == '7'

def test_input_number_accepts_decimal_point_after_zero():
    """Spec: decimal point after a lone leading zero yields '0.'."""
    calc = Calculator()
    calc.input_number('0')
    calc.input_number('.')
    assert calc.current == '0.'

def test_operator_at_start_initializes_history():
    """Spec: operator pressed on a fresh calculation records history from current zero."""
    calc = Calculator()
    calc.input_operator('+')
    assert calc.history == '0 + '
    assert calc.current == '0'
    assert calc.is_new_calculation is False

def test_open_parenthesis_at_start_sets_current():
    """Spec: '(' on a fresh calculation replaces the initial zero."""
    calc = Calculator()
    calc.input_operator('(')
    assert calc.current == '('
    assert calc.is_new_calculation is False

def test_open_parenthesis_after_zero_replaces_zero():
    """Spec: '(' after an explicit zero replaces that zero."""
    calc = Calculator()
    calc.input_number('0')
    calc.input_operator('(')
    assert calc.current == '('

def test_open_parenthesis_appends_after_existing_digits():
    """Spec: '(' after existing digits appends to the expression."""
    calc = Calculator()
    calc.input_number('5')
    calc.input_operator('(')
    assert calc.current == '5('

def test_close_parenthesis_appends():
    """Spec: ')' closes a grouped sub-expression in the display."""
    calc = Calculator()
    calc.input_operator('(')
    calc.input_number('2')
    calc.input_operator(')')
    assert calc.current == '(2)'

def test_function_at_start_initializes_current():
    """Spec: function key on a fresh calculation starts 'func('."""
    calc = Calculator()
    calc.input_function('sin')
    assert calc.current == 'sin('
    assert calc.is_new_calculation is False

def test_function_after_open_parenthesis_appends():
    """Spec: function key after '(' appends the nested function start."""
    calc = Calculator()
    calc.input_operator('(')
    calc.input_function('cos')
    assert calc.current == '(cos('

def test_constant_at_start_sets_current():
    """Spec: constant key on a fresh calculation replaces initial zero."""
    calc = Calculator()
    calc.input_constant('π')
    assert calc.current == 'π'
    assert calc.is_new_calculation is False

def test_constant_after_zero_replaces_zero():
    """Spec: constant key after an explicit zero replaces that zero."""
    calc = Calculator()
    calc.input_number('0')
    calc.input_constant('e')
    assert calc.current == 'e'

def test_constant_after_open_parenthesis_appends():
    """Spec: constant key after '(' appends the constant to the expression."""
    calc = Calculator()
    calc.input_operator('(')
    calc.input_constant('π')
    assert calc.current == '(π'

def test_delete_last_removes_one_character():
    """Spec: delete_last() removes exactly the rightmost character."""
    calc = Calculator()
    calc.input_number('1')
    calc.input_number('2')
    assert calc.current == '12'
    calc.delete_last()
    assert calc.current == '1'

def test_unknown_function_raises_value_error():
    """Spec 2.3.2: unsupported function names are invalid -> ValueError."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('foo(1)')

def test_evaluate_expression_non_numeric_result_raises():
    """Spec 2.1: expression must evaluate to a number -> non-numeric raises."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('"a"')

def test_calculate_non_finite_result_sets_error():
    """Spec 2.1: non-finite result (overflow) is an error."""
    calc = Calculator()
    calc.current = '1E309'
    calc.calculate()
    assert calc.current == '错误'

def test_format_result_many_decimals_rounds_to_integer():
    """Spec: >10 decimal places are rounded to 10; integral result drops '.0'."""
    calc = Calculator()
    assert calc.format_result(1.00000000001) == '1'

def test_format_result_many_decimals_rounds_to_ten_places():
    """Spec: >10 decimal places are rounded to at most 10 decimal places."""
    calc = Calculator()
    assert calc.format_result(1.23456789012) == '1.2345678901'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.1: scientific notation exponent 'e'/'E' must not be replaced with math.e; '1e3' must evaluate to 1000.0]
def test_scientific_notation_1e3_evaluates_to_1000():
    """Spec 2.1: '1e3' is 1000.0, exponent 'e' must not be replaced with math.e."""
    calc = Calculator()
    assert calc.evaluate_expression('1e3') == pytest.approx(1000.0)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.1: scientific notation exponent 'e' must not be replaced with math.e; '1e3' must evaluate to 1000.0 and display '1000'.]
def test_scientific_notation_calculate_displays_1000():
    """Spec 2.1: '1e3' displays as '1000' after calculate()."""
    calc = Calculator()
    calc.current = '1e3'
    calc.calculate()
    assert calc.current == '1000'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.1: scientific notation 'e'/'E' must not be replaced by math.e; '1.5e-4' must evaluate as 0.00015.]
def test_scientific_notation_negative_exponent_lowercase():
    """Spec 2.1: '1.5e-4' == 0.00015."""
    calc = Calculator()
    assert calc.evaluate_expression('1.5e-4') == pytest.approx(1.5e-4)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.1: scientific notation exponent 'e' in intermediate floating results such as '6.123233995736766e-17' must not be replaced with math.e; sin(cos(90)) in deg mode must evaluate normally.]
def test_sin_of_cos_90_deg_nested_float_with_e17():
    """Spec 2.1: sin(cos(90)) in deg mode must evaluate (cos(90) yields 6.12e-17)."""
    calc = Calculator()
    expected = math.sin(math.radians(math.cos(math.radians(90))))
    assert calc.evaluate_expression('sin(cos(90))') == pytest.approx(expected)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.1: scientific-notation exponent 'e' in nested floating results must not be replaced with math.e; sin(cos(90)) must evaluate normally, not error.]
def test_sin_cos_90_via_calculate_not_error():
    """Spec 2.1: calculate() on sin(cos(90)) must NOT display '错误'."""
    calc = Calculator()
    calc.current = 'sin(cos(90))'
    calc.calculate()
    assert calc.current != '错误'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.1: after calculate(), entering a binary operator must continue based on current value rather than append the next operand to the displayed result.]
def test_operator_after_calculate_continues_expression():
    """Spec 2.2.1: after 2+3=5, entering '+','4','=' must give 9 (not 54)."""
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

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.1: after calculate(), entering a binary operator must continue the expression from current, not concatenate the next number onto it.]
def test_operator_after_calculate_with_multiplication():
    """Spec 2.2.1: after calculate(), '*' should extend expression from current, not concatenate."""
    calc = Calculator()
    calc.input_number('5')
    calc.input_operator('*')
    calc.input_number('2')
    calc.calculate()
    assert calc.current == '10'

    calc.input_operator('*')
    calc.input_number('3')
    calc.calculate()
    assert calc.current == '30'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.1: initial '0', then '-', '5', '=' should yield '-5'.]
def test_initial_negative_number_via_operator():
    """Spec 2.2.1: initial '0', press '-','5','=' => '-5'."""
    calc = Calculator()
    calc.input_operator('-')
    calc.input_number('5')
    calc.calculate()
    assert calc.current == '-5'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.2: delete_last() must completely remove the last operator so '2 + ' becomes '2', not leave a dangling operator.]
def test_delete_last_reverts_operator_completely():
    """Spec 2.2.2: '2 + ' after one delete_last becomes '2' (no dangling operator)."""
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    assert calc.current == '2 + '
    calc.delete_last()
    assert calc.current == '2'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.2: delete_last() should fully remove the last operator so '2 + ' becomes '2', allowing a new operator to form a valid expression.]
def test_delete_last_then_new_operator_produces_valid_expression():
    """Spec 2.2.2: delete_last removes '+', then '*' can be used safely -> 6."""
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    calc.delete_last()
    calc.input_operator('*')
    calc.input_number('3')
    calc.calculate()
    assert calc.current == '6'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.2: input_number('.') must allow only one decimal point per operand; extra '.' inputs are ignored, so '1','.','2','.','3' should produce '1.23'.]
def test_decimal_point_only_once_per_operand():
    """Spec 2.2.2: extra '.' characters are ignored: 1 . 2 . 3 -> '1.23'."""
    calc = Calculator()
    calc.input_number('1')
    calc.input_number('.')
    calc.input_number('2')
    calc.input_number('.')
    calc.input_number('3')
    assert calc.current == '1.23'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.1 and 2.3.1: scientific notation 'e' in nested floating results must not be replaced by math.e; abs(sin(180)) must evaluate without error.]
def test_nested_abs_sin_180():
    """Spec 2.3.1: abs(sin(180)) should evaluate (≈ 0) without error."""
    calc = Calculator()
    expected = abs(math.sin(math.radians(180)))
    assert calc.evaluate_expression('abs(sin(180))') == pytest.approx(expected, abs=1e-12)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.2: tan(x) singularity in deg mode at x = 90 + 180k must raise ValueError in evaluate_expression.]
def test_tan_90_deg_raises():
    """Spec 2.3.2: tan(90) in deg mode is undefined -> ValueError."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('tan(90)')

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.2: tan(x) is undefined at x = 90 + 180k in degree mode and must raise ValueError.]
def test_tan_270_deg_raises():
    """Spec 2.3.2: tan(270) = tan(90+180) is undefined -> ValueError."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('tan(270)')

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.2: tan(x) at deg x=90+180k must raise ValueError and calculate() must display '错误', not a huge pseudo-value.]
def test_tan_90_deg_calculate_sets_error_display():
    """Spec 2.3.2: calculate() on tan(90) displays '错误'."""
    calc = Calculator()
    calc.current = 'tan(90)'
    calc.calculate()
    assert calc.current == '错误'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.2: in rad mode, tan(x) must raise ValueError when abs(cos(x)) < 1e-12]
def test_tan_rad_mode_singularity_raises():
    """Spec 2.3.2: in rad mode, |cos(x)| < 1e-12 -> math error."""
    calc = Calculator()
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    with pytest.raises(ValueError):
        calc.evaluate_expression(f'tan({math.pi / 2})')

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3: implicit multiplication when a number is adjacent to a constant, e.g. '2π' must be treated as 2 * π]
def test_implicit_mul_number_pi():
    """Spec 2.3.3: '2π' == 2 * π (not 23.14...)."""
    calc = Calculator()
    assert calc.evaluate_expression('2π') == pytest.approx(2 * math.pi)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3: '2e' must be treated as implicit multiplication 2 * math.e; Spec 2.1 distinguishes constant e from scientific-notation exponent e.]
def test_implicit_mul_number_e():
    """Spec 2.3.3: '2e' == 2 * math.e (constant e, implicit multiply)."""
    calc = Calculator()
    assert calc.evaluate_expression('2e') == pytest.approx(2 * math.e)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3: implicit multiplication between a number and function name, e.g. '2sqrt(9)' must evaluate as 2 * sqrt(9) = 6.]
def test_implicit_mul_number_function():
    """Spec 2.3.3: '2sqrt(9)' == 6 (not 23)."""
    calc = Calculator()
    assert calc.evaluate_expression('2sqrt(9)') == pytest.approx(6.0)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3 implicit multiplication: number followed by '(' must be treated as multiplication, e.g. 2(3+4) = 14]
def test_implicit_mul_number_paren():
    """Spec 2.3.3: '2(3+4)' == 14."""
    calc = Calculator()
    assert calc.evaluate_expression('2(3+4)') == pytest.approx(14.0)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3: implicit multiplication for '(2)(3)' must evaluate as 2 * 3 = 6]
def test_implicit_mul_paren_paren():
    """Spec 2.3.3: '(2)(3)' == 6."""
    calc = Calculator()
    assert calc.evaluate_expression('(2)(3)') == pytest.approx(6.0)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3 implicit multiplication: number adjacent to constant (2π) must be treated as 2 * π, not concatenated]
def test_implicit_mul_number_pi_via_input_and_calculate():
    """Spec 2.3.3: 2 then π via input_constant, calculate -> 2*π."""
    calc = Calculator()
    calc.input_number('2')
    calc.input_constant('π')
    calc.calculate()
    assert calc.current != '错误'
    assert float(calc.current) == pytest.approx(2 * math.pi, rel=1e-9)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3: implicit multiplication between a number and a function call, e.g. 2sqrt(9) must evaluate as 2 * sqrt(9) = 6]
def test_implicit_mul_number_sqrt_via_input_and_calculate():
    """Spec 2.3.3: 2sqrt(9) via input flow -> 6."""
    calc = Calculator()
    calc.input_number('2')
    calc.input_function('sqrt')
    calc.input_number('9')
    calc.input_operator(')')
    calc.calculate()
    assert calc.current == '6'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3: implicit multiplication for `2(3 + 4)` must evaluate to `14`]
def test_implicit_mul_number_paren_via_input_and_calculate():
    """Spec 2.3.3: 2(3+4) via input flow -> 14."""
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('(')
    calc.input_number('3')
    calc.input_operator('+')
    calc.input_number('4')
    calc.input_operator(')')
    calc.calculate()
    assert calc.current == '14'

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3: implicit multiplication for `(2)(3)` must evaluate to 6.]
def test_implicit_mul_parens_parens_via_input_and_calculate():
    """Spec 2.3.3: (2)(3) via input flow -> 6."""
    calc = Calculator()
    calc.input_operator('(')
    calc.input_number('2')
    calc.input_operator(')')
    calc.input_operator('(')
    calc.input_number('3')
    calc.input_operator(')')
    calc.calculate()
    assert calc.current == '6'
