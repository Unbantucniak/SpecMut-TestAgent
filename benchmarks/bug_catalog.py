"""
Ground-truth bug catalog and single-bug-fix generator for objective evaluation.
Each bug ID maps to a transformation that patches ONLY that single bug in the SUT source,
allowing the evaluator to attribute any failing test to the exact bug(s) it detects.
"""

import re
from dataclasses import dataclass
from typing import Callable, Dict, List


@dataclass(frozen=True)
class BugSpec:
    bug_id: str
    sut_name: str
    title: str
    description: str
    patch_fn: Callable[[str], str]


# --- order_processor single-bug patches ---

def _patch_ec_b1(src: str) -> str:
    return src.replace(
        'if len(order_details["items"]) > 1 and subtotal > 50.0:',
        'if subtotal > 50.0:',
        1,
    )


def _patch_ec_b2(src: str) -> str:
    return src.replace(
        'if is_member and subtotal > 100.0 and is_weekday:\n        discount_amount = 5.00',
        'if is_member and subtotal > 100.0 and is_weekday:\n        discount_amount += 5.00',
        1,
    )


def _patch_ec_b3(src: str) -> str:
    old = (
        '        if not (isinstance(product_id, str) and isinstance(quantity, int) and quantity > 0):\n'
        '            return {"status": "Error", "message": f"Invalid item data for product \'{product_id}\'."}'
    )
    new = (
        '        if not (isinstance(product_id, str) and isinstance(quantity, int) and not isinstance(quantity, bool) and quantity > 0):\n'
        '            error_messages.append(f"Invalid item data for product \'{product_id}\'.")\n'
        '            continue'
    )
    return src.replace(old, new, 1)


# --- calculator single-bug patches ---

def _patch_ca_b1(src: str) -> str:
    return src.replace(
        "expression = expression.replace('e', str(math.e))",
        "expression = re.sub(r'(?<![0-9.a-zA-Z_])e(?![0-9a-zA-Z_])', str(math.e), expression)",
        1,
    )


def _patch_ca_b2(src: str) -> str:
    return src.replace(
        "        if self.is_new_calculation and operator not in ('(', ')'):\n"
        "            self.history = self.current + ' ' + operator + ' '",
        "        if self.is_new_calculation and operator not in ('(', ')'):\n"
        "            self.current = self.current + ' ' + operator + ' '",
        1,
    )


def _patch_ca_b3(src: str) -> str:
    old = (
        "            elif func_name == 'tan':\n"
        "                angle = self.to_radians(val) if self.angle_mode == 'deg' else val\n"
        "                res = math.tan(angle)"
    )
    new = (
        "            elif func_name == 'tan':\n"
        "                angle = self.to_radians(val) if self.angle_mode == 'deg' else val\n"
        "                if abs(math.cos(angle)) < 1e-12:\n"
        "                    raise ValueError('计算错误')\n"
        "                res = math.tan(angle)"
    )
    return src.replace(old, new, 1)


def _patch_ca_b4(src: str) -> str:
    target = "        # 替换常数\n        expression = expression.replace('π', str(math.pi))"
    replacement = (
        "        # 隐式乘法展开\n"
        "        _funcs = r'(?:sin|cos|tan|log|ln|sqrt|factorial|abs)\\('\n"
        "        expression = re.sub(rf'(\\d|\\)|π)(?=\\(|π|{_funcs})', r'\\1*', expression)\n"
        "        expression = re.sub(r'(\\)|π)(?=e(?![a-zA-Z0-9_]))', r'\\1*', expression)\n"
        "        expression = re.sub(r'(\\d)(?=e(?![+-]?\\d|[a-zA-Z0-9_]))', r'\\1*', expression)\n"
        "        expression = re.sub(rf'(π|(?<![0-9.a-zA-Z_])e(?![0-9a-zA-Z_]))(?=\\d|\\(|π|{_funcs})', r'\\1*', expression)\n"
        "        # 替换常数\n"
        "        expression = expression.replace('π', str(math.pi))"
    )
    return src.replace(target, replacement, 1)


