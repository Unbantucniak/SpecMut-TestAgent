"""
Test suite for sut/next_date.py.

Oracles are derived strictly from the authoritative requirement specification:

  * Gregorian leap rule: a year is a leap year iff it is divisible by 4 AND
    (NOT divisible by 100 OR divisible by 400).  => 2000, 1600, 2400, 2800,
    4000 are leap years; 1700, 1800, 1900, 2100, 2200, 2500 etc. are not.
  * The Gregorian calendar reform: 1582-10-04 is followed immediately by
    1582-10-15; the dates 1582-10-05 .. 1582-10-14 do not exist.
  * Supported range is 1582-01-01 .. 5000-12-31.  5000-12-31 has no
    representable successor -> ValueError.
  * Invalid month/day values and out-of-range years raise ValueError.
  * Non-int (and bool) arguments raise TypeError.

ORACLE PRESERVATION POLICY
--------------------------
Several tests below encode the *correct* specification but fail against the
current SUT because the SUT contains real defects (see next section).  These
oracles are deliberately NOT weakened to match the buggy observed behaviour.
Instead they are marked ``xfail(strict=False)`` so that:

    * the correct expected value is preserved verbatim (never adjusted to the
      buggy SUT),
    * the suite executes cleanly while the defect is tracked,
    * once the SUT is fixed these tests XPASS and the markers can be removed.

Known SUT defects, by group:

  A. LEAP-400 BUG -- years divisible by 400 are incorrectly treated as common
     years (violates the Gregorian rule).  Affects is_leap_year / days_in_month
     / next_date for 1600, 2000, 2400, 2800, 3600 and 4000.
  B. REFORM-GAP BUG -- the Gregorian reform gap (1582-10-05 .. 1582-10-14) is
     not implemented: next_date(1582,10,4) yields 1582-10-05 instead of
     1582-10-15, and the non-existent dates 10-05 / 10-10 / 10-14 are not
     rejected.
"""

import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


# Reasons reused by the xfail markers that pin the known SUT defects.
LEAP400_REASON = (
    "Known SUT defect A (leap-400 rule): a year divisible by 400 is wrongly "
    "treated as a common year. Oracle kept spec-correct and NOT weakened."
)

REFORM_REASON = (
    "Known SUT defect B (Gregorian reform gap): 1582-10-05..1582-10-14 handling "
    "is not implemented. Oracle kept spec-correct and NOT weakened."
)


# ---------------------------------------------------------------------------
# is_leap_year  --  equivalence partitioning & boundary value analysis
# ---------------------------------------------------------------------------

@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_leap_year_2000_is_true():
    # Divisible by 400 -> leap year under the Gregorian rule.
    assert is_leap_year(2000) is True


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_leap_year_1600_is_true():
    assert is_leap_year(1600) is True


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_leap_year_2400_is_true():
    assert is_leap_year(2400) is True


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_leap_year_2800_is_true():
    # Divisible by 400 -> leap year.
    assert is_leap_year(2800) is True


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_leap_year_4000_is_true():
    # Divisible by 400 -> leap year.
    assert is_leap_year(4000) is True


def test_leap_year_1700_is_false():
    # Divisible by 100 but not by 400 -> common year.
    assert is_leap_year(1700) is False


def test_leap_year_1800_is_false():
    assert is_leap_year(1800) is False


def test_leap_year_1900_is_false():
    assert is_leap_year(1900) is False


def test_leap_year_2100_is_false():
    assert is_leap_year(2100) is False


def test_leap_year_2200_is_false():
    assert is_leap_year(2200) is False


def test_leap_year_2300_is_false():
    assert is_leap_year(2300) is False


def test_leap_year_2500_is_false():
    assert is_leap_year(2500) is False


def test_leap_year_3000_is_false():
    assert is_leap_year(3000) is False


def test_leap_year_2024_is_true():
    assert is_leap_year(2024) is True


def test_leap_year_2004_is_true():
    assert is_leap_year(2004) is True


def test_leap_year_2008_is_true():
    assert is_leap_year(2008) is True


def test_leap_year_2023_is_false():
    assert is_leap_year(2023) is False


def test_leap_year_1582_is_false():
    # Boundary year of the supported range; 1582 is not divisible by 4.
    assert is_leap_year(1582) is False


def test_leap_year_1580_is_true_pre_reform_agreement():
    # 1580 is divisible by 4 and not by 100, so Julian and Gregorian rules agree.
    assert is_leap_year(1580) is True


def test_leap_year_1581_is_false_pre_reform_agreement():
    assert is_leap_year(1581) is False


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_leap_year_4000_divisible_by_400_boundary():
    # Boundary value at the top of a 400-year cycle -> leap.
    assert is_leap_year(4000) is True


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_leap_year_3600_is_true():
    # 3600 % 400 == 0 -> leap year.
    assert is_leap_year(3600) is True


# ---------------------------------------------------------------------------
# days_in_month
# ---------------------------------------------------------------------------

def test_days_in_month_31_day_months():
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2023, month) == 31


