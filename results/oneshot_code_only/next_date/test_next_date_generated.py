import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


def test_is_leap_year_julian_rule_before_1582_divisible_by_4():
    assert is_leap_year(1500) is True
    assert is_leap_year(1580) is True
    assert is_leap_year(400) is True


def test_is_leap_year_julian_rule_before_1582_not_divisible_by_4():
    assert is_leap_year(1501) is False
    assert is_leap_year(1581) is False
    assert is_leap_year(401) is False


def test_is_leap_year_1582_is_not_leap():
    assert is_leap_year(1582) is False


def test_is_leap_year_gregorian_regular_leap_year():
    assert is_leap_year(1584) is True
    assert is_leap_year(2024) is True
    assert is_leap_year(4996) is True


def test_is_leap_year_gregorian_century_not_divisible_by_400():
    assert is_leap_year(1700) is False
    assert is_leap_year(1800) is False
    assert is_leap_year(1900) is False
    assert is_leap_year(2100) is False


def test_is_leap_year_1600_is_leap():
    assert is_leap_year(1600) is True


def test_is_leap_year_2000_is_leap():
    assert is_leap_year(2000) is True


def test_is_leap_year_2400_is_leap():
    assert is_leap_year(2400) is True


def test_days_in_month_31_day_months():
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2024, month) == 31


def test_days_in_month_30_day_months():
    for month in (4, 6, 9, 11):
        assert days_in_month(2024, month) == 30


def test_days_in_month_february_non_leap_year():
    assert days_in_month(2023, 2) == 28
    assert days_in_month(1582, 2) == 28
    assert days_in_month(1900, 2) == 28


def test_days_in_month_february_regular_leap_year():
    assert days_in_month(2024, 2) == 29


def test_days_in_month_february_1600_has_29_days():
    assert days_in_month(1600, 2) == 29


def test_days_in_month_february_2000_has_29_days():
    assert days_in_month(2000, 2) == 29


def test_days_in_month_february_2400_has_29_days():
    assert days_in_month(2400, 2) == 29


def test_days_in_month_february_julian_leap_year_before_1582():
    assert days_in_month(1500, 2) == 29
    assert days_in_month(1580, 2) == 29


def test_days_in_month_invalid_month_raises_value_error():
    with pytest.raises(ValueError):
        days_in_month(2024, 0)
    with pytest.raises(ValueError):
        days_in_month(2024, 13)


def test_next_date_within_month():
    assert next_date(2024, 1, 15) == "2024-01-16"


def test_next_date_month_end_31_day_month():
    assert next_date(2024, 1, 31) == "2024-02-01"


def test_next_date_month_end_30_day_month():
    assert next_date(2024, 4, 30) == "2024-05-01"


def test_next_date_year_end():
    assert next_date(2024, 12, 31) == "2025-01-01"


def test_next_date_last_supported_input_date():
    assert next_date(5000, 12, 31) == "5001-01-01"


def test_next_date_february_28_in_regular_leap_year():
    assert next_date(2024, 2, 28) == "2024-02-29"


def test_next_date_february_29_in_regular_leap_year():
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_next_date_february_28_in_non_leap_year():
    assert next_date(2023, 2, 28) == "2023-03-01"


def test_next_date_february_28_in_century_non_leap_year():
    assert next_date(1900, 2, 28) == "1900-03-01"


def test_next_date_february_29_in_century_non_leap_year_raises():
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)


def test_next_date_february_28_in_1600():
    assert next_date(1600, 2, 28) == "1600-02-29"


def test_next_date_february_29_in_1600():
    assert next_date(1600, 2, 29) == "1600-03-01"


def test_next_date_february_28_in_2000():
    assert next_date(2000, 2, 28) == "2000-02-29"


def test_next_date_february_29_in_2000():
    assert next_date(2000, 2, 29) == "2000-03-01"


def test_next_date_february_28_in_2400():
    assert next_date(2400, 2, 28) == "2400-02-29"


def test_next_date_february_29_in_2400():
    assert next_date(2400, 2, 29) == "2400-03-01"


def test_next_date_gregorian_transition_before_gap():
    assert next_date(1582, 10, 3) == "1582-10-04"


def test_next_date_gregorian_transition_skips_missing_days():
    assert next_date(1582, 10, 4) == "1582-10-15"


def test_next_date_gregorian_transition_after_gap():
    assert next_date(1582, 10, 15) == "1582-10-16"


def test_next_date_gregorian_transition_rejects_first_missing_day():
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)


def test_next_date_gregorian_transition_rejects_last_missing_day():
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)


def test_next_date_rejects_year_before_1582():
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)


def test_next_date_rejects_year_after_5000():
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)


def test_next_date_rejects_month_zero():
    with pytest.raises(ValueError):
        next_date(2024, 0, 1)


def test_next_date_rejects_month_thirteen():
    with pytest.raises(ValueError):
        next_date(2024, 13, 1)


def test_next_date_rejects_day_zero():
    with pytest.raises(ValueError):
        next_date(2024, 1, 0)


def test_next_date_rejects_day_beyond_31_day_month():
    with pytest.raises(ValueError):
        next_date(2024, 1, 32)


def test_next_date_rejects_day_beyond_30_day_month():
    with pytest.raises(ValueError):
        next_date(2024, 4, 31)


def test_next_date_rejects_february_29_in_non_leap_year():
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)


def test_next_date_rejects_february_30_in_leap_year():
    with pytest.raises(ValueError):
        next_date(2024, 2, 30)


def test_next_date_rejects_bool_year():
    with pytest.raises(TypeError):
        next_date(True, 1, 1)


def test_next_date_rejects_bool_month():
    with pytest.raises(TypeError):
        next_date(2024, True, 1)


def test_next_date_rejects_bool_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, True)


def test_next_date_rejects_float_year():
    with pytest.raises(TypeError):
        next_date(2024.0, 1, 1)


def test_next_date_rejects_float_month():
    with pytest.raises(TypeError):
        next_date(2024, 1.0, 1)


def test_next_date_rejects_float_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, 1.0)


def test_next_date_rejects_string_year():
    with pytest.raises(TypeError):
        next_date("2024", 1, 1)


def test_next_date_rejects_string_month():
    with pytest.raises(TypeError):
        next_date(2024, "1", 1)


def test_next_date_rejects_string_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, "1")
