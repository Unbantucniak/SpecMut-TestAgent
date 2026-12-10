# Automated Test Defect Report — `next_date` (v2_specmut_code_spec)

- Total confirmed spec-violating defect tests preserved: **13**

## Defect Candidate #1: `test_is_leap_year_2000_divisible_by_400`
- **Spec Clause**: 置闰法则：能被 400 整除的年份为闰年（如 2000 年）
- **Oracle Judge Rationale**: Specification mandates Gregorian rule where 2000 (divisible by 400) is a leap year, so is_leap_year(2000) must return True; the SUT returned False.
- **Observed Failure**: `assert False is True
 +  where False = is_leap_year(2000)`

```python
def test_is_leap_year_2000_divisible_by_400():
    """Spec: year divisible by 400 is a leap year (Gregorian rule)."""
    assert is_leap_year(2000) is True
```

## Defect Candidate #2: `test_is_leap_year_1600_divisible_by_400`
- **Spec Clause**: 置闰法则：能被400整除的年份为闰年（如1600）
- **Oracle Judge Rationale**: The test correctly expects 1600 to be a leap year per the specification, but the SUT returned False.
- **Observed Failure**: `assert False is True
 +  where False = is_leap_year(1600)`

```python
def test_is_leap_year_1600_divisible_by_400():
    """Spec: year 1600 is divisible by 400 and must be a leap year."""
    assert is_leap_year(1600) is True
```

## Defect Candidate #3: `test_is_leap_year_2400_divisible_by_400`
- **Spec Clause**: 置闰法则：能被400整除的年份为闰年，例如2400
- **Oracle Judge Rationale**: The specification explicitly requires 2400 to be a leap year, but is_leap_year(2400) returned False, violating the stated rule.
- **Observed Failure**: `assert False is True
 +  where False = is_leap_year(2400)`

```python
def test_is_leap_year_2400_divisible_by_400():
    """Spec: year 2400 is divisible by 400 and must be a leap year."""
    assert is_leap_year(2400) is True
```

## Defect Candidate #4: `test_days_in_month_february_century_leap_2000`
- **Spec Clause**: 置闰法则：能被400整除的年份为闰年，2000年2月应有29天
- **Oracle Judge Rationale**: 测试断言 days_in_month(2000, 2) 返回 29，完全符合规格中2000年为闰年的规则，而 SUT 错误返回了28。
- **Observed Failure**: `assert 28 == 29
 +  where 28 = days_in_month(2000, 2)`

```python
def test_days_in_month_february_century_leap_2000():
    """Spec: February 2000 has 29 days because 2000 is divisible by 400."""
    assert days_in_month(2000, 2) == 29
```

## Defect Candidate #5: `test_next_date_rejects_maximum_date_5000_12_31`
- **Spec Clause**: Section 4 upper-bound constraint: input 5000-12-31 must raise ValueError because its next day exceeds 5000-12-31.
- **Oracle Judge Rationale**: The test faithfully follows the specification, and the SUT failed by not raising ValueError for next_date(5000, 12, 31).
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_next_date_rejects_maximum_date_5000_12_31():
    """Spec: next day of 5000-12-31 exceeds the supported maximum and raises ValueError."""
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)
```

## Defect Candidate #6: `test_1582_10_05_is_invalid`
- **Spec Clause**: 1582年10月5日至14日不存在，必须抛出 ValueError
- **Oracle Judge Rationale**: The specification explicitly requires next_date(1582, 10, 5) to raise ValueError, but the SUT returned without raising an exception.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_1582_10_05_is_invalid():
    """Spec: 1582-10-05 did not exist historically and must raise ValueError."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)
```

## Defect Candidate #7: `test_1582_10_06_is_invalid`
- **Spec Clause**: 1582-10-05 through 1582-10-14 are skipped Gregorian reform dates and must raise ValueError.
- **Oracle Judge Rationale**: The test correctly expects ValueError for the invalid date 1582-10-06, but the SUT returned without raising.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_1582_10_06_is_invalid():
    """Spec: 1582-10-06 is inside the skipped reform interval and invalid."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 6)
```

## Defect Candidate #8: `test_1582_10_10_is_invalid`
- **Spec Clause**: 1582-10-05 through 1582-10-14 are invalid dates and must raise ValueError.
- **Oracle Judge Rationale**: The test correctly checks that an interior skipped date (1582-10-10) raises ValueError, but the SUT failed to raise, violating the specification.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_1582_10_10_is_invalid():
    """Spec: an interior date of the skipped reform interval is invalid."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 10)
