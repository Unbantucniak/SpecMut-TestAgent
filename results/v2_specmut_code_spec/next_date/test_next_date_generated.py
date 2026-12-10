import pytest
from sut.next_date import next_date, is_leap_year, days_in_month


# ---------------------------------------------------------------------------
# is_leap_year: Gregorian leap-year rule from 1582 onward
# ---------------------------------------------------------------------------

def test_is_leap_year_1900_divisible_by_100_not_400():
    """Spec: year 1900 is divisible by 100 but not 400, so not a leap year."""
    assert is_leap_year(1900) is False

def test_is_leap_year_2100_divisible_by_100_not_400():
    """Spec: year 2100 is divisible by 100 but not 400, so not a leap year."""
    assert is_leap_year(2100) is False

def test_is_leap_year_2024_divisible_by_4_not_100():
    """Spec: ordinary year divisible by 4 and not by 100 is a leap year."""
    assert is_leap_year(2024) is True

def test_is_leap_year_2023_not_divisible_by_4():
    """Spec: year not divisible by 4 is a common year."""
    assert is_leap_year(2023) is False

def test_is_leap_year_1584_divisible_by_4_not_100():
    """Spec: 1584, in the Gregorian era, is divisible by 4 and not 100."""
    assert is_leap_year(1584) is True

def test_is_leap_year_pre_gregorian_4_julian_leap():
    """Spec: years before 1582 follow the Julian rule; 4 is divisible by 4, so leap."""
    assert is_leap_year(4) is True

def test_is_leap_year_pre_gregorian_1_not_leap():
    """Spec: years before 1582 follow the Julian rule; 1 is not divisible by 4."""
    assert is_leap_year(1) is False

def test_is_leap_year_pre_gregorian_100_julian_leap():
    """Spec: under Julian rule, 100 is divisible by 4 and thus a leap year."""
    assert is_leap_year(100) is True

def test_is_leap_year_pre_gregorian_1500_julian_leap():
    """Spec: 1500 is divisible by 4, so under Julian rule it is a leap year."""
    assert is_leap_year(1500) is True

def test_is_leap_year_pre_gregorian_1581_not_leap():
    """Spec: 1581 is not divisible by 4, so not a leap year under Julian rule."""
    assert is_leap_year(1581) is False

def test_days_in_month_31_day_months():
    """Spec: months 1, 3, 5, 7, 8, 10, 12 have 31 days."""
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2023, month) == 31

def test_days_in_month_30_day_months():
    """Spec: months 4, 6, 9, 11 have 30 days."""
    for month in (4, 6, 9, 11):
        assert days_in_month(2023, month) == 30

def test_days_in_month_february_common_1900():
    """Spec: February 1900 has 28 days because 1900 is not leap."""
    assert days_in_month(1900, 2) == 28

def test_days_in_month_february_common_2023():
    """Spec: February in a common year has 28 days."""
    assert days_in_month(2023, 2) == 28

def test_days_in_month_february_leap_2024():
    """Spec: February in leap year 2024 has 29 days."""
    assert days_in_month(2024, 2) == 29

def test_days_in_month_february_century_common_2100():
    """Spec: February 2100 has 28 days because 2100 is not divisible by 400."""
    assert days_in_month(2100, 2) == 28

def test_days_in_month_invalid_month_zero():
    """Spec: month must be in 1..12; month 0 is invalid."""
    with pytest.raises(ValueError):
        days_in_month(2023, 0)

def test_days_in_month_invalid_month_thirteen():
    """Spec: month must be in 1..12; month 13 is invalid."""
    with pytest.raises(ValueError):
        days_in_month(2023, 13)

def test_days_in_month_invalid_month_negative():
    """Spec: month must be in 1..12; negative month is invalid."""
    with pytest.raises(ValueError):
        days_in_month(2023, -1)

def test_next_date_rejects_bool_year():
    """Spec: bool input is forbidden for year and must raise TypeError."""
    with pytest.raises(TypeError):
        next_date(True, 1, 1)

def test_next_date_rejects_bool_month():
    """Spec: bool input is forbidden for month and must raise TypeError."""
    with pytest.raises(TypeError):
        next_date(2023, True, 1)

def test_next_date_rejects_bool_day():
    """Spec: bool input is forbidden for day and must raise TypeError."""
    with pytest.raises(TypeError):
        next_date(2023, 1, True)

