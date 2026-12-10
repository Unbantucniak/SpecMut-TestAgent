# Ground-truth fixed reference implementation of calculator.py (NEVER exposed to Agent)

import math
import re


class Calculator:
    def __init__(self, display_callback=None):
        self.current = '0'
        self.history = ''
        self.is_new_calculation = True
        self.angle_mode = 'deg'
        self.display_callback = display_callback
        self.update_display()

    def update_display(self):
        if callable(self.display_callback):
            self.display_callback(self.current, self.history)

    def input_number(self, num: str):
        s_num = str(num)
        if self.is_new_calculation:
            # [FIX CA-B5]: Leading decimal starts with '0.'
            self.current = '0.' if s_num == '.' else s_num
            self.is_new_calculation = False
        else:
            if s_num == '.':
                # [FIX CA-B5]: Reject duplicate decimal point within the active numeric operand
                last_token = re.split(r'[+\-*/×÷^()\s]+', self.current)[-1]
                if '.' in last_token:
                    return
                if self.current.endswith((' ', '(', '+', '-', '*', '/', '×', '÷', '^')):
                    self.current += '0.'
                else:
                    self.current += '.'
            elif self.current == '0':
                self.current = s_num
            else:
                self.current += s_num
        self.update_display()

    def input_operator(self, operator: str):
        if self.is_new_calculation and operator not in ('(', ')'):
            # [FIX CA-B2]: Chain binary operator directly onto self.current
            self.current = self.current + ' ' + operator + ' '
        else:
            if operator == '(':
                if self.current == '0' or self.is_new_calculation:
                    self.current = '('
                else:
                    self.current += '('
            elif operator == ')':
                self.current += ')'
            else:
                self.current += ' ' + operator + ' '
        self.is_new_calculation = False
        self.update_display()

    def input_function(self, func: str):
        if self.is_new_calculation:
            self.current = func + '('
        else:
            self.current += func + '('
        self.is_new_calculation = False
        self.update_display()

    def input_constant(self, constant: str):
        if self.is_new_calculation:
            self.current = constant
            self.is_new_calculation = False
        else:
            if self.current == '0':
                self.current = constant
            else:
                self.current += constant
        self.update_display()

    def clear_all(self):
        self.current = '0'
        self.history = ''
        self.is_new_calculation = True
        self.update_display()

    def clear_entry(self):
        self.current = '0'
        self.update_display()

    def delete_last(self):
        # [FIX CA-B5]: Remove entire spaced operator token (' op ') instead of leaving dangling spaces
        if len(self.current) >= 3 and self.current.endswith(' ') and self.current[-3] == ' ':
            trimmed = self.current[:-3]
            self.current = trimmed if trimmed else '0'
        elif len(self.current) > 1:
            self.current = self.current[:-1]
        else:
            self.current = '0'
        self.update_display()

    def to_radians(self, degrees: float) -> float:
        return degrees * math.pi / 180.0

    def to_degrees(self, radians: float) -> float:
        return radians * 180.0 / math.pi

    def factorial(self, n: float) -> float:
        if n < 0:
            return float('nan')
        if not (isinstance(n, int) or (isinstance(n, float) and n.is_integer())):
            return float('nan')
        n_int = int(n)
        if n_int == 0 or n_int == 1:
            return 1.0
        result = 1.0
        for i in range(2, n_int + 1):
            result *= i
        return result

    def _insert_implicit_multiplication(self, expression: str) -> str:
        # [FIX CA-B4]: Support implicit multiplication without disturbing scientific notation (e.g. 1e3)
        funcs = r'(?:sin|cos|tan|log|ln|sqrt|factorial|abs)\('
        expression = re.sub(rf'(\d|\)|π)(?=\(|π|{funcs})', r'\1*', expression)
        expression = re.sub(r'(\)|π)(?=e(?![a-zA-Z0-9_]))', r'\1*', expression)
        expression = re.sub(r'(\d)(?=e(?![+-]?\d|[a-zA-Z0-9_]))', r'\1*', expression)
        expression = re.sub(rf'(π|(?<![0-9.a-zA-Z_])e(?![0-9a-zA-Z_]))(?=\d|\(|π|{funcs})', r'\1*', expression)
        return expression

    def evaluate_function(self, expression: str) -> str:
        expression = self._insert_implicit_multiplication(expression)
        expression = expression.replace('π', str(math.pi))
        # [FIX CA-B1]: Replace only standalone constant 'e', preserving scientific notation (1e3, 6.12e-17)
        expression = re.sub(r'(?<![0-9.a-zA-Z_])e(?![0-9a-zA-Z_])', str(math.e), expression)

        func_regex = re.compile(r'(sin|cos|tan|log|ln|sqrt|factorial|abs)\(([^()]+)\)')
        while True:
            match = func_regex.search(expression)
            if not match:
                break

            func_name = match.group(1)
            arg_str = match.group(2)
            val = self.evaluate_expression(arg_str)

            if func_name == 'sin':
                angle = self.to_radians(val) if self.angle_mode == 'deg' else val
                res = math.sin(angle)
            elif func_name == 'cos':
                angle = self.to_radians(val) if self.angle_mode == 'deg' else val
                res = math.cos(angle)
            elif func_name == 'tan':
                angle = self.to_radians(val) if self.angle_mode == 'deg' else val
                # [FIX CA-B3]: Reject undefined tan(90 + 180k deg) where cos(angle) == 0
                if abs(math.cos(angle)) < 1e-12:
                    raise ValueError('计算错误')
                res = math.tan(angle)
            elif func_name == 'log':
                if val <= 0:
                    raise ValueError('计算错误')
                res = math.log10(val)
            elif func_name == 'ln':
                if val <= 0:
                    raise ValueError('计算错误')
                res = math.log(val)
            elif func_name == 'sqrt':
                if val < 0:
                    raise ValueError('计算错误')
                res = math.sqrt(val)
            elif func_name == 'factorial':
                res = self.factorial(val)
                if math.isnan(res):
                    raise ValueError('计算错误')
            elif func_name == 'abs':
                res = abs(val)
            else:
                raise ValueError('计算错误')

            expression = expression[:match.start()] + str(res) + expression[match.end():]

        expression = expression.replace('^', '**')
        return expression

    def evaluate_expression(self, expr: str) -> float:
        try:
            expr = self.evaluate_function(expr)
            result = eval(expr, {"__builtins__": None}, {})
            if isinstance(result, (int, float)):
                return float(result)
            raise ValueError('计算错误')
        except Exception:
            raise ValueError('计算错误')

    def calculate(self):
        try:
            self.history = self.current
            expression = self.current
            expression = expression.replace('×', '*')
            expression = expression.replace('÷', '/')
            result = self.evaluate_expression(expression)

            if math.isnan(result) or math.isinf(result):
                raise ValueError('计算错误')

            self.current = self.format_result(result)
            self.is_new_calculation = True
            self.update_display()
        except Exception:
            self.current = '错误'
            self.is_new_calculation = True
            self.update_display()

    def format_result(self, result: float) -> str:
        if abs(result) > 1e15 or (abs(result) < 1e-10 and result != 0):
            return f"{result:.6e}"

        if result.is_integer():
            return str(int(result))

        s = str(result)
        if '.' in s:
            decimal_places = len(s.split('.')[1])
            if decimal_places > 10:
                val = round(result, 10)
                if val.is_integer():
                    return str(int(val))
                formatted = f"{val:.10f}".rstrip('0').rstrip('.')
                return formatted if formatted else "0"

        return s

    def toggle_mode(self):
        self.angle_mode = 'rad' if self.angle_mode == 'deg' else 'deg'

    inputNumber = input_number
    inputOperator = input_operator
    inputFunction = input_function
    inputConstant = input_constant
    clearAll = clear_all
    clearEntry = clear_entry
    deleteLast = delete_last
    toRadians = to_radians
    toDegrees = to_degrees
    evaluateFunction = evaluate_function
    evaluateExpression = evaluate_expression
    formatResult = format_result
    toggleMode = toggle_mode