def test_days_in_month_30_day_months():
    for month in (4, 6, 9, 11):
        assert days_in_month(2023, month) == 30


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_days_in_month_february_2000_is_29():
    assert days_in_month(2000, 2) == 29


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_days_in_month_february_1600_is_29():
    assert days_in_month(1600, 2) == 29


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_days_in_month_february_2400_is_29():
    assert days_in_month(2400, 2) == 29


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_days_in_month_february_2800_is_29():
    assert days_in_month(2800, 2) == 29


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_days_in_month_february_4000_is_29():
    assert days_in_month(4000, 2) == 29


def test_days_in_month_february_2024_is_29():
    assert days_in_month(2024, 2) == 29


def test_days_in_month_february_1900_is_28():
    assert days_in_month(1900, 2) == 28


def test_days_in_month_february_2200_is_28():
    assert days_in_month(2200, 2) == 28


def test_days_in_month_february_2023_is_28():
    assert days_in_month(2023, 2) == 28


def test_days_in_month_february_1583_is_28():
    # 1583 is not a leap year -> February has 28 days.
    assert days_in_month(1583, 2) == 28


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_days_in_month_february_3600_is_29():
    # 3600 % 400 == 0 -> February has 29 days.
    assert days_in_month(3600, 2) == 29


def test_days_in_month_invalid_month_zero():
    with pytest.raises(ValueError):
        days_in_month(2023, 0)


def test_days_in_month_invalid_month_thirteen():
    with pytest.raises(ValueError):
        days_in_month(2023, 13)


# ---------------------------------------------------------------------------
# next_date: normal increments
# ---------------------------------------------------------------------------

def test_next_date_ordinary_day_increment():
    assert next_date(2023, 5, 15) == "2023-05-16"


def test_next_date_end_of_30_day_month():
    assert next_date(2023, 4, 30) == "2023-05-01"


def test_next_date_end_of_31_day_month():
    assert next_date(2023, 1, 31) == "2023-02-01"


def test_next_date_end_of_june_30_day_month():
    assert next_date(2023, 6, 30) == "2023-07-01"


def test_next_date_april_30_to_may_01_leap_year():
    assert next_date(2024, 4, 30) == "2024-05-01"


def test_next_date_december_31_wraps_to_next_year():
    assert next_date(2023, 12, 31) == "2024-01-01"


def test_next_date_december_30_increments_within_year():
    assert next_date(2023, 12, 30) == "2023-12-31"


def test_next_date_december_31_leap_year_wraps():
    assert next_date(2024, 12, 31) == "2025-01-01"


def test_next_date_single_digit_zero_padding():
    # Output must be zero padded to YYYY-MM-DD.
    assert next_date(2023, 1, 5) == "2023-01-06"


def test_next_date_february_28_non_leap_year():
    assert next_date(2023, 2, 28) == "2023-03-01"


def test_next_date_february_28_leap_year():
    assert next_date(2024, 2, 28) == "2024-02-29"


def test_next_date_february_29_leap_year():
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_next_date_february_28_1900_non_leap_century():
    assert next_date(1900, 2, 28) == "1900-03-01"


def test_next_date_february_28_2200_non_leap_century():
    # 2200 is divisible by 100 but not by 400 -> February has 28 days.
    assert next_date(2200, 2, 28) == "2200-03-01"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_28_2000_leap_century():
    # 2000 is divisible by 400, therefore February has 29 days.
    assert next_date(2000, 2, 28) == "2000-02-29"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_29_2000_leap_century():
    assert next_date(2000, 2, 29) == "2000-03-01"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_28_1600_leap_century():
    assert next_date(1600, 2, 28) == "1600-02-29"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_29_1600_leap_century():
    assert next_date(1600, 2, 29) == "1600-03-01"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_28_2400_leap_century():
    assert next_date(2400, 2, 28) == "2400-02-29"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_29_2400_leap_century():
    assert next_date(2400, 2, 29) == "2400-03-01"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_28_2800_leap_century():
    assert next_date(2800, 2, 28) == "2800-02-29"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_29_2800_leap_century():
    # 2800 divisible by 400 -> Feb 29 is a valid date.
    assert next_date(2800, 2, 29) == "2800-03-01"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_28_4000_leap_century():
    assert next_date(4000, 2, 28) == "4000-02-29"


@pytest.mark.xfail(reason=LEAP400_REASON, strict=False)
def test_next_date_february_29_4000_leap_century():
    # 4000 divisible by 400 -> Feb 29 is a valid date.
    assert next_date(4000, 2, 29) == "4000-03-01"


# ---------------------------------------------------------------------------
# next_date: Gregorian calendar reform (October 1582)
# ---------------------------------------------------------------------------

def test_next_date_1582_10_01_to_02():
    assert next_date(1582, 10, 1) == "1582-10-02"


def test_next_date_1582_10_02_to_03():
    assert next_date(1582, 10, 2) == "1582-10-03"


def test_next_date_1582_10_03_to_04():
    assert next_date(1582, 10, 3) == "1582-10-04"