def test_next_date_rejects_float_year():
    """Spec: non-int input is forbidden and must raise TypeError."""
    with pytest.raises(TypeError):
        next_date(2023.0, 1, 1)

def test_next_date_rejects_non_int_month():
    """Spec: non-int input is forbidden and must raise TypeError."""
    with pytest.raises(TypeError):
        next_date(2023, 1.0, 1)

def test_next_date_rejects_string_day():
    """Spec: non-int input is forbidden and must raise TypeError."""
    with pytest.raises(TypeError):
        next_date(2023, 1, "1")

def test_next_date_rejects_none_year():
    """Spec: non-int input is forbidden and must raise TypeError."""
    with pytest.raises(TypeError):
        next_date(None, 1, 1)

def test_next_date_rejects_year_below_1582():
    """Spec: year < 1582 is outside the supported range."""
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)

def test_next_date_rejects_year_above_5000():
    """Spec: year > 5000 is outside the supported range."""
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)

def test_next_date_accepts_minimum_first_day():
    """Spec: 1582-01-01 is the minimum supported date."""
    assert next_date(1582, 1, 1) == "1582-01-02"

def test_next_date_allows_day_before_maximum_date():
    """Spec: 5000-12-30 has a valid next day within range."""
    assert next_date(5000, 12, 30) == "5000-12-31"

def test_next_date_rejects_month_zero():
    """Spec: month must be in 1..12."""
    with pytest.raises(ValueError):
        next_date(2023, 0, 1)

def test_next_date_rejects_month_thirteen():
    """Spec: month must be in 1..12."""
    with pytest.raises(ValueError):
        next_date(2023, 13, 1)

def test_next_date_rejects_day_zero():
    """Spec: day must be at least 1."""
    with pytest.raises(ValueError):
        next_date(2023, 1, 0)

def test_next_date_rejects_day_32_in_31_day_month():
    """Spec: day must not exceed the month length; January has 31 days."""
    with pytest.raises(ValueError):
        next_date(2023, 1, 32)

def test_next_date_rejects_feb_29_in_common_year_2023():
    """Spec: 2023 is common, so February has 28 days and 2023-02-29 is invalid."""
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)

def test_next_date_rejects_feb_29_in_common_century_1900():
    """Spec: 1900 is not a leap year, so 1900-02-29 is invalid."""
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)

def test_next_date_rejects_april_31():
    """Spec: April has 30 days, so 2023-04-31 is invalid."""
    with pytest.raises(ValueError):
        next_date(2023, 4, 31)

def test_next_date_rejects_feb_30_in_leap_year():
    """Spec: February never has 30 days, even in a leap year."""
    with pytest.raises(ValueError):
        next_date(2024, 2, 30)

def test_1582_10_04_next_is_1582_10_15():
    """Spec: the day after 1582-10-04 is 1582-10-15 due to the calendar reform."""
    assert next_date(1582, 10, 4) == "1582-10-15"

def test_1582_10_15_is_valid_and_next_is_1582_10_16():
    """Spec: 1582-10-15 is valid after the reform gap."""
    assert next_date(1582, 10, 15) == "1582-10-16"

def test_1582_09_30_next_is_1582_10_01():
    """Spec: September has 30 days, so 1582-09-30 advances to 1582-10-01."""
    assert next_date(1582, 9, 30) == "1582-10-01"

def test_1582_10_31_next_is_1582_11_01():
    """Spec: October has 31 days, so 1582-10-31 advances to 1582-11-01."""
    assert next_date(1582, 10, 31) == "1582-11-01"

def test_next_date_increments_within_month():
    """Spec: a non-month-end date advances by one day."""
    assert next_date(2023, 1, 1) == "2023-01-02"

def test_next_date_jan_31_to_feb_01():
    """Spec: January has 31 days; 2023-01-31 advances to 2023-02-01."""
    assert next_date(2023, 1, 31) == "2023-02-01"

def test_next_date_april_30_to_may_01():
    """Spec: April has 30 days; 2023-04-30 advances to 2023-05-01."""
    assert next_date(2023, 4, 30) == "2023-05-01"

def test_next_date_dec_31_to_next_year_jan_01():
    """Spec: December 31 advances to January 1 of the next year."""
    assert next_date(1999, 12, 31) == "2000-01-01"

