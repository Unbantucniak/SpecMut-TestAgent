# Automated Test Defect Report — `next_date` (v2_specmut_code_spec)

- Total confirmed spec-violating defect tests preserved: **18**

## Defect Candidate #1: `test_is_leap_year_1600_divisible_by_400`
- **Spec Clause**: 置闰法则：能被 400 整除的年份为闰年，规格明确列出 1600 为闰年。
- **Oracle Judge Rationale**: 测试准确期望 is_leap_year(1600) 返回 True，而 SUT 返回 False，违反格列高利置闰规则。
- **Observed Failure**: `assert False is True
 +  where False = is_leap_year(1600)`

```python
def test_is_leap_year_1600_divisible_by_400():
    """Verify 1600 is a leap year because it is divisible by 400."""
    assert is_leap_year(1600) is True
```

## Defect Candidate #2: `test_is_leap_year_2000_divisible_by_400`
- **Spec Clause**: 置闰法则：能被 400 整除的年份为闰年
- **Oracle Judge Rationale**: The specification explicitly requires 2000 to be a leap year because it is divisible by 400, so the SUT returning False violates the requirement.
- **Observed Failure**: `assert False is True
 +  where False = is_leap_year(2000)`

```python
def test_is_leap_year_2000_divisible_by_400():
    """Verify 2000 is a leap year because it is divisible by 400."""
    assert is_leap_year(2000) is True
```

## Defect Candidate #3: `test_is_leap_year_2400_divisible_by_400`
- **Spec Clause**: 置闰法则：能被 4 整除但不能被 100 整除，或者能被 400 整除的年份为闰年（如 2400 为闰年）
- **Oracle Judge Rationale**: The test correctly expects 2400 to be a leap year under the specification, but the SUT returned False, violating the required leap-year rule.
- **Observed Failure**: `assert False is True
 +  where False = is_leap_year(2400)`

```python
def test_is_leap_year_2400_divisible_by_400():
    """Verify 2400 is a leap year because it is divisible by 400."""
    assert is_leap_year(2400) is True
```

## Defect Candidate #4: `test_days_in_month_feb_century_leap_1600`
- **Spec Clause**: 置闰法则：1582 年及以后，能被 400 整除的年份为闰年，1600 年 2 月应有 29 天。
- **Oracle Judge Rationale**: 测试期望 days_in_month(1600, 2) 返回 29，完全符合格列高利历闰年规则，而 SUT 返回 28，说明实现存在闰年判断缺陷。
- **Observed Failure**: `assert 28 == 29
 +  where 28 = days_in_month(1600, 2)`

```python
def test_days_in_month_feb_century_leap_1600():
    """Verify February 1600 has 29 days because 1600 is divisible by 400."""
    assert days_in_month(1600, 2) == 29
```

## Defect Candidate #5: `test_days_in_month_feb_century_leap_2000`
- **Spec Clause**: Gregorian leap rule: years divisible by 400 are leap years, so February 2000 must have 29 days.
- **Oracle Judge Rationale**: The test correctly expects days_in_month(2000, 2) to return 29, but the SUT returned 28, violating the specified leap-year rule.
- **Observed Failure**: `assert 28 == 29
 +  where 28 = days_in_month(2000, 2)`

```python
def test_days_in_month_feb_century_leap_2000():
    """Verify February 2000 has 29 days because 2000 is divisible by 400."""
    assert days_in_month(2000, 2) == 29
```

## Defect Candidate #6: `test_days_in_month_feb_century_leap_2400`
- **Spec Clause**: 置闰法则：能被400整除的年份为闰年，2400年2月应有29天
- **Oracle Judge Rationale**: 测试断言2400年2月有29天完全符合规格，而SUT返回28天，说明实现违反了格列高利置闰规则。
- **Observed Failure**: `assert 28 == 29
 +  where 28 = days_in_month(2400, 2)`

```python
def test_days_in_month_feb_century_leap_2400():
    """Verify February 2400 has 29 days because 2400 is divisible by 400."""
    assert days_in_month(2400, 2) == 29
```

## Defect Candidate #7: `test_next_date_1582_10_05_is_invalid`
- **Spec Clause**: 1582-10-05 through 1582-10-14 are invalid dates and must raise ValueError.
- **Oracle Judge Rationale**: The test faithfully checks the specified invalid Gregorian reform date, but the SUT failed to raise ValueError for next_date(1582, 10, 5).
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_next_date_1582_10_05_is_invalid():
    """Verify 1582-10-05 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)
```

## Defect Candidate #8: `test_next_date_1582_10_06_is_invalid`
- **Spec Clause**: 1582-10-05 through 1582-10-14 are nonexistent invalid dates and must raise ValueError
- **Oracle Judge Rationale**: The test correctly expects ValueError for 1582-10-06, but the SUT failed to raise it, violating the Gregorian reform rule.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_next_date_1582_10_06_is_invalid():
    """Verify 1582-10-06 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 6)
```

## Defect Candidate #9: `test_next_date_1582_10_10_is_invalid`
- **Spec Clause**: Rule 1: 1582-10-05 through 1582-10-14 are nonexistent dates and must raise ValueError.
- **Oracle Judge Rationale**: The test correctly expects next_date(1582, 10, 10) to raise ValueError, but the SUT returned normally, violating the Gregorian calendar gap rule.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_next_date_1582_10_10_is_invalid():
    """Verify 1582-10-10 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 10)
```

