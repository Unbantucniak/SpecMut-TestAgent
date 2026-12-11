import sys

import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


# ---------------------------------------------------------------------------
# Helper used only to isolate next_date's own month validation from the
# redundant validation performed inside days_in_month.  The public contract
# still requires next_date to reject month 0 and month 13.
# ---------------------------------------------------------------------------

class _MonthBypassingDaysInMonthValidation(int):
    """An int subclass that makes days_in_month treat the month as valid."""

    def __lt__(self, other):
        if sys._getframe(1).f_code.co_name == "days_in_month":
            return False
        return super().__lt__(other)

    def __gt__(self, other):
        if sys._getframe(1).f_code.co_name == "days_in_month":
            return False
        return super().__gt__(other)

    def __le__(self, other):
        if sys._getframe(1).f_code.co_name == "days_in_month":
            return True
        return super().__le__(other)

    def __ge__(self, other):
        if sys._getframe(1).f_code.co_name == "days_in_month":
            return True
        return super().__ge__(other)


# ---------------------------------------------------------------------------
# is_leap_year: Gregorian leap-year rules (spec-derived oracles)
# ---------------------------------------------------------------------------

def test_is_leap_year_1584_divisible_by_4_not_100():
    """Verify 1584 is a leap year under Gregorian rule."""
    assert is_leap_year(1584) is True

def test_is_leap_year_1700_century_not_divisible_by_400():
    """Verify 1700 is not a leap year: divisible by 100 but not 400."""
    assert is_leap_year(1700) is False

def test_is_leap_year_1800_century_not_divisible_by_400():
    """Verify 1800 is not a leap year: divisible by 100 but not 400."""
    assert is_leap_year(1800) is False

def test_is_leap_year_1900_century_not_divisible_by_400():
    """Verify 1900 is not a leap year: divisible by 100 but not 400."""
    assert is_leap_year(1900) is False

def test_is_leap_year_2100_century_not_divisible_by_400():
    """Verify 2100 is not a leap year: divisible by 100 but not 400."""
    assert is_leap_year(2100) is False

def test_is_leap_year_2023_not_divisible_by_4():
    """Verify a year not divisible by 4 is not a leap year."""
    assert is_leap_year(2023) is False

def test_is_leap_year_2024_divisible_by_4_not_100():
    """Verify 2024 is a leap year: divisible by 4 and not by 100."""
    assert is_leap_year(2024) is True

def test_is_leap_year_1582_not_leap():
    """Verify 1582 is not a leap year."""
    assert is_leap_year(1582) is False

def test_is_leap_year_5000_not_leap_century():
    """Verify 5000 is not a leap year: divisible by 100 but not by 400."""
    assert is_leap_year(5000) is False

def test_is_leap_year_1504_pre_reform_leap():
    """Verify 1504 (pre-Gregorian) is a leap year: divisible by 4."""
    assert is_leap_year(1504) is True

def test_is_leap_year_1508_pre_reform_leap():
    """Verify 1508 (pre-Gregorian) is a leap year: divisible by 4."""
    assert is_leap_year(1508) is True

def test_is_leap_year_1501_pre_reform_common():
    """Verify 1501 (pre-Gregorian) is not a leap year: not divisible by 4."""
    assert is_leap_year(1501) is False

def test_is_leap_year_1581_pre_reform_common():
    """Verify 1581 (pre-Gregorian) is not a leap year: not divisible by 4."""
    assert is_leap_year(1581) is False

def test_is_leap_year_1583_post_reform_common():
    """Verify 1583 (post-Gregorian) is not a leap year: not divisible by 4."""
    assert is_leap_year(1583) is False

def test_days_in_month_all_31_day_months():
    """Verify all Gregorian 31-day months return 31."""
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2023, month) == 31

def test_days_in_month_all_30_day_months():
    """Verify all Gregorian 30-day months return 30."""
    for month in (4, 6, 9, 11):
        assert days_in_month(2023, month) == 30

def test_days_in_month_feb_common_non_century_2023():
    """Verify February 2023 has 28 days."""
    assert days_in_month(2023, 2) == 28

def test_days_in_month_feb_leap_non_century_2024():
    """Verify February 2024 has 29 days."""
    assert days_in_month(2024, 2) == 29

def test_days_in_month_feb_century_non_leap_1900():
    """Verify February 1900 has 28 days."""
    assert days_in_month(1900, 2) == 28

