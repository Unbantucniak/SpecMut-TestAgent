# Automated Test Defect Report — `calculator` (v2_specmut_code_spec)

- Total confirmed spec-violating defect tests preserved: **25**

## Defect Candidate #1: `test_scientific_notation_1e3_evaluates_to_1000`
- **Spec Clause**: Spec 2.1: scientific notation exponent 'e'/'E' must not be replaced with math.e; '1e3' must evaluate to 1000.0
- **Oracle Judge Rationale**: The test correctly expects '1e3' to evaluate as scientific notation, but the SUT returned 12.718..., showing it incorrectly transformed the exponent marker instead of parsing the numeric literal.
- **Observed Failure**: `assert 12.718281828459045 == 1000.0 ± 0.001
  
  comparison failed
  Obtained: 12.718281828459045
  Expected: 1000.0 ± 0.001`

```python
def test_scientific_notation_1e3_evaluates_to_1000():
    """Spec 2.1: '1e3' is 1000.0, exponent 'e' must not be replaced with math.e."""
    calc = Calculator()
    assert calc.evaluate_expression('1e3') == pytest.approx(1000.0)
```

## Defect Candidate #2: `test_scientific_notation_calculate_displays_1000`
- **Spec Clause**: Spec 2.1: scientific notation exponent 'e' must not be replaced with math.e; '1e3' must evaluate to 1000.0 and display '1000'.
- **Oracle Judge Rationale**: The test directly follows the specification, but the SUT misinterprets '1e3' by treating the exponent marker 'e' as math.e, producing '12.7182818285' instead of '1000'.
- **Observed Failure**: `AssertionError: assert '12.7182818285' == '1000'
  
  - 1000
  + 12.7182818285`

```python
def test_scientific_notation_calculate_displays_1000():
    """Spec 2.1: '1e3' displays as '1000' after calculate()."""
    calc = Calculator()
    calc.current = '1e3'
    calc.calculate()
    assert calc.current == '1000'
```

## Defect Candidate #3: `test_scientific_notation_negative_exponent_lowercase`
- **Spec Clause**: Spec 2.1: scientific notation 'e'/'E' must not be replaced by math.e; '1.5e-4' must evaluate as 0.00015.
- **Oracle Judge Rationale**: The test faithfully follows the specification, and the SUT incorrectly replaced the exponent marker in '1.5e-4' with math.e, causing a syntax error instead of returning 1.5e-4.
- **Observed Failure**: `ValueError: 计算错误`

```python
def test_scientific_notation_negative_exponent_lowercase():
    """Spec 2.1: '1.5e-4' == 0.00015."""
    calc = Calculator()
    assert calc.evaluate_expression('1.5e-4') == pytest.approx(1.5e-4)
```

## Defect Candidate #4: `test_sin_of_cos_90_deg_nested_float_with_e17`
- **Spec Clause**: Spec 2.1: scientific notation exponent 'e' in intermediate floating results such as '6.123233995736766e-17' must not be replaced with math.e; sin(cos(90)) in deg mode must evaluate normally.
- **Oracle Judge Rationale**: The test correctly expects evaluation of nested sin/cos with a floating result containing e-17, and the SUT fails because it incorrectly replaces that exponent 'e' with math.e, causing a syntax error.
- **Observed Failure**: `ValueError: 计算错误`

```python
def test_sin_of_cos_90_deg_nested_float_with_e17():
    """Spec 2.1: sin(cos(90)) in deg mode must evaluate (cos(90) yields 6.12e-17)."""
    calc = Calculator()
    expected = math.sin(math.radians(math.cos(math.radians(90))))
    assert calc.evaluate_expression('sin(cos(90))') == pytest.approx(expected)
```

## Defect Candidate #5: `test_sin_cos_90_via_calculate_not_error`
- **Spec Clause**: Spec 2.1: scientific-notation exponent 'e' in nested floating results must not be replaced with math.e; sin(cos(90)) must evaluate normally, not error.
- **Oracle Judge Rationale**: The test faithfully follows the explicit specification example, and the SUT produces '错误' instead of evaluating sin(cos(90)).
- **Observed Failure**: `AssertionError: assert '错误' != '错误'
 +  where '错误' = <sut.calculator.Calculator object at 0x0000016127158D70>.current`

```python
def test_sin_cos_90_via_calculate_not_error():
    """Spec 2.1: calculate() on sin(cos(90)) must NOT display '错误'."""
    calc = Calculator()
    calc.current = 'sin(cos(90))'
    calc.calculate()
    assert calc.current != '错误'
```

## Defect Candidate #6: `test_operator_after_calculate_continues_expression`
- **Spec Clause**: Spec 2.2.1: after calculate(), entering a binary operator must continue based on current value rather than append the next operand to the displayed result.
- **Oracle Judge Rationale**: The test exactly follows the specified sequence and expected result, but the SUT produced '54' instead of '9', showing it failed to continue the expression correctly after calculate().
- **Observed Failure**: `AssertionError: assert '54' == '9'
  
  - 9
  + 54`

