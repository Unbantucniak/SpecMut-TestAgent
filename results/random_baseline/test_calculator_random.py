import pytest
from sut.calculator import Calculator

RANDOM_EXPRS = [('rand_arith_0', '31 + -36'), ('rand_func_1', 'ln(2)'), ('rand_expr_2', '(4 + 3) * 1'), ('rand_seq_3', '9 + 2 ^ 2'), ('rand_arith_4', '25 + 4'), ('rand_func_5', 'sin(0)'), ('rand_expr_6', '(4 + 4) * 5'), ('rand_seq_7', '1 + 9 ^ 2'), ('rand_arith_8', '-25 / 41'), ('rand_func_9', 'log(90)'), ('rand_expr_10', '(10 + 5) * 1'), ('rand_seq_11', '3 + 7 ^ 2'), ('rand_arith_12', '-7 - -15'), ('rand_func_13', 'log(30)'), ('rand_expr_14', '(2 + 2) * 4'), ('rand_seq_15', '2 + 6 ^ 2'), ('rand_arith_16', '-6 * 27'), ('rand_func_17', 'sin(90)'), ('rand_expr_18', '(9 + 2) * 4'), ('rand_seq_19', '2 + 9 ^ 2'), ('rand_arith_20', '-13 * 30'), ('rand_func_21', 'log(0)'), ('rand_expr_22', '(1 + 4) * 3'), ('rand_seq_23', '2 + 4 ^ 2'), ('rand_arith_24', '-38 * -2'), ('rand_func_25', 'abs(30)'), ('rand_expr_26', '(3 + 6) * 3'), ('rand_seq_27', '4 + 5 ^ 2'), ('rand_arith_28', '39 + 37'), ('rand_func_29', 'tan(180)'), ('rand_expr_30', '(4 + 3) * 4'), ('rand_seq_31', '7 + 5 ^ 2'), ('rand_arith_32', '31 - 38'), ('rand_func_33', 'sqrt(-4)'), ('rand_expr_34', '(4 + 1) * 3'), ('rand_seq_35', '7 + 5 ^ 2'), ('rand_arith_36', '-42 * -23'), ('rand_func_37', 'log(90)'), ('rand_expr_38', '(7 + 8) * 2'), ('rand_seq_39', '5 + 3 ^ 2'), ('rand_arith_40', '-19 * 45'), ('rand_func_41', 'factorial(45)'), ('rand_expr_42', '(6 + 4) * 2'), ('rand_seq_43', '9 + 8 ^ 2'), ('rand_arith_44', '-39 + 46'), ('rand_func_45', 'cos(1)'), ('rand_expr_46', '(3 + 7) * 5'), ('rand_seq_47', '2 + 7 ^ 2'), ('rand_arith_48', '-2 / 26'), ('rand_func_49', 'ln(180)'), ('rand_expr_50', '(1 + 2) * 5'), ('rand_seq_51', '5 + 6 ^ 2'), ('rand_arith_52', '-36 / -13'), ('rand_func_53', 'tan(90)'), ('rand_expr_54', '(1 + 5) * 5'), ('rand_seq_55', '3 + 9 ^ 2'), ('rand_arith_56', '-37 * 30'), ('rand_func_57', 'log(1)'), ('rand_expr_58', '(6 + 3) * 5'), ('rand_seq_59', '9 + 1 ^ 2')]

@pytest.mark.parametrize('case_id,expr', RANDOM_EXPRS)
def test_calculator_random_invariants(case_id, expr):
    calc = Calculator()
    calc.current = expr
    calc.is_new_calculation = False
    calc.calculate()
    assert isinstance(calc.current, str) and len(calc.current) > 0

def test_calculator_random_button_fuzz():
    calc = Calculator()
    for d in ['1', '2', '+', '3']:
        if d in '+-*/': calc.input_operator(d)
        else: calc.input_number(d)
    calc.calculate()
    assert isinstance(calc.current, str)