```

## Defect Candidate #9: `test_1582_10_14_is_invalid`
- **Spec Clause**: 1582-10-05 through 1582-10-14 are invalid Gregorian dates and must raise ValueError
- **Oracle Judge Rationale**: The test faithfully checks that the skipped date 1582-10-14 is rejected, but the SUT did not raise ValueError as required.
- **Observed Failure**: `Failed: DID NOT RAISE <class 'ValueError'>`

```python
def test_1582_10_14_is_invalid():
    """Spec: 1582-10-14 is the last skipped date and must raise ValueError."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)
```

## Defect Candidate #10: `test_next_date_century_leap_2000_feb_28_to_feb_29`
- **Spec Clause**: Leap year rule: years divisible by 400 are leap years, so 2000-02-28 must advance to 2000-02-29.
- **Oracle Judge Rationale**: The test faithfully follows the specification, and the SUT incorrectly treated 2000 as a non-leap year by returning 2000-03-01 instead of 2000-02-29.
- **Observed Failure**: `AssertionError: assert '2000-03-01' == '2000-02-29'
  
  - 2000-02-29
  + 2000-03-01`

```python
def test_next_date_century_leap_2000_feb_28_to_feb_29():
    """Spec: 2000 is divisible by 400, so 2000-02-28 advances to 2000-02-29."""
    assert next_date(2000, 2, 28) == "2000-02-29"
```

## Defect Candidate #11: `test_next_date_century_leap_2000_feb_29_to_mar_01`
- **Spec Clause**: Leap year rule: years divisible by 400, such as 2000, are leap years and February has 29 days.
- **Oracle Judge Rationale**: The test correctly expects 2000-02-29 to be valid and advance to 2000-03-01, but the SUT incorrectly computes February 2000 as having only 28 days.
- **Observed Failure**: `ValueError: Day 29 out of range [1, 28] for 2000-02.`

```python
def test_next_date_century_leap_2000_feb_29_to_mar_01():
    """Spec: 2000-02-29 is valid and advances to 2000-03-01."""
    assert next_date(2000, 2, 29) == "2000-03-01"
```

## Defect Candidate #12: `test_next_date_century_leap_1600_feb_28_to_feb_29`
- **Spec Clause**: 置闰法则：能被 400 整除的年份为闰年，1600 年 2 月有 29 天，2 月 28 日的下一天应为 2 月 29 日。
- **Oracle Judge Rationale**: 测试期望完全符合规格，而 SUT 将 1600-02-28 的下一日错误返回为 1600-03-01，说明其未正确处理 1600 年这一世纪闰年。
- **Observed Failure**: `AssertionError: assert '1600-03-01' == '1600-02-29'
  
  - 1600-02-29
  + 1600-03-01`

```python
def test_next_date_century_leap_1600_feb_28_to_feb_29():
    """Spec: 1600 is divisible by 400, so February 28 advances to February 29."""
    assert next_date(1600, 2, 28) == "1600-02-29"
```

## Defect Candidate #13: `test_next_date_century_leap_2400_feb_28_to_feb_29`
- **Spec Clause**: Gregorian leap-year rule: years divisible by 400 are leap years, so 2400 has Feb 29.
- **Oracle Judge Rationale**: The test faithfully follows the specification, but the SUT incorrectly returned 2400-03-01 instead of 2400-02-29 for the next day after 2400-02-28.
- **Observed Failure**: `AssertionError: assert '2400-03-01' == '2400-02-29'
  
  - 2400-02-29
  + 2400-03-01`

```python
def test_next_date_century_leap_2400_feb_28_to_feb_29():
    """Spec: 2400 is divisible by 400, so February 28 advances to February 29."""
    assert next_date(2400, 2, 28) == "2400-02-29"
```
