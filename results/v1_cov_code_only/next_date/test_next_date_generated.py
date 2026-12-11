import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


# ---------------------------------------------------------------------------
# is_leap_year
# ---------------------------------------------------------------------------

def test_is_leap_year_divisible_by_4_not_century():
    assert is_leap_year(2024) is True
    assert is_leap_year(2023) is False


def test_is_leap_year_century_not_divisible_by_400():
    assert is_leap_year(1900) is False
    assert is_leap_year(2100) is False


def test_is_leap_year_divisible_by_400_returns_false():
    # Note: The SUT does not implement the "divisible by 400" exception.
    assert is_leap_year(1600) is False
    assert is_leap_year(2000) is False
    assert is_leap_year(2400) is False


def test_is_leap_year_pre_gregorian_uses_julian_rule():
    assert is_leap_year(1500) is True
    assert is_leap_year(1580) is True
    assert is_leap_year(1581) is False


def test_is_leap_year_gregorian_rule_starts_at_1582():
    # 1582 is not divisible by 4, so not leap under Gregorian rule
    assert is_leap_year(1582) is False
    # 1584 is the first leap year under Gregorian rule
    assert is_leap_year(1584) is True
    # 1583 is not leap
    assert is_leap_year(1583) is False


# ---------------------------------------------------------------------------
# days_in_month
# ---------------------------------------------------------------------------

def test_days_in_month_31_day_months():
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2023, month) == 31


def test_days_in_month_30_day_months():
    for month in (4, 6, 9, 11):
        assert days_in_month(2023, month) == 30


def test_days_in_month_february_non_leap_year():
    assert days_in_month(2023, 2) == 28
    assert days_in_month(1900, 2) == 28


def test_days_in_month_february_leap_year():
    # Non-century leap years are correctly handled.
    assert days_in_month(2024, 2) == 29
    assert days_in_month(2028, 2) == 29


def test_days_in_month_february_1582_and_1584():
    assert days_in_month(1582, 2) == 28
    assert days_in_month(1584, 2) == 29


def test_days_in_month_invalid_month_raises():
    with pytest.raises(ValueError):
        days_in_month(2023, 0)
    with pytest.raises(ValueError):
        days_in_month(2023, 13)


# ---------------------------------------------------------------------------
# next_date - normal transitions
# ---------------------------------------------------------------------------

def test_next_date_mid_month():
    assert next_date(2023, 5, 14) == "2023-05-15"


def test_next_date_zero_padding():
    assert next_date(2023, 1, 5) == "2023-01-06"
    assert next_date(2023, 9, 9) == "2023-09-10"


def test_next_date_last_day_of_31_day_month():
    assert next_date(2023, 7, 31) == "2023-08-01"
    assert next_date(2023, 12, 31) == "2024-01-01"


def test_next_date_last_day_of_30_day_month():
    assert next_date(2023, 4, 30) == "2023-05-01"
    assert next_date(2023, 6, 30) == "2023-07-01"


def test_next_date_last_day_of_february_non_leap_year():
    assert next_date(2023, 2, 28) == "2023-03-01"


def test_next_date_last_day_of_february_leap_year():
    assert next_date(2024, 2, 28) == "2024-02-29"
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_next_date_century_divisible_by_400_not_leap():
    # The SUT treats century years divisible by 400 as non-leap.
    assert next_date(2000, 2, 28) == "2000-03-01"
    assert next_date(1600, 2, 28) == "1600-03-01"
    assert next_date(2400, 2, 28) == "2400-03-01"


def test_next_date_gregorian_transition_skips_ten_days():
    assert next_date(1582, 10, 3) == "1582-10-04"
    assert next_date(1582, 10, 4) == "1582-10-15"
    assert next_date(1582, 10, 15) == "1582-10-16"


def test_next_date_minimum_supported_date():
    assert next_date(1582, 1, 1) == "1582-01-02"


def test_next_date_year_5000_end():
    assert next_date(5000, 12, 31) == "5001-01-01"


def test_next_date_year_1582_transitions():
    assert next_date(1582, 1, 31) == "1582-02-01"
    assert next_date(1582, 12, 31) == "1583-01-01"


def test_next_date_leap_year_1584():
    assert next_date(1584, 2, 28) == "1584-02-29"
    assert next_date(1584, 2, 29) == "1584-03-01"


# ---------------------------------------------------------------------------
# next_date - validation errors
# ---------------------------------------------------------------------------

def test_next_date_year_below_minimum_raises():
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)


def test_next_date_year_above_maximum_raises():
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)


def test_next_date_invalid_month_raises():
    with pytest.raises(ValueError):
        next_date(2023, 0, 1)
    with pytest.raises(ValueError):
        next_date(2023, 13, 1)


def test_next_date_invalid_day_zero_raises():
    with pytest.raises(ValueError):
        next_date(2023, 1, 0)


def test_next_date_invalid_day_exceeds_month_length_raises():
    with pytest.raises(ValueError):
        next_date(2023, 1, 32)
    with pytest.raises(ValueError):
        next_date(2023, 4, 31)
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)
    with pytest.raises(ValueError):
        next_date(2024, 2, 30)
    with pytest.raises(ValueError):
        next_date(2000, 2, 29)


def test_next_date_century_divisible_by_400_not_leap_invalid_day():
    with pytest.raises(ValueError):
        next_date(1600, 2, 29)
    with pytest.raises(ValueError):
        next_date(2400, 2, 29)


def test_next_date_bool_arguments_raise_type_error():
    with pytest.raises(TypeError):
        next_date(True, 1, 1)
    with pytest.raises(TypeError):
        next_date(2023, True, 1)
    with pytest.raises(TypeError):
        next_date(2023, 1, True)


def test_next_date_non_integer_arguments_raise_type_error():
    with pytest.raises(TypeError):
        next_date(2023.0, 1, 1)
    with pytest.raises(TypeError):
        next_date(2023, "1", 1)
    with pytest.raises(TypeError):
        next_date(2023, 1, None)
