"""White-box branch and specification-based tests for sut.next_date."""

import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


# ---------------------------------------------------------------------------
# is_leap_year : Gregorian rule (year >= 1582)
# ---------------------------------------------------------------------------

def test_is_leap_year_2000_is_leap():
    # Spec: divisible by 400 => leap year (century leap-year defect ND-B2)
    assert is_leap_year(2000) is True


def test_is_leap_year_1600_is_leap():
    assert is_leap_year(1600) is True


def test_is_leap_year_2400_is_leap():
    assert is_leap_year(2400) is True


def test_is_leap_year_1900_is_not_leap():
    # divisible by 100 but not 400 => common year
    assert is_leap_year(1900) is False


def test_is_leap_year_1700_is_not_leap():
    assert is_leap_year(1700) is False


def test_is_leap_year_1800_is_not_leap():
    assert is_leap_year(1800) is False


def test_is_leap_year_2100_is_not_leap():
    assert is_leap_year(2100) is False


def test_is_leap_year_2024_is_leap():
    assert is_leap_year(2024) is True


def test_is_leap_year_2023_is_not_leap():
    assert is_leap_year(2023) is False


# ---------------------------------------------------------------------------
# days_in_month
# ---------------------------------------------------------------------------

def test_days_in_month_thirty_one_day_months():
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2023, month) == 31


def test_days_in_month_thirty_day_months():
    for month in (4, 6, 9, 11):
        assert days_in_month(2023, month) == 30


def test_days_in_month_february_common_year():
    assert days_in_month(2023, 2) == 28


def test_days_in_month_february_leap_year_2024():
    assert days_in_month(2024, 2) == 29


def test_days_in_month_february_century_leap_year_2000():
    # ND-B2: Feb 2000 must have 29 days per Gregorian rule
    assert days_in_month(2000, 2) == 29


def test_days_in_month_february_ce_ntury_1600():
    assert days_in_month(1600, 2) == 29


def test_days_in_month_february_1900_common():
    assert days_in_month(1900, 2) == 28


def test_days_in_month_invalid_month_zero():
    with pytest.raises(ValueError):
        days_in_month(2023, 0)


def test_days_in_month_invalid_month_thirteen():
    with pytest.raises(ValueError):
        days_in_month(2023, 13)


# ---------------------------------------------------------------------------
# next_date : ordinary day increments
# ---------------------------------------------------------------------------

def test_next_date_middle_of_month():
    assert next_date(2023, 5, 15) == "2023-05-16"


def test_next_date_first_day_of_month():
    assert next_date(2023, 6, 1) == "2023-06-02"


# ---------------------------------------------------------------------------
# next_date : month-end carry
# ---------------------------------------------------------------------------

def test_next_date_january_end_to_february():
    assert next_date(2023, 1, 31) == "2023-02-01"


def test_next_date_april_end_to_may():
    assert next_date(2023, 4, 30) == "2023-05-01"


def test_next_date_december_end_carries_year():
    assert next_date(2023, 12, 31) == "2024-01-01"


def test_next_date_4999_december_end_carries_year():
    assert next_date(4999, 12, 31) == "5000-01-01"


# ---------------------------------------------------------------------------
# next_date : February / leap-year transitions
# ---------------------------------------------------------------------------

def test_next_date_common_year_feb_28_to_mar_1():
    assert next_date(2023, 2, 28) == "2023-03-01"


def test_next_date_leap_year_2024_feb_28_to_feb_29():
    assert next_date(2024, 2, 28) == "2024-02-29"


def test_next_date_leap_year_2024_feb_29_to_mar_1():
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_next_date_century_leap_year_2000_feb_28_to_feb_29():
    # ND-B2: 2000 is a leap year per spec
    assert next_date(2000, 2, 28) == "2000-02-29"


def test_next_date_century_leap_year_2000_feb_29_to_mar_1():
    assert next_date(2000, 2, 29) == "2000-03-01"


def test_next_date_century_common_year_1900_feb_28_to_mar_1():
    assert next_date(1900, 2, 28) == "1900-03-01"


# ---------------------------------------------------------------------------
# next_date : Gregorian reform gap (1582-10-05 .. 1582-10-14 invalid)
# ---------------------------------------------------------------------------

def test_next_date_1582_10_04_to_1582_10_15():
    assert next_date(1582, 10, 4) == "1582-10-15"


def test_next_date_1582_10_15_to_1582_10_16():
    assert next_date(1582, 10, 15) == "1582-10-16"


def test_next_date_1582_10_03_to_1582_10_04():
    assert next_date(1582, 10, 3) == "1582-10-04"


def test_next_date_rejects_1582_10_05():
    # ND-B1: these dates do not exist historically
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)


def test_next_date_rejects_1582_10_10():
    with pytest.raises(ValueError):
        next_date(1582, 10, 10)


def test_next_date_rejects_1582_10_14():
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)


# ---------------------------------------------------------------------------
# next_date : upper boundary 5000-12-31
# ---------------------------------------------------------------------------

def test_next_date_5000_12_30_to_5000_12_31():
    assert next_date(5000, 12, 30) == "5000-12-31"


def test_next_date_5000_12_31_must_raise():
    # ND-B3: next day is out of supported range
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)


# ---------------------------------------------------------------------------
# next_date : lower boundary
# ---------------------------------------------------------------------------

def test_next_date_1582_01_01():
    assert next_date(1582, 1, 1) == "1582-01-02"


# ---------------------------------------------------------------------------
# next_date : range validation (ValueError)
# ---------------------------------------------------------------------------

def test_next_date_year_below_1582_raises():
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)


def test_next_date_year_above_5000_raises():
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)


def test_next_date_month_zero_raises():
    with pytest.raises(ValueError):
        next_date(2023, 0, 15)


def test_next_date_month_thirteen_raises():
    with pytest.raises(ValueError):
        next_date(2023, 13, 15)


def test_next_date_day_zero_raises():
    with pytest.raises(ValueError):
        next_date(2023, 1, 0)


def test_next_date_day_beyond_month_end_raises():
    with pytest.raises(ValueError):
        next_date(2023, 4, 31)


def test_next_date_feb_29_in_common_year_raises():
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)


def test_next_date_feb_29_in_1900_raises():
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)


# ---------------------------------------------------------------------------
# next_date : type validation (TypeError)
# ---------------------------------------------------------------------------

def test_next_date_bool_year_raises_type_error():
    with pytest.raises(TypeError):
        next_date(True, 1, 1)


def test_next_date_bool_month_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, True, 1)


def test_next_date_bool_day_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, 1, True)


def test_next_date_float_year_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023.0, 1, 1)


def test_next_date_string_year_raises_type_error():
    with pytest.raises(TypeError):
        next_date("2023", 1, 1)


def test_next_date_float_month_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, 1.0, 1)


def test_next_date_string_day_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, 1, "1")