## Defect Candidate #10: `test_next_date_1582_10_13_is_invalid`
- **Spec Clause**: 1582-10-05 through 1582-10-14 are invalid dates and must raise ValueError
- **Oracle Judge Rationale**: The test correctly expects ValueError for 1582-10-13, but the SUT returned a value instead of rejecting this nonexistent date.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_next_date_1582_10_13_is_invalid():
    """Verify 1582-10-13 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 13)
```

## Defect Candidate #11: `test_next_date_1582_10_14_is_invalid`
- **Spec Clause**: 1582-10-05 through 1582-10-14 are invalid Gregorian reform dates and must raise ValueError.
- **Oracle Judge Rationale**: The specification explicitly requires rejecting 1582-10-14 as a nonexistent date, but the SUT did not raise ValueError.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_next_date_1582_10_14_is_invalid():
    """Verify 1582-10-14 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)
```

## Defect Candidate #12: `test_next_date_feb_28_leap_century_1600_returns_feb_29`
- **Spec Clause**: 置闰法则：1600 能被 400 整除，是闰年，2 月有 29 天；2 月 28 日的下一天应为 2 月 29 日。
- **Oracle Judge Rationale**: 测试期望符合规格中 1600 年为闰年的规定，而 SUT 错误地返回了 1600-03-01。
- **Observed Failure**: `AssertionError: assert '1600-03-01' == '1600-02-29'
  
  - 1600-02-29
  + 1600-03-01`

```python
def test_next_date_feb_28_leap_century_1600_returns_feb_29():
    """Verify February 28, 1600 advances to February 29."""
    assert next_date(1600, 2, 28) == "1600-02-29"
```

## Defect Candidate #13: `test_next_date_feb_29_leap_century_1600_returns_mar_1`
- **Spec Clause**: 置闰法则：能被400整除的年份为闰年，1600年2月应有29天
- **Oracle Judge Rationale**: 测试准确依据规格验证1600-02-29的下一天为1600-03-01，而SUT错误地将1600年2月判定为只有28天并抛出ValueError。
- **Observed Failure**: `ValueError: Day 29 out of range [1, 28] for 1600-02.`

```python
def test_next_date_feb_29_leap_century_1600_returns_mar_1():
    """Verify February 29, 1600 advances to March 1."""
    assert next_date(1600, 2, 29) == "1600-03-01"
```

## Defect Candidate #14: `test_next_date_feb_28_leap_century_2000_returns_feb_29`
- **Spec Clause**: 置闰法则：能被400整除的年份为闰年，2000年2月有29天
- **Oracle Judge Rationale**: 测试期望符合规格，2000年是闰年，2月28日的下一天应为2000-02-29，而SUT错误返回2000-03-01。
- **Observed Failure**: `AssertionError: assert '2000-03-01' == '2000-02-29'
  
  - 2000-02-29
  + 2000-03-01`

```python
def test_next_date_feb_28_leap_century_2000_returns_feb_29():
    """Verify February 28, 2000 advances to February 29."""
    assert next_date(2000, 2, 28) == "2000-02-29"
```

## Defect Candidate #15: `test_next_date_feb_29_leap_century_2000_returns_mar_1`
- **Spec Clause**: 置闰法则：能被 4 整除但不能被 100 整除，或者能被 400 整除的年份为闰年；2000 年应为闰年，2 月有 29 天。
- **Oracle Judge Rationale**: 测试期望符合规格，而 SUT 将 2000 年 2 月错误地限制为 28 天，说明闰年判断实现违反规格。
- **Observed Failure**: `ValueError: Day 29 out of range [1, 28] for 2000-02.`

```python
def test_next_date_feb_29_leap_century_2000_returns_mar_1():
    """Verify February 29, 2000 advances to March 1."""
    assert next_date(2000, 2, 29) == "2000-03-01"
```

## Defect Candidate #16: `test_next_date_feb_28_leap_century_2400_returns_feb_29`
- **Spec Clause**: Gregorian leap-year rule: years divisible by 400 are leap years, so 2400 has February 29.
- **Oracle Judge Rationale**: The test faithfully follows the specification expecting 2400-02-28 to advance to 2400-02-29, but the SUT incorrectly advanced to 2400-03-01.
- **Observed Failure**: `AssertionError: assert '2400-03-01' == '2400-02-29'
  
  - 2400-02-29
  + 2400-03-01`

```python
def test_next_date_feb_28_leap_century_2400_returns_feb_29():
    """Verify February 28, 2400 advances to February 29."""
    assert next_date(2400, 2, 28) == "2400-02-29"
```

## Defect Candidate #17: `test_next_date_feb_29_leap_century_2400_returns_mar_1`
- **Spec Clause**: 置闰法则：能被 400 整除的年份为闰年，2400 年 2 月应有 29 天。
- **Oracle Judge Rationale**: 2400 能被 400 整除，因此 2400-02-29 是合法日期且下一天应为 2400-03-01，而 SUT 错误地将 2400 年 2 月天数视为 28 天。
- **Observed Failure**: `ValueError: Day 29 out of range [1, 28] for 2400-02.`

```python
def test_next_date_feb_29_leap_century_2400_returns_mar_1():
    """Verify February 29, 2400 advances to March 1."""
    assert next_date(2400, 2, 29) == "2400-03-01"
```

## Defect Candidate #18: `test_next_date_5000_12_31_raises_value_error`
- **Spec Clause**: Upper bound: 5000-12-31 must raise ValueError because its next day exceeds the supported maximum.
- **Oracle Judge Rationale**: The test accurately follows the specification, and the SUT failed to raise ValueError for next_date(5000, 12, 31).
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_next_date_5000_12_31_raises_value_error():
    """Verify 5000-12-31 raises ValueError because its next date is out of range."""
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)
```