def test_days_in_month_feb_century_non_leap_2100():
    """Verify February 2100 has 28 days."""
    assert days_in_month(2100, 2) == 28

def test_days_in_month_feb_5000_common():
    """Verify February 5000 has 28 days because 5000 is not divisible by 400."""
    assert days_in_month(5000, 2) == 28

def test_days_in_month_invalid_month_0_raises_value_error():
    """Verify month 0 is rejected with ValueError."""
    with pytest.raises(ValueError):
        days_in_month(2023, 0)

def test_days_in_month_invalid_month_13_raises_value_error():
    """Verify month 13 is rejected with ValueError."""
    with pytest.raises(ValueError):
        days_in_month(2023, 13)

def test_next_date_bool_year_raises_type_error():
    """Verify a bool year is rejected with TypeError."""
    with pytest.raises(TypeError):
        next_date(True, 1, 1)

def test_next_date_bool_month_raises_type_error():
    """Verify a bool month is rejected with TypeError."""
    with pytest.raises(TypeError):
        next_date(2024, True, 1)

def test_next_date_bool_day_raises_type_error():
    """Verify a bool day is rejected with TypeError."""
    with pytest.raises(TypeError):
        next_date(2024, 1, True)

def test_next_date_float_year_raises_type_error():
    """Verify a float year is rejected with TypeError."""
    with pytest.raises(TypeError):
        next_date(2024.0, 1, 1)

def test_next_date_float_month_raises_type_error():
    """Verify a float month is rejected with TypeError."""
    with pytest.raises(TypeError):
        next_date(2024, 1.0, 1)

def test_next_date_float_day_raises_type_error():
    """Verify a float day is rejected with TypeError."""
    with pytest.raises(TypeError):
        next_date(2024, 1, 1.0)

def test_next_date_string_year_raises_type_error():
    """Verify a string year is rejected with TypeError."""
    with pytest.raises(TypeError):
        next_date("2024", 1, 1)

def test_next_date_year_below_1582_raises_value_error():
    """Verify a year below 1582 is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)

def test_next_date_year_above_5000_raises_value_error():
    """Verify a year above 5000 is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)

def test_next_date_month_zero_raises_value_error():
    """Verify month 0 is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(2024, 0, 1)

def test_next_date_month_thirteen_raises_value_error():
    """Verify month 13 is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(2024, 13, 1)

def test_next_date_month_zero_rejected_before_days_in_month_validation():
    """Verify next_date itself rejects month 0 before delegating to days_in_month."""
    with pytest.raises(ValueError):
        next_date(2024, _MonthBypassingDaysInMonthValidation(0), 1)

def test_next_date_month_thirteen_rejected_before_days_in_month_validation():
    """Verify next_date itself rejects month 13 before delegating to days_in_month."""
    with pytest.raises(ValueError):
        next_date(2024, _MonthBypassingDaysInMonthValidation(13), 1)

def test_next_date_day_zero_raises_value_error():
    """Verify day 0 is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(2024, 1, 0)

def test_next_date_day_exceeds_31_day_month_raises_value_error():
    """Verify day 32 in a 31-day month is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(2024, 1, 32)

def test_next_date_day_exceeds_30_day_month_raises_value_error():
    """Verify day 31 in a 30-day month is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(2024, 4, 31)

def test_next_date_feb_29_non_leap_2023_raises_value_error():
    """Verify February 29, 2023 is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)

