import pytest

from sut.next_date import next_date, is_leap_year, days_in_month


# ---------------------------------------------------------------------------
# is_leap_year  —  格列高利 / 儒略置闰规则
# ---------------------------------------------------------------------------

def test_is_leap_year_2024_is_leap():
    assert is_leap_year(2024) is True


def test_is_leap_year_2023_is_common():
    assert is_leap_year(2023) is False


def test_is_leap_year_2000_divisible_by_400_is_leap():
    assert is_leap_year(2000) is True


def test_is_leap_year_1600_divisible_by_400_is_leap():
    assert is_leap_year(1600) is True


def test_is_leap_year_2400_divisible_by_400_is_leap():
    assert is_leap_year(2400) is True


def test_is_leap_year_1900_divisible_by_100_not_400_is_common():
    assert is_leap_year(1900) is False


def test_is_leap_year_1700_divisible_by_100_not_400_is_common():
    assert is_leap_year(1700) is False


def test_is_leap_year_1800_divisible_by_100_not_400_is_common():
    assert is_leap_year(1800) is False


def test_is_leap_year_2100_divisible_by_100_not_400_is_common():
    assert is_leap_year(2100) is False


def test_is_leap_year_1582_first_gregorian_year_is_common():
    # 1582 % 4 != 0, so it is a common year under the Gregorian rule.
    assert is_leap_year(1582) is False


def test_is_leap_year_julian_rule_1500_is_leap():
    # Before 1582, the Julian rule (% 4) applies: 1500 is a leap year.
    assert is_leap_year(1500) is True


def test_is_leap_year_julian_rule_1501_is_common():
    assert is_leap_year(1501) is False


def test_is_leap_year_julian_rule_1580_is_leap():
    # 1580 < 1582, Julian rule: 1580 % 4 == 0 -> leap.
    assert is_leap_year(1580) is True


# ---------------------------------------------------------------------------
# days_in_month
# ---------------------------------------------------------------------------

def test_days_in_month_31_day_months():
    for month in (1, 3, 5, 7, 8, 10, 12):
        assert days_in_month(2023, month) == 31


def test_days_in_month_30_day_months():
    for month in (4, 6, 9, 11):
        assert days_in_month(2023, month) == 30


def test_days_in_month_feb_2024_leap_is_29():
    assert days_in_month(2024, 2) == 29


def test_days_in_month_feb_2023_common_is_28():
    assert days_in_month(2023, 2) == 28


def test_days_in_month_feb_2000_gregorian_leap_is_29():
    assert days_in_month(2000, 2) == 29


def test_days_in_month_feb_1900_common_is_28():
    assert days_in_month(1900, 2) == 28


def test_days_in_month_feb_1582_common_is_28():
    assert days_in_month(1582, 2) == 28


def test_days_in_month_invalid_month_zero_raises():
    with pytest.raises(ValueError):
        days_in_month(2023, 0)


def test_days_in_month_invalid_month_13_raises():
    with pytest.raises(ValueError):
        days_in_month(2023, 13)


def test_days_in_month_invalid_month_negative_raises():
    with pytest.raises(ValueError):
        days_in_month(2023, -1)


# ---------------------------------------------------------------------------
# next_date — 普通月份内推进
# ---------------------------------------------------------------------------

def test_next_date_mid_month_advances_by_one_day():
    assert next_date(2023, 1, 15) == "2023-01-16"


def test_next_date_mid_month_advances_by_one_day_march():
    assert next_date(2023, 3, 9) == "2023-03-10"


def test_next_date_output_is_zero_padded():
    assert next_date(2023, 2, 8) == "2023-02-09"


def test_next_date_returns_string_type():
    result = next_date(2023, 5, 20)
    assert isinstance(result, str)


def test_next_date_mid_month_advances_on_31_day_month():
    assert next_date(2023, 7, 20) == "2023-07-21"


# ---------------------------------------------------------------------------
# next_date — 月末进位规则
# ---------------------------------------------------------------------------

def test_next_date_jan_31_to_feb_1():
    assert next_date(2023, 1, 31) == "2023-02-01"


def test_next_date_mar_31_to_apr_1():
    assert next_date(2023, 3, 31) == "2023-04-01"


def test_next_date_apr_30_to_may_1():
    assert next_date(2023, 4, 30) == "2023-05-01"


def test_next_date_jun_30_to_jul_1():
    assert next_date(2023, 6, 30) == "2023-07-01"


def test_next_date_sep_30_to_oct_1():
    assert next_date(2023, 9, 30) == "2023-10-01"


def test_next_date_nov_30_to_dec_1():
    assert next_date(2023, 11, 30) == "2023-12-01"


def test_next_date_aug_31_to_sep_1():
    assert next_date(2023, 8, 31) == "2023-09-01"


# ---------------------------------------------------------------------------
# next_date — 2 月与闰年规则
# ---------------------------------------------------------------------------

def test_next_date_feb_28_leap_2024_to_feb_29():
    assert next_date(2024, 2, 28) == "2024-02-29"


def test_next_date_feb_29_leap_2024_to_mar_1():
    assert next_date(2024, 2, 29) == "2024-03-01"


def test_next_date_feb_28_common_2023_to_mar_1():
    assert next_date(2023, 2, 28) == "2023-03-01"


def test_next_date_feb_27_common_2023_to_feb_28():
    assert next_date(2023, 2, 27) == "2023-02-28"


