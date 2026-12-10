"""
pytest suite for sut/next_date.py.

SPECIFICATION-DRIVEN TEST SUITE
------------------------------
Every assertion below is derived from the Gregorian-calendar specification and
the documented `next_date` contract; none of the expected values have been
"tuned" to match a particular implementation.

Notes on the calendar model specified for this module:

  * A year is in the Gregorian era iff year >= 1582.  In the Gregorian era a
    year is a leap year iff it is divisible by 4 AND (not divisible by 100 OR
    divisible by 400).
  * A year < 1582 follows the Julian rule: leap iff divisible by 4.  In
    particular century years such as 1500 / 1300 are leap years pre-1582.
  * The Gregorian reform skipped 1582-10-05 .. 1582-10-14, so those ten days
    do not exist and must be rejected by `next_date`.  1582-10-04 is followed
    directly by 1582-10-15.
  * Accepted input range for `next_date`: 1582 <= year <= 5000, 1 <= month
    <= 12, 1 <= day <= days_in_month(year, month).  A result would fall
    outside the representable range (e.g. 5001-01-01) is rejected.

Some of these tests are intentionally RED against the *current* SUT because the
current SUT contains genuine defects (century years divisible by 400 handled
as non-leap, and the Gregorian-gap days accepted as valid input).  These
assertions encode the specification and are NOT relaxed to match the buggy
behaviour: against a spec-conforming implementation they pass, and against the
buggy SUT they correctly fail (i.e. they detect the defect / kill the mutant).
"""

import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


# ---------------------------------------------------------------------------
# is_leap_year — Gregorian rule (year >= 1582): leap iff %4==0 and
# (%100 != 0 or %400 == 0)
# ---------------------------------------------------------------------------

def test_is_leap_year_divisible_by_400_1600():
    assert is_leap_year(1600) is True


def test_is_leap_year_divisible_by_400_2000():
    assert is_leap_year(2000) is True


def test_is_leap_year_divisible_by_400_2400():
    assert is_leap_year(2400) is True


def test_is_leap_year_century_non_leap_1700():
    assert is_leap_year(1700) is False


def test_is_leap_year_century_non_leap_1800():
    assert is_leap_year(1800) is False


def test_is_leap_year_century_non_leap_1900():
    assert is_leap_year(1900) is False


def test_is_leap_year_century_non_leap_2100():
    assert is_leap_year(2100) is False


def test_is_leap_year_ordinary_leap_2024():
    assert is_leap_year(2024) is True


def test_is_leap_year_ordinary_non_leap_2023():
    assert is_leap_year(2023) is False


# ---------------------------------------------------------------------------
# is_leap_year — additional Gregorian-range coverage (strengthens the
# "divisible by 100 but not 400" and "divisible by 400" branches)
# ---------------------------------------------------------------------------

def test_is_leap_year_ordinary_leap_1604():
    # 1604 % 4 == 0, not a century -> leap
    assert is_leap_year(1604) is True


def test_is_leap_year_ordinary_non_leap_1605():
    assert is_leap_year(1605) is False


def test_is_leap_year_ordinary_leap_1996():
    assert is_leap_year(1996) is True


def test_is_leap_year_ordinary_non_leap_1999():
    assert is_leap_year(1999) is False


def test_is_leap_year_ordinary_leap_2004():
    assert is_leap_year(2004) is True


def test_is_leap_year_century_non_leap_2200():
    # 2200 % 100 == 0 but 2200 % 400 != 0 -> NOT leap
    assert is_leap_year(2200) is False


def test_is_leap_year_century_non_leap_2300():
    assert is_leap_year(2300) is False


def test_is_leap_year_century_leap_2800():
    # 2800 % 400 == 0 -> leap
    assert is_leap_year(2800) is True


def test_is_leap_year_century_non_leap_2900():
    assert is_leap_year(2900) is False


def test_is_leap_year_century_leap_3200():
    # 3200 % 400 == 0 -> leap
    assert is_leap_year(3200) is True


def test_is_leap_year_century_leap_3600():
    # 3600 % 400 == 0 -> leap
    assert is_leap_year(3600) is True


def test_is_leap_year_century_leap_4000():
    # 4000 % 400 == 0 -> leap
    assert is_leap_year(4000) is True


# ---------------------------------------------------------------------------
# is_leap_year — pre-Gregorian (Julian) rule: year < 1582 -> year % 4 == 0
# ---------------------------------------------------------------------------

def test_is_leap_year_pre_gregorian_julian_leap_1580():
    assert is_leap_year(1580) is True


def test_is_leap_year_pre_gregorian_julian_non_leap_1581():
    assert is_leap_year(1581) is False