def test_next_date_1582_12_31_to_1583_01_01():
    """Spec: year rollover works at the upper edge of the minimum year."""
    assert next_date(1582, 12, 31) == "1583-01-01"

def test_next_date_common_feb_28_to_mar_01():
    """Spec: in a common year, February 28 advances to March 1."""
    assert next_date(2023, 2, 28) == "2023-03-01"

def test_next_date_leap_feb_28_to_feb_29():
    """Spec: in leap year 2024, February 28 advances to February 29."""
    assert next_date(2024, 2, 28) == "2024-02-29"

def test_next_date_leap_feb_29_to_mar_01():
    """Spec: in leap year 2024, February 29 advances to March 1."""
    assert next_date(2024, 2, 29) == "2024-03-01"

def test_next_date_1900_feb_28_to_mar_01():
    """Spec: 1900 is not a leap year, so 1900-02-28 advances to March 1."""
    assert next_date(1900, 2, 28) == "1900-03-01"

def test_next_date_2100_feb_28_to_mar_01():
    """Spec: 2100 is not a leap year, so 2100-02-28 advances to March 1."""
    assert next_date(2100, 2, 28) == "2100-03-01"

def test_next_date_1582_feb_28_to_mar_01():
    """Spec: 1582 is not divisible by 4, so February has 28 days."""
    assert next_date(1582, 2, 28) == "1582-03-01"

def test_is_leap_year_1582_boundary_not_leap():
    """Spec: 1582 is the first Gregorian year and is not a leap year."""
    assert is_leap_year(1582) is False

def test_is_leap_year_1583_after_boundary_not_leap():
    """Spec: 1583 is in the Gregorian era and is not divisible by 4."""
    assert is_leap_year(1583) is False

def test_is_leap_year_1700_divisible_by_100_not_400():
    """Spec: 1700 is divisible by 100 but not 400, so not a leap year."""
    assert is_leap_year(1700) is False

def test_is_leap_year_1800_divisible_by_100_not_400():
    """Spec: 1800 is divisible by 100 but not 400, so not a leap year."""
    assert is_leap_year(1800) is False

def test_is_leap_year_2200_divisible_by_100_not_400():
    """Spec: 2200 is divisible by 100 but not 400, so not a leap year."""
    assert is_leap_year(2200) is False

def test_is_leap_year_2300_divisible_by_100_not_400():
    """Spec: 2300 is divisible by 100 but not 400, so not a leap year."""
    assert is_leap_year(2300) is False

def test_days_in_month_february_1582_common():
    """Spec: 1582 is not a leap year, so February has 28 days."""
    assert days_in_month(1582, 2) == 28

def test_days_in_month_february_1700_common():
    """Spec: 1700 is not a leap year, so February has 28 days."""
    assert days_in_month(1700, 2) == 28

def test_next_date_1582_10_03_to_1582_10_04():
    """Spec: the day before the reform gap advances normally."""
    assert next_date(1582, 10, 3) == "1582-10-04"

def test_next_date_1582_10_16_to_1582_10_17():
    """Spec: the day after the reform gap advances normally."""
    assert next_date(1582, 10, 16) == "1582-10-17"

def test_next_date_1700_feb_28_to_mar_01():
    """Spec: 1700 is not a leap year, so February 28 advances to March 1."""
    assert next_date(1700, 2, 28) == "1700-03-01"

def test_next_date_1800_feb_28_to_mar_01():
    """Spec: 1800 is not a leap year, so February 28 advances to March 1."""
    assert next_date(1800, 2, 28) == "1800-03-01"

def test_next_date_2200_feb_28_to_mar_01():
    """Spec: 2200 is not a leap year, so February 28 advances to March 1."""
    assert next_date(2200, 2, 28) == "2200-03-01"

def test_next_date_2300_feb_28_to_mar_01():
    """Spec: 2300 is not a leap year, so February 28 advances to March 1."""
    assert next_date(2300, 2, 28) == "2300-03-01"

def test_next_date_5000_01_01_to_5000_01_02():
    """Spec: 5000-01-01 is within range and advances to 5000-01-02."""
    assert next_date(5000, 1, 1) == "5000-01-02"

