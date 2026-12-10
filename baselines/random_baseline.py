"""
Random / Fuzzing Baseline Generator (Implicit-Oracle Property Checks).
Generates deterministic-seed randomized pytest suites for each SUT without
domain-specific functional expected values (mirrors traditional random/fuzz baselines).
"""

from __future__ import annotations

import random
from pathlib import Path
from typing import Dict


def generate_random_order_tests(seed: int = 42, n_cases: int = 60) -> str:
    rng = random.Random(seed)
    cities = ["Beijing", "Shanghai", "Guangzhou", "Shenzhen", "Chengdu"]
    coupons = [None, "SAVE10", "HALFPRICE", "UNKNOWN"]
    pids = ["P001", "P002", "P003", "P999", 123]
    qtys = [-1, 0, 1, 2, 3, 5, 15, 31, 1.5]

    cases = []
    for i in range(n_cases):
        if i % 6 == 0:
            order = rng.choice([None, {}, {"customer_id": "C1"}, "invalid"])
        else:
            n_items = rng.randint(0, 3)
            items = [(rng.choice(pids), rng.choice(qtys)) for _ in range(n_items)]
            order = {
                "customer_id": f"C_{i}",
                "is_member": rng.choice([True, False]),
                "items": items,
                "coupon_code": rng.choice(coupons),
                "shipping_address": {"city": rng.choice(cities)},
                "is_weekday": rng.choice([True, False, 1]),
            }
        cases.append((f"rand_{i:02d}", order))

    lines = [
        "import pytest",
        "from sut.order_processor import process_order",
        "",
        f"RANDOM_CASES = {cases!r}",
        "",
        "@pytest.mark.parametrize('case_id,order', RANDOM_CASES)",
        "def test_order_random_invariants(case_id, order):",
        "    res = process_order(order)",
        "    assert isinstance(res, dict)",
        "    assert res.get('status') in ('Success', 'Error')",
        "    if res['status'] == 'Success':",
        "        assert res['final_total'] >= 0",
        "        assert res['shipping_cost'] in (0.0, 10.0)",
        "    else:",
        "        assert isinstance(res.get('message'), str) and len(res['message']) > 0",
        "",
    ]
    return "\n".join(lines)


def generate_random_calculator_tests(seed: int = 42, n_cases: int = 60) -> str:
    rng = random.Random(seed)
    funcs = ["sin", "cos", "tan", "log", "ln", "sqrt", "factorial", "abs"]
    ops = ["+", "-", "*", "/"]
    exprs = []
    for i in range(n_cases):
        kind = i % 4
        if kind == 0:
            a = rng.randint(-50, 50)
            b = rng.randint(-50, 50)
            exprs.append((f"rand_arith_{i}", f"{a} {rng.choice(ops)} {b}"))
        elif kind == 1:
            fn = rng.choice(funcs)
            v = rng.choice([-4, 0, 1, 2, 9, 30, 45, 90, 180])
            exprs.append((f"rand_func_{i}", f"{fn}({v})"))
        elif kind == 2:
            exprs.append((f"rand_expr_{i}", f"({rng.randint(1,10)} + {rng.randint(1,10)}) * {rng.randint(1,5)}"))
        else:
            exprs.append((f"rand_seq_{i}", f"{rng.randint(1,9)} + {rng.randint(1,9)} ^ 2"))

    lines = [
        "import pytest",
        "from sut.calculator import Calculator",
        "",
        f"RANDOM_EXPRS = {exprs!r}",
        "",
        "@pytest.mark.parametrize('case_id,expr', RANDOM_EXPRS)",
        "def test_calculator_random_invariants(case_id, expr):",
        "    calc = Calculator()",
        "    calc.current = expr",
        "    calc.is_new_calculation = False",
        "    calc.calculate()",
        "    assert isinstance(calc.current, str) and len(calc.current) > 0",
        "",
        "def test_calculator_random_button_fuzz():",
        "    calc = Calculator()",
        "    for d in ['1', '2', '+', '3']:",
        "        if d in '+-*/': calc.input_operator(d)",
        "        else: calc.input_number(d)",
        "    calc.calculate()",
        "    assert isinstance(calc.current, str)",
        "",
    ]
    return "\n".join(lines)


def generate_random_next_date_tests(seed: int = 42, n_cases: int = 60) -> str:
    rng = random.Random(seed)
    cases = []
    for i in range(n_cases):
        if i % 5 == 0:
            y = rng.choice([1581, 1582, 1600, 1900, 2000, 2400, 5000, 5001])
        else:
            y = rng.randint(1582, 5000)
        m = rng.randint(0, 13)
        d = rng.randint(0, 32)
        cases.append((f"rand_{i:02d}", y, m, d))

    lines = [
        "import re, pytest",
        "from sut.next_date import next_date",
        "",
        f"RANDOM_DATES = {cases!r}",
        "",
        "@pytest.mark.parametrize('case_id,y,m,d', RANDOM_DATES)",
        "def test_next_date_random_invariants(case_id, y, m, d):",
        "    try:",
        "        res = next_date(y, m, d)",
        "        assert isinstance(res, str)",
        "        assert re.match(r'^\\d{4}-\\d{2}-\\d{2}$', res)",
        "    except (ValueError, TypeError):",
        "        pass",
        "",
    ]
    return "\n".join(lines)


GENERATORS: Dict[str, callable] = {
    "order_processor": generate_random_order_tests,
    "calculator": generate_random_calculator_tests,
    "next_date": generate_random_next_date_tests,
}


def write_random_baselines(out_dir: Path, seed: int = 42) -> Dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, Path] = {}
    for sut_name, gen_fn in GENERATORS.items():
        p = out_dir / f"test_{sut_name}_random.py"
        p.write_text(gen_fn(seed=seed), encoding="utf-8")
        paths[sut_name] = p
    return paths