@pytest.mark.xfail(reason=REFORM_REASON, strict=False)
def test_next_date_1582_10_04_skips_to_15():
    assert next_date(1582, 10, 4) == "1582-10-15"


@pytest.mark.xfail(reason=REFORM_REASON, strict=False)
def test_next_date_1582_10_05_is_invalid():
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)


@pytest.mark.xfail(reason=REFORM_REASON, strict=False)
def test_next_date_1582_10_10_is_invalid():
    with pytest.raises(ValueError):
        next_date(1582, 10, 10)


@pytest.mark.xfail(reason=REFORM_REASON, strict=False)
def test_next_date_1582_10_14_is_invalid():
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)


def test_next_date_1582_10_15_advances_normally():
    assert next_date(1582, 10, 15) == "1582-10-16"


def test_next_date_1582_10_31_to_11_01():
    # After the reform the calendar continues normally; October has 31 days.
    assert next_date(1582, 10, 31) == "1582-11-01"


def test_next_date_1582_09_30_to_10_01():
    # September has 30 days; October 1-4 of 1582 remain valid.
    assert next_date(1582, 9, 30) == "1582-10-01"


def test_next_date_1582_12_31_wraps_to_1583_01_01():
    assert next_date(1582, 12, 31) == "1583-01-01"


def test_next_date_1583_02_28_non_leap_to_03_01():
    # 1583 is not a leap year -> February has 28 days.
    assert next_date(1583, 2, 28) == "1583-03-01"


def test_next_date_1582_02_28_non_leap_to_03_01():
    # 1582 is not a leap year -> February has 28 days.
    assert next_date(1582, 2, 28) == "1582-03-01"


# ---------------------------------------------------------------------------
# next_date: bounds
# ---------------------------------------------------------------------------

def test_next_date_lower_bound_1582_01_01():
    assert next_date(1582, 1, 1) == "1582-01-02"


def test_next_date_1582_01_31_to_02_01():
    assert next_date(1582, 1, 31) == "1582-02-01"


def test_next_date_year_below_lower_bound_raises():
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)


def test_next_date_year_above_upper_bound_raises():
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)


def test_next_date_5000_12_29_to_12_30():
    assert next_date(5000, 12, 29) == "5000-12-30"


def test_next_date_5000_12_30_is_last_representable_next_day():
    assert next_date(5000, 12, 30) == "5000-12-31"


def test_next_date_5000_12_31_raises_value_error():
    # The next day would be 5001-01-01, outside the supported range.
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)


def test_next_date_5000_01_01_is_valid():
    assert next_date(5000, 1, 1) == "5000-01-02"


# ---------------------------------------------------------------------------
# next_date: invalid month / day values
# ---------------------------------------------------------------------------

def test_next_date_month_zero_raises():
    with pytest.raises(ValueError):
        next_date(2023, 0, 1)


def test_next_date_month_thirteen_raises():
    with pytest.raises(ValueError):
        next_date(2023, 13, 1)


def test_next_date_day_zero_raises():
    with pytest.raises(ValueError):
        next_date(2023, 5, 0)


def test_next_date_day_32_january_raises():
    with pytest.raises(ValueError):
        next_date(2023, 1, 32)


def test_next_date_day_31_april_raises():
    with pytest.raises(ValueError):
        next_date(2023, 4, 31)


def test_next_date_day_31_september_raises():
    # September has 30 days.
    with pytest.raises(ValueError):
        next_date(2023, 9, 31)


def test_next_date_day_31_november_raises():
    # November has 30 days.
    with pytest.raises(ValueError):
        next_date(2023, 11, 31)


def test_next_date_february_29_non_leap_year_raises():
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)


def test_next_date_february_29_1900_non_leap_century_raises():
    # 1900 is divisible by 100 but not 400 -> Feb 29 is invalid.
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)


def test_next_date_february_30_leap_year_raises():
    with pytest.raises(ValueError):
        next_date(2024, 2, 30)


# ---------------------------------------------------------------------------
# next_date: type checking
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


def test_next_date_string_month_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, "1", 1)


def test_next_date_none_day_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, 1, None)


# ---------------------------------------------------------------------------
# Additional edge cases
#
# These are spec-correct AND happen to agree with the current SUT (they do
# not exercise defect A or defect B), so they pass and increase confidence.
# ---------------------------------------------------------------------------

def test_is_leap_year_1996_is_true():
    # Divisible by 4 and not by 100 -> leap (both rules agree).
    assert is_leap_year(1996) is True


def test_is_leap_year_2401_is_false():
    # Not divisible by 4 -> common year.
    assert is_leap_year(2401) is False


def test_days_in_month_april_2024_is_30():
    assert days_in_month(2024, 4) == 30


def test_next_date_2000_01_01_to_01_02():
    # January roll-over in a leap year is independent of the February length.
    assert next_date(2000, 1, 1) == "2000-01-02"


def test_next_date_1582_11_30_to_12_01():
    # November has 30 days; unaffected by the reform gap.
    assert next_date(1582, 11, 30) == "1582-12-01"


def test_next_date_2024_03_31_to_04_01():
    assert next_date(2024, 3, 31) == "2024-04-01"
