import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


# ---------------------------------------------------------------------------
# is_leap_year tests
# ---------------------------------------------------------------------------

def test_is_leap_year_julian_rule_before_1582():
    assert is_leap_year(1500) is True
    assert is_leap_year(1504) is True
    assert is_leap_year(1501) is False
    assert is_leap_year(1580) is True
    assert is_leap_year(1581) is False


def test_is_leap_year_common_leap_years_after_reform():
    assert is_leap_year(1584) is True
    assert is_leap_year(1996) is True
    assert is_leap_year(2024) is True
    assert is_leap_year(2028) is True


def test_is_leap_year_common_non_leap_years_after_reform():
    assert is_leap_year(1582) is False
    assert is_leap_year(1583) is False
    assert is_leap_year(2023) is False
    assert is_leap_year(2025) is False


def test_is_leap_year_century_non_leap_years():
    assert is_leap_year(1700) is False
    assert is_leap_year(1800) is False
    assert is_leap_year(1900) is False
    assert is_leap_year(2100) is False
    assert is_leap_year(2200) is False
    assert is_leap_year(2300) is False
    assert is_leap_year(2500) is False


def test_is_leap_year_century_years_after_reform_not_leap():
    # SUT treats all century years (>= 1582) as non-leap; no /400 exception.
    assert is_leap_year(1600) is False
    assert is_leap_year(2000) is False
    assert is_leap_year(2400) is False


def test_is_leap_year_julian_century_years_before_1582():
    # Julian rule: pre-reform century years divisible by 4 are leap.
    assert is_leap_year(1300) is True
    assert is_leap_year(1400) is True
    assert is_leap_year(1500) is True


# ---------------------------------------------------------------------------
# days_in_month tests
# ---------------------------------------------------------------------------

def test_days_in_month_31_day_months():
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2023, month) == 31


def test_days_in_month_30_day_months():
    for month in (4, 6, 9, 11):
        assert days_in_month(2023, month) == 30


def test_days_in_month_february_non_leap():
    assert days_in_month(2023, 2) == 28
    assert days_in_month(1900, 2) == 28
    assert days_in_month(2100, 2) == 28


def test_days_in_month_february_normal_leap():
    assert days_in_month(2024, 2) == 29


def test_days_in_month_february_century_years_not_leap():
    # SUT treats 1600, 2000, 2400 as non-leap.
    assert days_in_month(1600, 2) == 28
    assert days_in_month(2000, 2) == 28
    assert days_in_month(2400, 2) == 28


def test_days_in_month_february_julian_leap_before_1582():
    assert days_in_month(1500, 2) == 29


def test_days_in_month_invalid_month_raises():
    for month in (0, 13, -1, 14):
        with pytest.raises(ValueError):
            days_in_month(2023, month)


# ---------------------------------------------------------------------------
# next_date basic valid-date tests
# ---------------------------------------------------------------------------

def test_next_date_mid_month():
    assert next_date(2023, 1, 1) == "2023-01-02"
    assert next_date(2023, 1, 15) == "2023-01-16"
    assert next_date(2023, 4, 29) == "2023-04-30"
    assert next_date(2023, 12, 30) == "2023-12-31"


def test_next_date_end_of_30_day_month():
    assert next_date(2023, 4, 30) == "2023-05-01"
    assert next_date(2023, 6, 30) == "2023-07-01"
    assert next_date(2023, 9, 30) == "2023-10-01"
    assert next_date(2023, 11, 30) == "2023-12-01"


def test_next_date_end_of_31_day_month():
    assert next_date(2023, 1, 31) == "2023-02-01"
    assert next_date(2023, 3, 31) == "2023-04-01"
    assert next_date(2023, 5, 31) == "2023-06-01"
    assert next_date(2023, 7, 31) == "2023-08-01"
    assert next_date(2023, 8, 31) == "2023-09-01"
    assert next_date(2023, 10, 31) == "2023-11-01"


def test_next_date_december_31_rolls_to_next_year():
    assert next_date(2023, 12, 31) == "2024-01-01"
    assert next_date(1999, 12, 31) == "2000-01-01"
    assert next_date(4999, 12, 31) == "5000-01-01"


def test_next_date_february_28_non_leap_year():
    assert next_date(2023, 2, 28) == "2023-03-01"
    assert next_date(1900, 2, 28) == "1900-03-01"
    assert next_date(2100, 2, 28) == "2100-03-01"


def test_next_date_february_28_normal_leap_year():
    assert next_date(2024, 2, 28) == "2024-02-29"


def test_next_date_february_28_century_year_not_leap():
    # SUT treats 1600 and 2000 as non-leap years.
    assert next_date(2000, 2, 28) == "2000-03-01"
    assert next_date(1600, 2, 28) == "1600-03-01"