```python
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
```

## Defect Candidate #7: `test_operator_after_calculate_with_multiplication`
- **Spec Clause**: Spec 2.2.1: after calculate(), entering a binary operator must continue the expression from current, not concatenate the next number onto it.
- **Oracle Judge Rationale**: The test correctly expects 10 * 3 = 30 after a completed calculation, but the SUT produced '103', showing it appended '3' to '10' instead of extending the expression with the '*' operator.
- **Observed Failure**: `AssertionError: assert '103' == '30'
  
  - 30
  + 103`

```python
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
```

## Defect Candidate #8: `test_initial_negative_number_via_operator`
- **Spec Clause**: Spec 2.2.1: initial '0', then '-', '5', '=' should yield '-5'.
- **Oracle Judge Rationale**: The test exactly follows the specified initial negative-number input flow, but the SUT produced '5' instead of '-5', violating the requirement.
- **Observed Failure**: `AssertionError: assert '5' == '-5'
  
  - -5
  + 5`

```python
def test_initial_negative_number_via_operator():
    """Spec 2.2.1: initial '0', press '-','5','=' => '-5'."""
    calc = Calculator()
    calc.input_operator('-')
    calc.input_number('5')
    calc.calculate()
    assert calc.current == '-5'
```

## Defect Candidate #9: `test_delete_last_reverts_operator_completely`
- **Spec Clause**: Spec 2.2.2: delete_last() must completely remove the last operator so '2 + ' becomes '2', not leave a dangling operator.
- **Oracle Judge Rationale**: The test faithfully follows the specification, and the SUT incorrectly leaves '2 +' instead of reverting to '2' after delete_last().
- **Observed Failure**: `AssertionError: assert '2 +' == '2'
  
  - 2
  + 2 +`

```python
def test_delete_last_reverts_operator_completely():
    """Spec 2.2.2: '2 + ' after one delete_last becomes '2' (no dangling operator)."""
    calc = Calculator()
    calc.input_number('2')
    calc.input_operator('+')
    assert calc.current == '2 + '
    calc.delete_last()
    assert calc.current == '2'
```

## Defect Candidate #10: `test_delete_last_then_new_operator_produces_valid_expression`
- **Spec Clause**: Spec 2.2.2: delete_last() should fully remove the last operator so '2 + ' becomes '2', allowing a new operator to form a valid expression.
- **Oracle Judge Rationale**: The test follows the specification and expects '6' after deleting '+', entering '*', and evaluating '2 * 3', but the SUT produces '错误', indicating the delete/edit state is broken.
- **Observed Failure**: `AssertionError: assert '错误' == '6'
  
  - 6
  + 错误`

```python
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
```

## Defect Candidate #11: `test_decimal_point_only_once_per_operand`
- **Spec Clause**: Spec 2.2.2: input_number('.') must allow only one decimal point per operand; extra '.' inputs are ignored, so '1','.','2','.','3' should produce '1.23'.
- **Oracle Judge Rationale**: The test faithfully follows the specification, while the SUT incorrectly accepts a second decimal point and produces '1.2.3'.
- **Observed Failure**: `AssertionError: assert '1.2.3' == '1.23'
  
  - 1.23
  + 1.2.3
  ?    +`

```python
def test_decimal_point_only_once_per_operand():
    """Spec 2.2.2: extra '.' characters are ignored: 1 . 2 . 3 -> '1.23'."""
    calc = Calculator()
    calc.input_number('1')
    calc.input_number('.')
    calc.input_number('2')
    calc.input_number('.')
    calc.input_number('3')
    assert calc.current == '1.23'
```

## Defect Candidate #12: `test_nested_abs_sin_180`
- **Spec Clause**: Spec 2.1 and 2.3.1: scientific notation 'e' in nested floating results must not be replaced by math.e; abs(sin(180)) must evaluate without error.
- **Oracle Judge Rationale**: The SUT incorrectly replaced the exponent 'e' in sin(180)'s floating result with math.e, corrupting the expression and raising ValueError despite the test's correct expected behavior.
- **Observed Failure**: `ValueError: 计算错误`

```python
def test_nested_abs_sin_180():
    """Spec 2.3.1: abs(sin(180)) should evaluate (≈ 0) without error."""
    calc = Calculator()
    expected = abs(math.sin(math.radians(180)))
    assert calc.evaluate_expression('abs(sin(180))') == pytest.approx(expected, abs=1e-12)
```