def test_next_date_feb_28_century_leap_2000_to_feb_29():
    assert next_date(2000, 2, 28) == "2000-02-29"


def test_next_date_feb_29_century_leap_2000_to_mar_1():
    assert next_date(2000, 2, 29) == "2000-03-01"


def test_next_date_feb_28_century_common_1900_to_mar_1():
    assert next_date(1900, 2, 28) == "1900-03-01"


def test_next_date_feb_29_century_common_1900_is_invalid():
    with pytest.raises(ValueError):
        next_date(1900, 2, 29)


def test_next_date_feb_29_common_2100_is_invalid():
    with pytest.raises(ValueError):
        next_date(2100, 2, 29)


# ---------------------------------------------------------------------------
# next_date — 年末进位
# ---------------------------------------------------------------------------

def test_next_date_dec_31_to_next_year_jan_1():
    assert next_date(2023, 12, 31) == "2024-01-01"


def test_next_date_dec_30_to_dec_31():
    assert next_date(2023, 12, 30) == "2023-12-31"


def test_next_date_dec_31_1582_to_1583_jan_1():
    assert next_date(1582, 12, 31) == "1583-01-01"


# ---------------------------------------------------------------------------
# next_date — 1582 年 10 月改历（跳过 10 天）
# ---------------------------------------------------------------------------

def test_next_date_1582_10_03_to_1582_10_04():
    assert next_date(1582, 10, 3) == "1582-10-04"


def test_next_date_1582_10_04_jumps_to_1582_10_15():
    assert next_date(1582, 10, 4) == "1582-10-15"


def test_next_date_1582_10_15_advances_normally():
    assert next_date(1582, 10, 15) == "1582-10-16"


def test_next_date_1582_10_05_is_nonexistent():
    with pytest.raises(ValueError):
        next_date(1582, 10, 5)


def test_next_date_1582_10_06_is_nonexistent():
    with pytest.raises(ValueError):
        next_date(1582, 10, 6)


def test_next_date_1582_10_10_is_nonexistent():
    with pytest.raises(ValueError):
        next_date(1582, 10, 10)


def test_next_date_1582_10_14_is_nonexistent():
    with pytest.raises(ValueError):
        next_date(1582, 10, 14)


# ---------------------------------------------------------------------------
# next_date — 支持范围上下界
# ---------------------------------------------------------------------------

def test_next_date_lower_bound_1582_01_01():
    assert next_date(1582, 1, 1) == "1582-01-02"


def test_next_date_year_1581_out_of_range():
    with pytest.raises(ValueError):
        next_date(1581, 12, 31)


def test_next_date_year_1500_out_of_range():
    with pytest.raises(ValueError):
        next_date(1500, 6, 15)


def test_next_date_year_5001_out_of_range():
    with pytest.raises(ValueError):
        next_date(5001, 1, 1)


def test_next_date_upper_bound_one_day_before_max():
    assert next_date(5000, 12, 30) == "5000-12-31"


def test_next_date_upper_bound_max_date_raises_value_error():
    # 5000-12-31 之后溢出支持范围，必须抛出 ValueError，而非返回 5001-01-01。
    with pytest.raises(ValueError):
        next_date(5000, 12, 31)


# ---------------------------------------------------------------------------
# next_date — 月份 / 日期越界异常处理
# ---------------------------------------------------------------------------

def test_next_date_month_zero_raises():
    with pytest.raises(ValueError):
        next_date(2023, 0, 15)


def test_next_date_month_13_raises():
    with pytest.raises(ValueError):
        next_date(2023, 13, 1)


def test_next_date_month_negative_raises():
    with pytest.raises(ValueError):
        next_date(2023, -1, 1)


def test_next_date_day_zero_raises():
    with pytest.raises(ValueError):
        next_date(2023, 1, 0)


def test_next_date_day_32_in_january_raises():
    with pytest.raises(ValueError):
        next_date(2023, 1, 32)


def test_next_date_day_31_in_april_raises():
    with pytest.raises(ValueError):
        next_date(2023, 4, 31)


def test_next_date_day_30_in_february_raises():
    with pytest.raises(ValueError):
        next_date(2024, 2, 30)


def test_next_date_feb_29_in_common_year_raises():
    with pytest.raises(ValueError):
        next_date(2023, 2, 29)


def test_next_date_day_negative_raises():
    with pytest.raises(ValueError):
        next_date(2023, 5, -1)


def test_next_date_day_32_in_december_raises():
    with pytest.raises(ValueError):
        next_date(2023, 12, 32)


# ---------------------------------------------------------------------------
# next_date — 类型检查（禁止 bool 与非 int）
# ---------------------------------------------------------------------------

def test_next_date_bool_year_raises_type_error():
    with pytest.raises(TypeError):
        next_date(True, 1, 1)


def test_next_date_bool_month_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, True, 1)


def test_next_date_bool_day_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, 1, False)


def test_next_date_float_year_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023.0, 1, 1)


def test_next_date_float_month_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, 5.0, 1)


def test_next_date_float_day_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, 1, 1.0)


def test_next_date_string_year_raises_type_error():
    with pytest.raises(TypeError):
        next_date("2023", 1, 1)


def test_next_date_string_day_raises_type_error():
    with pytest.raises(TypeError):
        next_date(2023, 1, "1")


def test_next_date_none_year_raises_type_error():
    with pytest.raises(TypeError):
        next_date(None, 1, 1)