def test_is_leap_year_pre_gregorian_julian_leap_1500():
    # Under the Julian rule every year divisible by 4 is a leap year,
    # including century years such as 1500.
    assert is_leap_year(1500) is True


def test_is_leap_year_pre_gregorian_julian_non_leap_1501():
    assert is_leap_year(1501) is False


def test_is_leap_year_pre_gregorian_julian_century_1300():
    # 1300 is a century year; under the Julian rule (year < 1582) it is a
    # leap year because it is divisible by 4.  (Under the Gregorian rule it
    # would NOT be a leap year -- this test pins the Julian behaviour.)
    assert is_leap_year(1300) is True


def test_is_leap_year_pre_gregorian_julian_century_1400():
    # 1400 % 4 == 0 and year < 1582 -> Julian leap year.
    assert is_leap_year(1400) is True


def test_is_leap_year_gregorian_boundary_1582_not_leap():
    # 1582 is the first Gregorian year and is not divisible by 4.
    assert is_leap_year(1582) is False


def test_is_leap_year_first_gregorian_leap_1584():
    # 1584 is the first Gregorian-era leap year.
    assert is_leap_year(1584) is True


def test_is_leap_year_1583_first_gregorian_non_leap():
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


def test_days_in_month_january_is_31():
    assert days_in_month(2024, 1) == 31


def test_days_in_month_december_is_31():
    assert days_in_month(2024, 12) == 31


def test_days_in_month_april_is_30():
    assert days_in_month(2024, 4) == 30


def test_days_in_month_february_non_leap_2023():
    assert days_in_month(2023, 2) == 28


def test_days_in_month_february_non_leap_century_1900():
    assert days_in_month(1900, 2) == 28


def test_days_in_month_february_leap_2024():
    assert days_in_month(2024, 2) == 29


def test_days_in_month_february_leap_century_1600():
    assert days_in_month(1600, 2) == 29


def test_days_in_month_february_leap_century_2000():
    assert days_in_month(2000, 2) == 29


def test_days_in_month_february_leap_century_2400():
    assert days_in_month(2400, 2) == 29


def test_days_in_month_february_leap_century_2800():
    assert days_in_month(2800, 2) == 29


def test_days_in_month_february_leap_century_4000():
    assert days_in_month(4000, 2) == 29


def test_days_in_month_february_non_leap_century_2900():
    assert days_in_month(2900, 2) == 28


def test_days_in_month_february_1582_non_leap():
    assert days_in_month(1582, 2) == 28


def test_days_in_month_february_1584_leap():
    assert days_in_month(1584, 2) == 29


def test_days_in_month_invalid_month_zero():
    with pytest.raises(ValueError):
        days_in_month(2024, 0)


def test_days_in_month_invalid_month_thirteen():
    with pytest.raises(ValueError):
        days_in_month(2024, 13)


def test_days_in_month_invalid_month_negative():
    with pytest.raises(ValueError):
        days_in_month(2024, -1)


def test_days_in_month_invalid_month_fourteen():
    with pytest.raises(ValueError):
        days_in_month(2024, 14)


# ---------------------------------------------------------------------------
# next_date — argument type validation
# ---------------------------------------------------------------------------

def test_next_date_rejects_bool_year():
    with pytest.raises(TypeError):
        next_date(True, 1, 1)


def test_next_date_rejects_bool_month():
    with pytest.raises(TypeError):
        next_date(2024, True, 1)


def test_next_date_rejects_bool_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, True)


def test_next_date_rejects_non_integer_year():
    with pytest.raises(TypeError):
        next_date("2024", 1, 1)


def test_next_date_rejects_non_integer_month():
    with pytest.raises(TypeError):
        next_date(2024, 1.0, 1)


def test_next_date_rejects_non_integer_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, None)


def test_next_date_rejects_none_year():
    with pytest.raises(TypeError):
        next_date(None, 1, 1)


def test_next_date_rejects_float_year():
    with pytest.raises(TypeError):
        next_date(2024.0, 1, 1)


def test_next_date_rejects_float_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, 1.5)


def test_next_date_rejects_string_month():
    with pytest.raises(TypeError):
        next_date(2024, "1", 1)


def test_next_date_rejects_string_day():
    with pytest.raises(TypeError):
        next_date(2024, 1, "1")


# ---------------------------------------------------------------------------
# next_date — range validation
# ---------------------------------------------------------------------------

def test_next_date_rejects_year_below_1582():
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)


def test_next_date_rejects_year_above_5000():
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)


def test_next_date_accepts_lower_bound_1582_01_01():
    assert next_date(1582, 1, 1) == "1582-01-02"