## Defect Candidate #13: `test_tan_90_deg_raises`
- **Spec Clause**: Spec 2.3.2: tan(x) singularity in deg mode at x = 90 + 180k must raise ValueError in evaluate_expression.
- **Oracle Judge Rationale**: The test correctly calls evaluate_expression('tan(90)') under the default 'deg' mode, and the specification explicitly requires this undefined tangent to raise ValueError, but the SUT did not raise.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_tan_90_deg_raises():
    """Spec 2.3.2: tan(90) in deg mode is undefined -> ValueError."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('tan(90)')
```

## Defect Candidate #14: `test_tan_270_deg_raises`
- **Spec Clause**: Spec 2.3.2: tan(x) is undefined at x = 90 + 180k in degree mode and must raise ValueError.
- **Oracle Judge Rationale**: The test correctly expects tan(270) in degree mode to raise ValueError, but the SUT did not raise, violating the tangent singularity rule.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_tan_270_deg_raises():
    """Spec 2.3.2: tan(270) = tan(90+180) is undefined -> ValueError."""
    calc = Calculator()
    with pytest.raises(ValueError):
        calc.evaluate_expression('tan(270)')
```

## Defect Candidate #15: `test_tan_90_deg_calculate_sets_error_display`
- **Spec Clause**: Spec 2.3.2: tan(x) at deg x=90+180k must raise ValueError and calculate() must display '错误', not a huge pseudo-value.
- **Oracle Judge Rationale**: The test faithfully follows the specification, but the SUT returned '1.633124e+16' for tan(90) instead of treating it as a math error.
- **Observed Failure**: `AssertionError: assert '1.633124e+16' == '错误'
  
  - 错误
  + 1.633124e+16`

```python
def test_tan_90_deg_calculate_sets_error_display():
    """Spec 2.3.2: calculate() on tan(90) displays '错误'."""
    calc = Calculator()
    calc.current = 'tan(90)'
    calc.calculate()
    assert calc.current == '错误'
```

## Defect Candidate #16: `test_tan_rad_mode_singularity_raises`
- **Spec Clause**: Spec 2.3.2: in rad mode, tan(x) must raise ValueError when abs(cos(x)) < 1e-12
- **Oracle Judge Rationale**: The test uses tan(pi/2), whose cosine is about 6.12e-17, so the specification requires a ValueError and the SUT failed to raise it.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_tan_rad_mode_singularity_raises():
    """Spec 2.3.2: in rad mode, |cos(x)| < 1e-12 -> math error."""
    calc = Calculator()
    calc.toggle_mode()
    assert calc.angle_mode == 'rad'
    with pytest.raises(ValueError):
        calc.evaluate_expression(f'tan({math.pi / 2})')
```

## Defect Candidate #17: `test_implicit_mul_number_pi`
- **Spec Clause**: Spec 2.3.3: implicit multiplication when a number is adjacent to a constant, e.g. '2π' must be treated as 2 * π
- **Oracle Judge Rationale**: The test faithfully expects '2π' to evaluate to 2 * π, but the SUT returned 23.14159..., indicating it incorrectly concatenated the digit and π instead of applying implicit multiplication.
- **Observed Failure**: `assert 23.141592653589793 == 6.283185307179586 ± 6.3e-06
  
  comparison failed
  Obtained: 23.141592653589793
  Expected: 6.283185307179586 ± 6.3e-06`

```python
def test_implicit_mul_number_pi():
    """Spec 2.3.3: '2π' == 2 * π (not 23.14...)."""
    calc = Calculator()
    assert calc.evaluate_expression('2π') == pytest.approx(2 * math.pi)
```

## Defect Candidate #18: `test_implicit_mul_number_e`
- **Spec Clause**: Spec 2.3.3: '2e' must be treated as implicit multiplication 2 * math.e; Spec 2.1 distinguishes constant e from scientific-notation exponent e.
- **Oracle Judge Rationale**: The test correctly expects '2e' to evaluate as 2 * math.e, but the SUT produced 22.718281828459045 by concatenating '2' with the replacement text for e instead of applying implicit multiplication.
- **Observed Failure**: `assert 22.718281828459045 == 5.43656365691809 ± 5.4e-06
  
  comparison failed
  Obtained: 22.718281828459045
  Expected: 5.43656365691809 ± 5.4e-06`

```python
def test_implicit_mul_number_e():
    """Spec 2.3.3: '2e' == 2 * math.e (constant e, implicit multiply)."""
    calc = Calculator()
    assert calc.evaluate_expression('2e') == pytest.approx(2 * math.e)
```

## Defect Candidate #19: `test_implicit_mul_number_function`
- **Spec Clause**: Spec 2.3.3: implicit multiplication between a number and function name, e.g. '2sqrt(9)' must evaluate as 2 * sqrt(9) = 6.
- **Oracle Judge Rationale**: The test faithfully follows the specification, and the SUT incorrectly evaluates '2sqrt(9)' as 23.0 instead of 6.0.
- **Observed Failure**: `assert 23.0 == 6.0 ± 6.0e-06
  
  comparison failed
  Obtained: 23.0
  Expected: 6.0 ± 6.0e-06`

```python
def test_implicit_mul_number_function():
    """Spec 2.3.3: '2sqrt(9)' == 6 (not 23)."""
    calc = Calculator()
    assert calc.evaluate_expression('2sqrt(9)') == pytest.approx(6.0)
```

## Defect Candidate #20: `test_implicit_mul_number_paren`
- **Spec Clause**: Spec 2.3.3 implicit multiplication: number followed by '(' must be treated as multiplication, e.g. 2(3+4) = 14
- **Oracle Judge Rationale**: The test faithfully follows the specification, and the SUT failed to transform implicit multiplication before eval, causing '2(3+4)' to be interpreted as a function call and raising ValueError.
- **Observed Failure**: `ValueError: 计算错误`

```python
def test_implicit_mul_number_paren():
    """Spec 2.3.3: '2(3+4)' == 14."""
    calc = Calculator()
    assert calc.evaluate_expression('2(3+4)') == pytest.approx(14.0)
```

## Defect Candidate #21: `test_implicit_mul_paren_paren`
- **Spec Clause**: Spec 2.3.3: implicit multiplication for '(2)(3)' must evaluate as 2 * 3 = 6
- **Oracle Judge Rationale**: The test accurately checks the specified implicit multiplication case; the SUT failed to insert multiplication between adjacent parentheses and raised '计算错误' instead of returning 6.0.
- **Observed Failure**: `ValueError: 计算错误`

```python
def test_implicit_mul_paren_paren():
    """Spec 2.3.3: '(2)(3)' == 6."""
    calc = Calculator()
    assert calc.evaluate_expression('(2)(3)') == pytest.approx(6.0)
```

## Defect Candidate #22: `test_implicit_mul_number_pi_via_input_and_calculate`
- **Spec Clause**: Spec 2.3.3 implicit multiplication: number adjacent to constant (2π) must be treated as 2 * π, not concatenated
- **Oracle Judge Rationale**: The test correctly expects inputting 2 then π and calculating to yield 2π, while the SUT produced 23.1415926536 by concatenating the characters instead of performing implicit multiplication.
- **Observed Failure**: `assert 23.1415926536 == 6.283185307179586 ± 6.3e-09
  
  comparison failed
  Obtained: 23.1415926536
  Expected: 6.283185307179586 ± 6.3e-09`

```python
def test_implicit_mul_number_pi_via_input_and_calculate():
    """Spec 2.3.3: 2 then π via input_constant, calculate -> 2*π."""
    calc = Calculator()
    calc.input_number('2')
    calc.input_constant('π')
    calc.calculate()
    assert calc.current != '错误'
    assert float(calc.current) == pytest.approx(2 * math.pi, rel=1e-9)
```

## Defect Candidate #23: `test_implicit_mul_number_sqrt_via_input_and_calculate`
- **Spec Clause**: Spec 2.3.3: implicit multiplication between a number and a function call, e.g. 2sqrt(9) must evaluate as 2 * sqrt(9) = 6
- **Oracle Judge Rationale**: The test follows the specified input flow and expects implicit multiplication, but the SUT concatenated the results into '23' instead of computing '6', directly violating the implicit multiplication requirement.
- **Observed Failure**: `AssertionError: assert '23' == '6'
  
  - 6
  + 23`

```python
def test_implicit_mul_number_sqrt_via_input_and_calculate():
    """Spec 2.3.3: 2sqrt(9) via input flow -> 6."""
    calc = Calculator()
    calc.input_number('2')
    calc.input_function('sqrt')
    calc.input_number('9')
    calc.input_operator(')')
    calc.calculate()
    assert calc.current == '6'
```

## Defect Candidate #24: `test_implicit_mul_number_paren_via_input_and_calculate`
- **Spec Clause**: Spec 2.3.3: implicit multiplication for `2(3 + 4)` must evaluate to `14`
- **Oracle Judge Rationale**: The test follows the specified input flow and expects the required implicit multiplication result, but the SUT returned `'错误'` instead of evaluating `2(3+4)` as `14`.
- **Observed Failure**: `AssertionError: assert '错误' == '14'
  
  - 14
  + 错误`

```python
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
```

## Defect Candidate #25: `test_implicit_mul_parens_parens_via_input_and_calculate`
- **Spec Clause**: Spec 2.3.3: implicit multiplication for `(2)(3)` must evaluate to 6.
- **Oracle Judge Rationale**: The test faithfully inputs `(2)(3)` and expects 6, but the SUT returns `'错误'`, violating the required implicit multiplication behavior.
- **Observed Failure**: `AssertionError: assert '错误' == '6'
  
  - 6
  + 错误`

```python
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
```