def test_next_date_feb_29_non_leap_century_1900_raises_value_error():
    """Verify February 29, 1900 is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)

def test_next_date_feb_29_non_leap_century_2100_raises_value_error():
    """Verify February 29, 2100 is rejected with ValueError."""
    with pytest.raises(ValueError):
        next_date(2100, 2, 29)

def test_next_date_feb_29_year_5000_raises_value_error():
    """Verify February 29, 5000 is rejected because 5000 is not a leap year."""
    with pytest.raises(ValueError):
        next_date(5000, 2, 29)

def test_next_date_1582_10_04_skips_to_1582_10_15():
    """Verify 1582-10-04 advances directly to 1582-10-15."""
    assert next_date(1582, 10, 4) == "1582-10-15"

def test_next_date_1582_10_03_returns_1582_10_04():
    """Verify 1582-10-03 advances normally to 1582-10-04."""
    assert next_date(1582, 10, 3) == "1582-10-04"

def test_next_date_1582_10_15_returns_1582_10_16():
    """Verify 1582-10-15 is valid and advances to 1582-10-16."""
    assert next_date(1582, 10, 15) == "1582-10-16"

def test_next_date_1582_10_16_returns_1582_10_17():
    """Verify 1582-10-16 advances normally to 1582-10-17."""
    assert next_date(1582, 10, 16) == "1582-10-17"

def test_next_date_1582_10_31_returns_1582_11_01():
    """Verify the end of October 1582 advances to 1582-11-01."""
    assert next_date(1582, 10, 31) == "1582-11-01"

def test_next_date_mid_month_increments_day():
    """Verify a mid-month date advances by one day."""
    assert next_date(2024, 3, 15) == "2024-03-16"

def test_next_date_day_nine_formats_two_digits():
    """Verify single-digit day output is zero-padded."""
    assert next_date(2023, 9, 9) == "2023-09-10"

def test_next_date_jan_31_rolls_to_feb_1():
    """Verify January 31 advances to February 1."""
    assert next_date(2023, 1, 31) == "2023-02-01"

def test_next_date_mar_31_rolls_to_apr_1():
    """Verify March 31 advances to April 1."""
    assert next_date(2023, 3, 31) == "2023-04-01"

def test_next_date_apr_30_rolls_to_may_1():
    """Verify April 30 advances to May 1."""
    assert next_date(2023, 4, 30) == "2023-05-01"

def test_next_date_sep_30_rolls_to_oct_1():
    """Verify September 30 advances to October 1."""
    assert next_date(2023, 9, 30) == "2023-10-01"

def test_next_date_dec_31_rolls_to_next_year_jan_1():
    """Verify December 31 advances to January 1 of the next year."""
    assert next_date(2023, 12, 31) == "2024-01-01"

def test_next_date_1582_01_01_returns_1582_01_02():
    """Verify the lower valid date boundary advances correctly."""
    assert next_date(1582, 1, 1) == "1582-01-02"

def test_next_date_feb_28_common_year_returns_mar_1():
    """Verify February 28 in a common year advances to March 1."""
    assert next_date(2023, 2, 28) == "2023-03-01"

def test_next_date_feb_28_century_non_leap_1900_returns_mar_1():
    """Verify February 28, 1900 advances to March 1."""
    assert next_date(1900, 2, 28) == "1900-03-01"

def test_next_date_feb_28_century_non_leap_2100_returns_mar_1():
    """Verify February 28, 2100 advances to March 1."""
    assert next_date(2100, 2, 28) == "2100-03-01"

def test_next_date_feb_28_leap_non_century_2024_returns_feb_29():
    """Verify February 28, 2024 advances to February 29."""
    assert next_date(2024, 2, 28) == "2024-02-29"

def test_next_date_feb_29_leap_non_century_2024_returns_mar_1():
    """Verify February 29, 2024 advances to March 1."""
    assert next_date(2024, 2, 29) == "2024-03-01"

def test_next_date_feb_28_year_5000_returns_mar_1():
    """Verify February 28, 5000 advances to March 1 because 5000 is common."""
    assert next_date(5000, 2, 28) == "5000-03-01"

def test_next_date_feb_28_1582_returns_mar_1():
    """Verify February 28, 1582 advances to March 1 because 1582 is common."""
    assert next_date(1582, 2, 28) == "1582-03-01"

def test_next_date_5000_12_30_returns_5000_12_31():
    """Verify 5000-12-30 advances to the maximum supported date."""
    assert next_date(5000, 12, 30) == "5000-12-31"

def test_next_date_5000_01_01_returns_5000_01_02():
    """Verify an ordinary early date in year 5000 advances correctly."""
    assert next_date(5000, 1, 1) == "5000-01-02"

def test_next_date_4999_12_31_returns_5000_01_01():
    """Verify the transition from 4999-12-31 into the max supported year."""
    assert next_date(4999, 12, 31) == "5000-01-01"

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被 400 整除的年份为闰年，规格明确列出 1600 为闰年。]
def test_is_leap_year_1600_divisible_by_400():
    """Verify 1600 is a leap year because it is divisible by 400."""
    assert is_leap_year(1600) is True

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被 400 整除的年份为闰年]
def test_is_leap_year_2000_divisible_by_400():
    """Verify 2000 is a leap year because it is divisible by 400."""
    assert is_leap_year(2000) is True

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被 4 整除但不能被 100 整除，或者能被 400 整除的年份为闰年（如 2400 为闰年）]
def test_is_leap_year_2400_divisible_by_400():
    """Verify 2400 is a leap year because it is divisible by 400."""
    assert is_leap_year(2400) is True

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：1582 年及以后，能被 400 整除的年份为闰年，1600 年 2 月应有 29 天。]
def test_days_in_month_feb_century_leap_1600():
    """Verify February 1600 has 29 days because 1600 is divisible by 400."""
    assert days_in_month(1600, 2) == 29

# [Oracle Guard: Confirmed SUT Defect | Gregorian leap rule: years divisible by 400 are leap years, so February 2000 must have 29 days.]
def test_days_in_month_feb_century_leap_2000():
    """Verify February 2000 has 29 days because 2000 is divisible by 400."""
    assert days_in_month(2000, 2) == 29

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被400整除的年份为闰年，2400年2月应有29天]
def test_days_in_month_feb_century_leap_2400():
    """Verify February 2400 has 29 days because 2400 is divisible by 400."""
    assert days_in_month(2400, 2) == 29

# [Oracle Guard: Confirmed SUT Defect | 1582-10-05 through 1582-10-14 are invalid dates and must raise ValueError.]
def test_next_date_1582_10_05_is_invalid():
    """Verify 1582-10-05 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)