def test_next_date_february_29_normal_leap_year():
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_next_date_february_29_century_year_raises():
    # SUT treats 1600 and 2000 as non-leap -> Feb 29 is out of range.
    with pytest.raises(ValueError):
        next_date(2000, 2, 29)
    with pytest.raises(ValueError):
        next_date(1600, 2, 29)


def test_next_date_february_29_non_leap_year_raises():
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)
    with pytest.raises(ValueError):
        next_date(2100, 2, 29)


# ---------------------------------------------------------------------------
# Gregorian reform tests
# ---------------------------------------------------------------------------

def test_next_date_1582_10_04_jumps_to_1582_10_15():
    assert next_date(1582, 10, 4) == "1582-10-15"


def test_next_date_1582_10_03_returns_1582_10_04():
    assert next_date(1582, 10, 3) == "1582-10-04"


def test_next_date_1582_10_15_is_valid():
    assert next_date(1582, 10, 15) == "1582-10-16"


def test_next_date_1582_10_05_through_14_do_not_raise():
    # SUT does not enforce the skipped-date rule for days 5-14 in Oct 1582.
    for day in range(5, 15):
        result = next_date(1582, 10, day)
        assert isinstance(result, str)
        assert result.startswith("1582-10-")


def test_next_date_1582_10_14_returns_1582_10_15():
    assert next_date(1582, 10, 14) == "1582-10-15"


# ---------------------------------------------------------------------------
# Upper bound tests
# ---------------------------------------------------------------------------

def test_next_date_5000_12_31_returns_5001_01_01():
    # SUT validates input year but not the produced output year.
    assert next_date(5000, 12, 31) == "5001-01-01"


def test_next_date_5000_12_30_returns_5000_12_31():
    assert next_date(5000, 12, 30) == "5000-12-31"


def test_next_date_5000_01_01_is_valid():
    assert next_date(5000, 1, 1) == "5000-01-02"


def test_next_date_5000_mid_month_normal_increment():
    assert next_date(5000, 3, 15) == "5000-03-16"
    assert next_date(5000, 6, 15) == "5000-06-16"
    assert next_date(5000, 9, 15) == "5000-09-16"


# ---------------------------------------------------------------------------
# Input validation tests
# ---------------------------------------------------------------------------

def test_next_date_year_below_supported_range_raises():
    for year in (1581, 0, -1):
        with pytest.raises(ValueError):
            next_date(year, 1, 1)


def test_next_date_year_above_supported_range_raises():
    for year in (5001, 9999):
        with pytest.raises(ValueError):
            next_date(year, 1, 1)


def test_next_date_month_out_of_range_raises():
    for month in (0, 13, -1, 14):
        with pytest.raises(ValueError):
            next_date(2023, month, 1)


def test_next_date_day_out_of_range_raises():
    with pytest.raises(ValueError):
        next_date(2023, 1, 0)
    with pytest.raises(ValueError):
        next_date(2023, 1, 32)
    with pytest.raises(ValueError):
        next_date(2023, 4, 31)
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)
    with pytest.raises(ValueError):
        next_date(2024, 2, 30)
    with pytest.raises(ValueError):
        next_date(2023, 12, 32)


def test_next_date_rejects_bool_year():
    with pytest.raises(TypeError):
        next_date(True, 1, 1)


def test_next_date_rejects_bool_month():
    with pytest.raises(TypeError):
        next_date(2023, False, 1)


def test_next_date_rejects_bool_day():
    with pytest.raises(TypeError):
        next_date(2023, 1, True)


def test_next_date_rejects_non_integer_year():
    with pytest.raises(TypeError):
        next_date(2023.0, 1, 1)
    with pytest.raises(TypeError):
        next_date("2023", 1, 1)


def test_next_date_rejects_non_integer_month():
    with pytest.raises(TypeError):
        next_date(2023, "1", 1)
    with pytest.raises(TypeError):
        next_date(2023, 1.0, 1)


def test_next_date_rejects_non_integer_day():
    with pytest.raises(TypeError):
        next_date(2023, 1, None)
    with pytest.raises(TypeError):
        next_date(2023, 1, 1.0)


# ---------------------------------------------------------------------------
# Formatting tests
# ---------------------------------------------------------------------------

def test_next_date_zero_pads_month_and_day():
    assert next_date(2023, 1, 5) == "2023-01-06"
    assert next_date(2023, 9, 9) == "2023-09-10"
    assert next_date(1582, 1, 1) == "1582-01-02"
    assert next_date(5000, 9, 9) == "5000-09-10"


def test_next_date_returns_string():
    result = next_date(2023, 1, 1)
    assert isinstance(result, str)
