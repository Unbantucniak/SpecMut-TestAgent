"""pytest test suite for sut.next_date.

Specification inferred from the module docstring/comments:
  * Gregorian leap-year rule for year >= 1582: divisible by 4 and (not by 100 or by 400).
  * Julian leap-year rule for year < 1582: divisible by 4.
  * Valid date range is 1582-01-01 .. 5000-12-31 (inclusive).  There is no
    "next day" for 5000-12-31, so it must be rejected.
  * The Gregorian calendar reform skipped 1582-10-05 .. 1582-10-14: these dates
    never existed and must be rejected; 1582-10-04 is followed by 1582-10-15.
"""

import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


# ---------------------------------------------------------------------------
# is_leap_year
# ---------------------------------------------------------------------------

def test_is_leap_year_ordinary_leap_years():
    assert is_leap_year(2024) is True
    assert is_leap_year(2028) is True
    assert is_leap_year(1996) is True


def test_is_leap_year_ordinary_common_years():
    assert is_leap_year(2023) is False
    assert is_leap_year(2025) is False


def test_is_leap_year_century_not_divisible_by_400_is_common():
    assert is_leap_year(1700) is False
    assert is_leap_year(1800) is False
    assert is_leap_year(1900) is False
    assert is_leap_year(2100) is False
    assert is_leap_year(5000) is False


def test_is_leap_year_century_divisible_by_400_is_leap():
    # Gregorian century leap years: divisible by 400 (ND-B2).
    assert is_leap_year(1600) is True
    assert is_leap_year(2000) is True
    assert is_leap_year(2400) is True
    assert is_leap_year(2800) is True
    assert is_leap_year(4800) is True


def test_is_leap_year_julian_rule_before_1582():
    # Before 1582 the Julian rule applies: every year divisible by 4 is leap.
    assert is_leap_year(1580) is True
    assert is_leap_year(1500) is True
    assert is_leap_year(1496) is True
    assert is_leap_year(1581) is False
    assert is_leap_year(1499) is False


def test_is_leap_year_1582_itself_is_not_leap():
    assert is_leap_year(1582) is False


# ---------------------------------------------------------------------------
# days_in_month
# ---------------------------------------------------------------------------

def test_days_in_month_31_day_months():
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2024, month) == 31


def test_days_in_month_30_day_months():
    for month in (4, 6, 9, 11):
        assert days_in_month(2024, month) == 30


def test_days_in_month_february_common_year():
    assert days_in_month(2023, 2) == 28
    assert days_in_month(1900, 2) == 28
    assert days_in_month(2100, 2) == 28


def test_days_in_month_february_ordinary_leap_year():
    assert days_in_month(2024, 2) == 29
    assert days_in_month(1996, 2) == 29


def test_days_in_month_february_century_leap_year():
    # ND-B2: century leap years must have 29 days in February.
    assert days_in_month(1600, 2) == 29
    assert days_in_month(2000, 2) == 29
    assert days_in_month(2400, 2) == 29


def test_days_in_month_february_before_1582_uses_julian_rule():
    assert days_in_month(1580, 2) == 29
    assert days_in_month(1582, 2) == 28


def test_days_in_month_invalid_month_raises():
    with pytest.raises(ValueError):
        days_in_month(2024, 0)
    with pytest.raises(ValueError):
        days_in_month(2024, 13)
    with pytest.raises(ValueError):
        days_in_month(2024, -1)


# ---------------------------------------------------------------------------
# next_date: argument type validation
# ---------------------------------------------------------------------------

def test_next_date_rejects_bool_year():
    with pytest.raises(TypeError):
        next_date(True, 1, 1)
    with pytest.raises(TypeError):
        next_date(False, 1, 1)


def test_next_date_rejects_bool_month():
    with pytest.raises(TypeError):
        next_date(2024, True, 1)


def test_next_date_rejects_bool_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, True)


def test_next_date_rejects_non_integer_year():
    with pytest.raises(TypeError):
        next_date(2024.0, 1, 1)
    with pytest.raises(TypeError):
        next_date("2024", 1, 1)
    with pytest.raises(TypeError):
        next_date(None, 1, 1)


def test_next_date_rejects_non_integer_month():
    with pytest.raises(TypeError):
        next_date(2024, 1.0, 1)
    with pytest.raises(TypeError):
        next_date(2024, "1", 1)


def test_next_date_rejects_non_integer_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, 1.0)
    with pytest.raises(TypeError):
        next_date(2024, 1, "1")


# ---------------------------------------------------------------------------
# next_date: range validation
# ---------------------------------------------------------------------------

def test_next_date_year_below_supported_range():
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)
    with pytest.raises(ValueError):
        next_date(0, 1, 1)


def test_next_date_year_above_supported_range():
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)
    with pytest.raises(ValueError):
        next_date(9999, 12, 31)


def test_next_date_month_below_range():
    with pytest.raises(ValueError):
        next_date(2024, 0, 1)