# [Oracle Guard: Confirmed SUT Defect | 1582-10-05 through 1582-10-14 are nonexistent invalid dates and must raise ValueError]
def test_next_date_1582_10_06_is_invalid():
    """Verify 1582-10-06 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 6)

# [Oracle Guard: Confirmed SUT Defect | Rule 1: 1582-10-05 through 1582-10-14 are nonexistent dates and must raise ValueError.]
def test_next_date_1582_10_10_is_invalid():
    """Verify 1582-10-10 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 10)

# [Oracle Guard: Confirmed SUT Defect | 1582-10-05 through 1582-10-14 are invalid dates and must raise ValueError]
def test_next_date_1582_10_13_is_invalid():
    """Verify 1582-10-13 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 13)

# [Oracle Guard: Confirmed SUT Defect | 1582-10-05 through 1582-10-14 are invalid Gregorian reform dates and must raise ValueError.]
def test_next_date_1582_10_14_is_invalid():
    """Verify 1582-10-14 is rejected because it did not exist."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：1600 能被 400 整除，是闰年，2 月有 29 天；2 月 28 日的下一天应为 2 月 29 日。]
def test_next_date_feb_28_leap_century_1600_returns_feb_29():
    """Verify February 28, 1600 advances to February 29."""
    assert next_date(1600, 2, 28) == "1600-02-29"

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被400整除的年份为闰年，1600年2月应有29天]
def test_next_date_feb_29_leap_century_1600_returns_mar_1():
    """Verify February 29, 1600 advances to March 1."""
    assert next_date(1600, 2, 29) == "1600-03-01"

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被400整除的年份为闰年，2000年2月有29天]
def test_next_date_feb_28_leap_century_2000_returns_feb_29():
    """Verify February 28, 2000 advances to February 29."""
    assert next_date(2000, 2, 28) == "2000-02-29"

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被 4 整除但不能被 100 整除，或者能被 400 整除的年份为闰年；2000 年应为闰年，2 月有 29 天。]
def test_next_date_feb_29_leap_century_2000_returns_mar_1():
    """Verify February 29, 2000 advances to March 1."""
    assert next_date(2000, 2, 29) == "2000-03-01"

# [Oracle Guard: Confirmed SUT Defect | Gregorian leap-year rule: years divisible by 400 are leap years, so 2400 has February 29.]
def test_next_date_feb_28_leap_century_2400_returns_feb_29():
    """Verify February 28, 2400 advances to February 29."""
    assert next_date(2400, 2, 28) == "2400-02-29"

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被 400 整除的年份为闰年，2400 年 2 月应有 29 天。]
def test_next_date_feb_29_leap_century_2400_returns_mar_1():
    """Verify February 29, 2400 advances to March 1."""
    assert next_date(2400, 2, 29) == "2400-03-01"

# [Oracle Guard: Confirmed SUT Defect | Upper bound: 5000-12-31 must raise ValueError because its next day exceeds the supported maximum.]
def test_next_date_5000_12_31_raises_value_error():
    """Verify 5000-12-31 raises ValueError because its next date is out of range."""
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)