def _patch_ca_b5(src: str) -> str:
    old_input = (
        "    def input_number(self, num: str):\n"
        "        if self.is_new_calculation:\n"
        "            self.current = str(num)\n"
        "            self.is_new_calculation = False\n"
        "        else:\n"
        "            if self.current == '0' and str(num) != '.':\n"
        "                self.current = str(num)\n"
        "            else:\n"
        "                self.current += str(num)\n"
        "        self.update_display()"
    )
    new_input = (
        "    def input_number(self, num: str):\n"
        "        s_num = str(num)\n"
        "        if self.is_new_calculation:\n"
        "            self.current = '0.' if s_num == '.' else s_num\n"
        "            self.is_new_calculation = False\n"
        "        else:\n"
        "            if s_num == '.':\n"
        "                last_token = re.split(r'[+\\-*/×÷^()\\s]+', self.current)[-1]\n"
        "                if '.' in last_token:\n"
        "                    return\n"
        "                if self.current.endswith((' ', '(', '+', '-', '*', '/', '×', '÷', '^')):\n"
        "                    self.current += '0.'\n"
        "                else:\n"
        "                    self.current += '.'\n"
        "            elif self.current == '0':\n"
        "                self.current = s_num\n"
        "            else:\n"
        "                self.current += s_num\n"
        "        self.update_display()"
    )
    old_del = (
        "    def delete_last(self):\n"
        "        if len(self.current) > 1:\n"
        "            self.current = self.current[:-1]\n"
        "        else:\n"
        "            self.current = '0'\n"
        "        self.update_display()"
    )
    new_del = (
        "    def delete_last(self):\n"
        "        if len(self.current) >= 3 and self.current.endswith(' ') and self.current[-3] == ' ':\n"
        "            trimmed = self.current[:-3]\n"
        "            self.current = trimmed if trimmed else '0'\n"
        "        elif len(self.current) > 1:\n"
        "            self.current = self.current[:-1]\n"
        "        else:\n"
        "            self.current = '0'\n"
        "        self.update_display()"
    )
    return src.replace(old_input, new_input, 1).replace(old_del, new_del, 1)


# --- next_date single-bug patches ---

def _patch_nd_b1(src: str) -> str:
    return src.replace(
        '    if year == 1582 and month == 10 and day == 4:\n        return "1582-10-15"',
        '    if year == 1582 and month == 10 and 5 <= day <= 14:\n'
        '        raise ValueError(f"Date {year:04d}-{month:02d}-{day:02d} does not exist.")\n'
        '    if year == 1582 and month == 10 and day == 4:\n'
        '        return "1582-10-15"',
        1,
    )


def _patch_nd_b2(src: str) -> str:
    return src.replace(
        "    return year % 4 == 0 and year % 100 != 0",
        "    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)",
        1,
    )


def _patch_nd_b3(src: str) -> str:
    return src.replace(
        '    return f"{year + 1:04d}-01-01"',
        '    if year == 5000 and month == 12 and day == 31:\n'
        '        raise ValueError("Next date exceeds 5000-12-31.")\n'
        '    return f"{year + 1:04d}-01-01"',
        1,
    )


BUG_CATALOG: Dict[str, List[BugSpec]] = {
    "order_processor": [
        BugSpec("EC-B1", "order_processor", "Single-item HALFPRICE guard",
                "Line 106 adds spurious len(items) > 1 guard for HALFPRICE coupon.", _patch_ec_b1),
        BugSpec("EC-B2", "order_processor", "Member discount overwrites coupon",
                "Line 112 assigns discount_amount = 5.00 instead of += 5.00.", _patch_ec_b2),
        BugSpec("EC-B3", "order_processor", "Early return drops other item errors",
                "Line 71 returns immediately on invalid item data instead of aggregating errors.", _patch_ec_b3),
    ],
    "calculator": [
        BugSpec("CA-B1", "calculator", "Global 'e' replacement breaks sci-notation",
                "Line 121 replaces every 'e' including 1e3 and nested float e-17 outputs.", _patch_ca_b1),
        BugSpec("CA-B2", "calculator", "Operator after '=' updates history not current",
                "Lines 38-39 assign self.history instead of self.current on new calculation.", _patch_ca_b2),
        BugSpec("CA-B3", "calculator", "tan(90) singularity returns ~1.63e16",
                "Line 142 lacks cos(angle) ~ 0 check before calling math.tan.", _patch_ca_b3),
        BugSpec("CA-B4", "calculator", "Implicit multiplication concatenates digits",
                "2π -> 23.14159..., 2sqrt(9) -> 23, 2(3+4) -> syntax error.", _patch_ca_b4),
        BugSpec("CA-B5", "calculator", "Backspace operator & duplicate decimal",
                "delete_last leaves '2 +' dangling; input_number allows '1.2.3'.", _patch_ca_b5),
    ],
    "next_date": [
        BugSpec("ND-B1", "next_date", "Gregorian reform gap dates accepted",
                "1582-10-05..1582-10-14 are not rejected with ValueError.", _patch_nd_b1),
        BugSpec("ND-B2", "next_date", "Century leap year rule omitted",
                "is_leap_year omits (year % 400 == 0), misclassifying 2000 as common year.", _patch_nd_b2),
        BugSpec("ND-B3", "next_date", "Upper bound 5000-12-31 overflows to 5001",
                "next_date(5000, 12, 31) returns '5001-01-01' instead of raising ValueError.", _patch_nd_b3),
    ],
}