def test_next_date_1582_january_31_rolls_to_feb_1():
    assert next_date(1582, 1, 31) == "1582-02-01"


def test_next_date_rejects_month_zero():
    with pytest.raises(ValueError):
        next_date(2024, 0, 1)


def test_next_date_rejects_month_thirteen():
    with pytest.raises(ValueError):
        next_date(2024, 13, 1)


def test_next_date_rejects_month_negative():
    with pytest.raises(ValueError):
        next_date(2024, -1, 1)


def test_next_date_rejects_day_zero():
    with pytest.raises(ValueError):
        next_date(2024, 1, 0)


def test_next_date_rejects_day_negative():
    with pytest.raises(ValueError):
        next_date(2024, 1, -1)


def test_next_date_rejects_day_above_31_day_month():
    with pytest.raises(ValueError):
        next_date(2024, 1, 32)


def test_next_date_rejects_day_above_30_day_month():
    with pytest.raises(ValueError):
        next_date(2024, 4, 31)


def test_next_date_rejects_day_31_in_all_30_day_months():
    for month in (4, 6, 9, 11):
        with pytest.raises(ValueError):
            next_date(2024, month, 31)


def test_next_date_accepts_day_31_in_all_31_day_months():
    for month in (1, 3, 5, 7, 8, 10, 12):
        # Sanity: the day 31 of a 31-day month is valid as input.
        assert isinstance(next_date(2024, month, 31), str)


def test_next_date_rejects_feb_29_in_non_leap_year():
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)


def test_next_date_rejects_feb_30_in_leap_year():
    with pytest.raises(ValueError):
        next_date(2024, 2, 30)


def test_next_date_rejects_feb_30_in_non_leap_year():
    with pytest.raises(ValueError):
        next_date(2023, 2, 30)


# ---------------------------------------------------------------------------
# next_date — ordinary increments & month/year rollover
# ---------------------------------------------------------------------------

def test_next_date_mid_month_increment():
    assert next_date(2024, 1, 15) == "2024-01-16"


def test_next_date_first_day_increment():
    assert next_date(2024, 1, 1) == "2024-01-02"


def test_next_date_zero_pads_single_digit_month_and_day():
    assert next_date(2024, 9, 9) == "2024-09-10"


def test_next_date_day_before_end_of_31_day_month():
    assert next_date(2024, 1, 30) == "2024-01-31"


def test_next_date_day_before_end_of_30_day_month():
    assert next_date(2024, 6, 29) == "2024-06-30"


def test_next_date_end_of_31_day_month_rolls_to_first():
    assert next_date(2024, 1, 31) == "2024-02-01"


def test_next_date_end_of_30_day_month_rolls_to_first():
    assert next_date(2024, 4, 30) == "2024-05-01"


def test_next_date_july_31_rolls_to_august_1():
    assert next_date(2024, 7, 31) == "2024-08-01"


def test_next_date_august_31_rolls_to_september_1():
    assert next_date(2024, 8, 31) == "2024-09-01"


def test_next_date_march_31_rolls_to_april_1():
    assert next_date(2024, 3, 31) == "2024-04-01"


def test_next_date_may_31_rolls_to_june_1():
    assert next_date(2024, 5, 31) == "2024-06-01"


def test_next_date_october_31_rolls_to_november_1():
    assert next_date(2024, 10, 31) == "2024-11-01"


def test_next_date_january_31_to_feb_1_non_leap():
    assert next_date(2023, 1, 31) == "2023-02-01"


def test_next_date_september_30_rolls_to_october_1():
    assert next_date(2024, 9, 30) == "2024-10-01"


def test_next_date_november_30_rolls_to_december_1():
    assert next_date(2024, 11, 30) == "2024-12-01"


def test_next_date_december_31_rolls_to_next_year():
    assert next_date(2024, 12, 31) == "2025-01-01"


def test_next_date_rollover_each_30_day_month():
    for month in (4, 6, 9, 11):
        assert next_date(2024, month, 30) == "2024-{0:02d}-01".format(month + 1)


def test_next_date_rollover_each_31_day_month():
    for month in (1, 3, 5, 7, 8, 10):
        assert next_date(2024, month, 31) == "2024-{0:02d}-01".format(month + 1)
    # December is special: rolls into the next year.
    assert next_date(2024, 12, 31) == "2025-01-01"


# ---------------------------------------------------------------------------
# next_date — Gregorian calendar gap (1582-10-05 .. 1582-10-14 do not exist)
# ---------------------------------------------------------------------------

def test_next_date_1582_10_01_to_1582_10_02():
    assert next_date(1582, 10, 1) == "1582-10-02"


def test_next_date_1582_10_02_to_1582_10_03():
    assert next_date(1582, 10, 2) == "1582-10-03"


