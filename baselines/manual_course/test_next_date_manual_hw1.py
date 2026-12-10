# Manual Black-Box (Equivalence Partitioning + Boundary Value Analysis) test suite
# grounded in Theory Homework 1 for next_date.py
import pytest
from sut.next_date import next_date, is_leap_year, days_in_month


def test_normal_day_increment():
    assert next_date(2024, 3, 14) == "2024-03-15"


def test_30_day_month_end():
    assert next_date(2024, 4, 30) == "2024-05-01"


def test_31_day_month_end():
    assert next_date(2024, 1, 31) == "2024-02-01"


def test_year_end_rollover():
    assert next_date(2024, 12, 31) == "2025-01-01"


def test_common_year_feb_28():
    assert next_date(2023, 2, 28) == "2023-03-01"


def test_non_century_leap_year_feb_28_and_29():
    assert next_date(2024, 2, 28) == "2024-02-29"
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_century_non_leap_year_1900():
    assert is_leap_year(1900) is False
    assert next_date(1900, 2, 28) == "1900-03-01"
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)


def test_century_leap_year_2000():
    # Exposes ND-B2
    assert is_leap_year(2000) is True
    assert next_date(2000, 2, 28) == "2000-02-29"


def test_century_leap_year_2000_feb_29():
    # Exposes ND-B2
    assert next_date(2000, 2, 29) == "2000-03-01"


def test_gregorian_reform_transition_oct_4():
    assert next_date(1582, 10, 4) == "1582-10-15"


def test_gregorian_reform_skipped_dates_rejected():
    # Exposes ND-B1
    for skipped_day in (5, 10, 14):
        with pytest.raises(ValueError):
            next_date(1582, 10, skipped_day)


def test_lower_bound_1582_01_01_and_below():
    assert next_date(1582, 1, 1) == "1582-01-02"
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)


def test_upper_bound_5000_12_30_and_above():
    assert next_date(5000, 12, 30) == "5000-12-31"
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)


def test_upper_bound_5000_12_31_overflow():
    # Exposes ND-B3
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)


def test_invalid_month_day_and_types():
    assert days_in_month(2023, 2) == 28
    with pytest.raises(ValueError):
        days_in_month(2023, 13)
    with pytest.raises(ValueError):
        next_date(2023, 0, 1)
    with pytest.raises(ValueError):
        next_date(2023, 4, 31)
    with pytest.raises(TypeError):
        next_date(True, 1, 1)
    with pytest.raises(TypeError):
        next_date("2024", 1, 1)