def test_next_date_month_above_range():
    with pytest.raises(ValueError):
        next_date(2024, 13, 1)


def test_next_date_day_below_range():
    with pytest.raises(ValueError):
        next_date(2024, 1, 0)
    with pytest.raises(ValueError):
        next_date(2024, 12, 0)


def test_next_date_day_above_range_for_31_day_month():
    with pytest.raises(ValueError):
        next_date(2024, 1, 32)


def test_next_date_day_above_range_for_30_day_month():
    with pytest.raises(ValueError):
        next_date(2023, 4, 31)


def test_next_date_day_above_range_for_common_february():
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)


def test_next_date_day_above_range_for_leap_february():
    with pytest.raises(ValueError):
        next_date(2024, 2, 30)


# ---------------------------------------------------------------------------
# next_date: normal increments
# ---------------------------------------------------------------------------

def test_next_date_within_month():
    assert next_date(2024, 3, 15) == "2024-03-16"
    assert next_date(1582, 1, 1) == "1582-01-02"


def test_next_date_zero_pads_month_and_day():
    assert next_date(2024, 1, 9) == "2024-01-10"
    assert next_date(2024, 9, 9) == "2024-09-10"
    assert next_date(1582, 1, 9) == "1582-01-10"


def test_next_date_last_day_of_31_day_month():
    assert next_date(2024, 1, 31) == "2024-02-01"
    assert next_date(2024, 3, 31) == "2024-04-01"
    assert next_date(2024, 7, 31) == "2024-08-01"
    assert next_date(2024, 8, 31) == "2024-09-01"
    assert next_date(2024, 10, 31) == "2024-11-01"


def test_next_date_last_day_of_30_day_month():
    assert next_date(2024, 4, 30) == "2024-05-01"
    assert next_date(2024, 6, 30) == "2024-07-01"
    assert next_date(2024, 9, 30) == "2024-10-01"
    assert next_date(2024, 11, 30) == "2024-12-01"


def test_next_date_last_day_of_common_february():
    assert next_date(2023, 2, 28) == "2023-03-01"
    assert next_date(1900, 2, 28) == "1900-03-01"
    assert next_date(2100, 2, 28) == "2100-03-01"


def test_next_date_last_day_of_ordinary_leap_february():
    assert next_date(2024, 2, 28) == "2024-02-29"
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_next_date_last_day_of_century_leap_february():
    # ND-B2: 1600/2000/2400 are leap years, so 28 Feb is followed by 29 Feb.
    assert next_date(1600, 2, 28) == "1600-02-29"
    assert next_date(2000, 2, 28) == "2000-02-29"
    assert next_date(2400, 2, 28) == "2400-02-29"


def test_next_date_julian_leap_february_before_1582():
    assert next_date(1580, 2, 28) == "1580-02-29"
    assert next_date(1580, 2, 29) == "1580-03-01"
    assert next_date(1582, 2, 28) == "1582-03-01"


def test_next_date_year_rollover():
    assert next_date(2023, 12, 31) == "2024-01-01"
    assert next_date(1999, 12, 31) == "2000-01-01"
    assert next_date(1582, 12, 31) == "1583-01-01"


# ---------------------------------------------------------------------------
# next_date: calendar reform gap (1582-10-05 .. 1582-10-14)
# ---------------------------------------------------------------------------

def test_next_date_day_before_calendar_reform_jumps_to_15th():
    assert next_date(1582, 10, 4) == "1582-10-15"


def test_next_date_days_before_calendar_reform_are_ordinary():
    assert next_date(1582, 9, 30) == "1582-10-01"
    assert next_date(1582, 10, 1) == "1582-10-02"
    assert next_date(1582, 10, 2) == "1582-10-03"
    assert next_date(1582, 10, 3) == "1582-10-04"


@pytest.mark.parametrize("day", [5, 6, 7, 8, 9, 10, 11, 12, 13, 14])
def test_next_date_rejects_skipped_calendar_days(day):
    # ND-B1: these days never existed in the Gregorian reform.
    with pytest.raises(ValueError):
        next_date(1582, 10, day)


def test_next_date_days_after_calendar_reform_are_ordinary():
    assert next_date(1582, 10, 15) == "1582-10-16"
    assert next_date(1582, 10, 16) == "1582-10-17"
    assert next_date(1582, 10, 31) == "1582-11-01"


# ---------------------------------------------------------------------------
# next_date: upper bound of the supported range
# ---------------------------------------------------------------------------

def test_next_date_last_supported_day_minus_one():
    assert next_date(5000, 12, 30) == "5000-12-31"


def test_next_date_last_supported_day_has_no_successor():
    # ND-B3: 5000-12-31 is the last supported date; no 5001-01-01 may be produced.
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)


def test_next_date_other_years_near_upper_bound():
    assert next_date(5000, 1, 31) == "5000-02-01"
    assert next_date(5000, 6, 30) == "5000-07-01"
    assert next_date(4999, 12, 31) == "5000-01-01"