def test_next_date_1582_10_03_to_1582_10_04():
    assert next_date(1582, 10, 3) == "1582-10-04"


def test_next_date_1582_10_04_to_1582_10_15():
    # 1582-10-04 is the last Julian date; the reform jumps straight to the 15th.
    assert next_date(1582, 10, 4) == "1582-10-15"


def test_next_date_1582_10_15_to_1582_10_16():
    assert next_date(1582, 10, 15) == "1582-10-16"


def test_next_date_rejects_1582_10_05():
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)


def test_next_date_rejects_1582_10_10():
    with pytest.raises(ValueError):
        next_date(1582, 10, 10)


def test_next_date_rejects_1582_10_14():
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)


def test_next_date_rejects_all_days_in_gregorian_gap():
    for day in range(5, 15):
        with pytest.raises(ValueError):
            next_date(1582, 10, day)


# ---------------------------------------------------------------------------
# next_date — February transitions for leap / century years
# ---------------------------------------------------------------------------

def test_next_date_ordinary_leap_feb_28_to_29():
    assert next_date(2024, 2, 28) == "2024-02-29"


def test_next_date_ordinary_leap_feb_29_to_mar_1():
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_next_date_non_leap_feb_28_to_mar_1():
    assert next_date(2023, 2, 28) == "2023-03-01"


def test_next_date_century_leap_1600_feb_28_to_29():
    assert next_date(1600, 2, 28) == "1600-02-29"


def test_next_date_century_leap_1600_feb_29_valid():
    assert next_date(1600, 2, 29) == "1600-03-01"


def test_next_date_century_leap_2000_feb_28_to_29():
    assert next_date(2000, 2, 28) == "2000-02-29"


def test_next_date_century_leap_2000_feb_29_valid():
    assert next_date(2000, 2, 29) == "2000-03-01"


def test_next_date_century_leap_2400_feb_28_to_29():
    assert next_date(2400, 2, 28) == "2400-02-29"


def test_next_date_century_leap_2400_feb_29_valid():
    assert next_date(2400, 2, 29) == "2400-03-01"


def test_next_date_century_leap_2800_feb_28_to_29():
    assert next_date(2800, 2, 28) == "2800-02-29"


def test_next_date_century_leap_2800_feb_29_valid():
    assert next_date(2800, 2, 29) == "2800-03-01"


def test_next_date_century_leap_4000_feb_28_to_29():
    assert next_date(4000, 2, 28) == "4000-02-29"


def test_next_date_century_non_leap_1700_feb_28_to_mar_1():
    assert next_date(1700, 2, 28) == "1700-03-01"


def test_next_date_century_non_leap_1800_feb_28_to_mar_1():
    assert next_date(1800, 2, 28) == "1800-03-01"


def test_next_date_century_non_leap_1900_feb_28_to_mar_1():
    assert next_date(1900, 2, 28) == "1900-03-01"


def test_next_date_century_non_leap_2100_feb_28_to_mar_1():
    assert next_date(2100, 2, 28) == "2100-03-01"


def test_next_date_rejects_1900_feb_29():
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)


def test_next_date_rejects_1700_feb_29():
    with pytest.raises(ValueError):
        next_date(1700, 2, 29)


def test_next_date_rejects_2100_feb_29():
    with pytest.raises(ValueError):
        next_date(2100, 2, 29)


# ---------------------------------------------------------------------------
# next_date — upper / lower range boundaries
# ---------------------------------------------------------------------------

def test_next_date_upper_bound_5000_01_01():
    assert next_date(5000, 1, 1) == "5000-01-02"


def test_next_date_upper_bound_day_before_max():
    assert next_date(5000, 12, 30) == "5000-12-31"


def test_next_date_upper_bound_max_raises():
    # 5000-12-31 is the last representable date; its successor would be in
    # 5001, which is outside the supported range and must be rejected.
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)


def test_next_date_4999_dec_31_to_5000_jan_1():
    assert next_date(4999, 12, 31) == "5000-01-01"


def test_next_date_1582_dec_31_to_1583_jan_1():
    assert next_date(1582, 12, 31) == "1583-01-01"


# ---------------------------------------------------------------------------
# next_date — late-1582 (post-gap) rollovers
# ---------------------------------------------------------------------------

def test_next_date_1582_nov_30_to_dec_1():
    assert next_date(1582, 11, 30) == "1582-12-01"


def test_next_date_1582_10_16_to_17():
    assert next_date(1582, 10, 16) == "1582-10-17"


def test_next_date_1582_10_31_to_nov_1():
    assert next_date(1582, 10, 31) == "1582-11-01"