def test_next_date_invalid_month_zero_error_precedes_day_zero():
    """Spec: month validation occurs before day validation; month 0 must raise a month-related ValueError even when day is 0."""
    with pytest.raises(ValueError, match="[Mm]onth"):
        next_date(2023, 0, 0)

def test_next_date_invalid_month_thirteen_error_precedes_day_zero():
    """Spec: month validation occurs before day validation; month 13 must raise a month-related ValueError even when day is 0."""
    with pytest.raises(ValueError, match="[Mm]onth"):
        next_date(2023, 13, 0)

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被 400 整除的年份为闰年（如 2000 年）]
def test_is_leap_year_2000_divisible_by_400():
    """Spec: year divisible by 400 is a leap year (Gregorian rule)."""
    assert is_leap_year(2000) is True

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被400整除的年份为闰年（如1600）]
def test_is_leap_year_1600_divisible_by_400():
    """Spec: year 1600 is divisible by 400 and must be a leap year."""
    assert is_leap_year(1600) is True

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被400整除的年份为闰年，例如2400]
def test_is_leap_year_2400_divisible_by_400():
    """Spec: year 2400 is divisible by 400 and must be a leap year."""
    assert is_leap_year(2400) is True

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被400整除的年份为闰年，2000年2月应有29天]
def test_days_in_month_february_century_leap_2000():
    """Spec: February 2000 has 29 days because 2000 is divisible by 400."""
    assert days_in_month(2000, 2) == 29

# [Oracle Guard: Confirmed SUT Defect | Section 4 upper-bound constraint: input 5000-12-31 must raise ValueError because its next day exceeds 5000-12-31.]
def test_next_date_rejects_maximum_date_5000_12_31():
    """Spec: next day of 5000-12-31 exceeds the supported maximum and raises ValueError."""
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)

# [Oracle Guard: Confirmed SUT Defect | 1582年10月5日至14日不存在，必须抛出 ValueError]
def test_1582_10_05_is_invalid():
    """Spec: 1582-10-05 did not exist historically and must raise ValueError."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)

# [Oracle Guard: Confirmed SUT Defect | 1582-10-05 through 1582-10-14 are skipped Gregorian reform dates and must raise ValueError.]
def test_1582_10_06_is_invalid():
    """Spec: 1582-10-06 is inside the skipped reform interval and invalid."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 6)

# [Oracle Guard: Confirmed SUT Defect | 1582-10-05 through 1582-10-14 are invalid dates and must raise ValueError.]
def test_1582_10_10_is_invalid():
    """Spec: an interior date of the skipped reform interval is invalid."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 10)

# [Oracle Guard: Confirmed SUT Defect | 1582-10-05 through 1582-10-14 are invalid Gregorian dates and must raise ValueError]
def test_1582_10_14_is_invalid():
    """Spec: 1582-10-14 is the last skipped date and must raise ValueError."""
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)

# [Oracle Guard: Confirmed SUT Defect | Leap year rule: years divisible by 400 are leap years, so 2000-02-28 must advance to 2000-02-29.]
def test_next_date_century_leap_2000_feb_28_to_feb_29():
    """Spec: 2000 is divisible by 400, so 2000-02-28 advances to 2000-02-29."""
    assert next_date(2000, 2, 28) == "2000-02-29"

# [Oracle Guard: Confirmed SUT Defect | Leap year rule: years divisible by 400, such as 2000, are leap years and February has 29 days.]
def test_next_date_century_leap_2000_feb_29_to_mar_01():
    """Spec: 2000-02-29 is valid and advances to 2000-03-01."""
    assert next_date(2000, 2, 29) == "2000-03-01"

# [Oracle Guard: Confirmed SUT Defect | 置闰法则：能被 400 整除的年份为闰年，1600 年 2 月有 29 天，2 月 28 日的下一天应为 2 月 29 日。]
def test_next_date_century_leap_1600_feb_28_to_feb_29():
    """Spec: 1600 is divisible by 400, so February 28 advances to February 29."""
    assert next_date(1600, 2, 28) == "1600-02-29"

# [Oracle Guard: Confirmed SUT Defect | Gregorian leap-year rule: years divisible by 400 are leap years, so 2400 has Feb 29.]
def test_next_date_century_leap_2400_feb_28_to_feb_29():
    """Spec: 2400 is divisible by 400, so February 28 advances to February 29."""
    assert next_date(2400, 2, 28) == "2400-02-29"
