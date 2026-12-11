"""
next_date.py
格列高利历法下的下一天计算模块。
"""


def is_leap_year(year: int) -> bool:
    """判断年份是否为闰年。"""
    if year < 1582:
        return year % 4 == 0
    return year % 4 == 0 and year % 100 != 0


def days_in_month(year: int, month: int) -> int:
    """返回指定年月对应的天数。"""
    if month in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if month in (4, 6, 9, 11):
        return 30
    if month == 2:
        return 29 if is_leap_year(year) else 28
    raise ValueError(f"Invalid month: {month}")


def next_date(year: int, month: int, day: int) -> str:
    """
    计算给定公历日期 (year, month, day) 的下一天，返回 'YYYY-MM-DD' 格式字符串。
    合法输入范围：1582-01-01 至 5000-12-31。
    """
    if isinstance(year, bool) or isinstance(month, bool) or isinstance(day, bool):
        raise TypeError("year, month, day must be integers, not bool.")
    if not (isinstance(year, int) and isinstance(month, int) and isinstance(day, int)):
        raise TypeError("year, month, day must be integers.")

    if year < 1582 or year > 5000:
        raise ValueError(f"Year {year} out of supported range [1582, 5000].")
    if month < 1 or month > 12:
        raise ValueError(f"Month {month} out of range [1, 12].")

    max_day = days_in_month(year, month)
    if day < 1 or day > max_day:
        raise ValueError(f"Day {day} out of range [1, {max_day}] for {year:04d}-{month:02d}.")

    if year == 1582 and month == 10 and day == 4:
        return "1582-10-15"

    if day < max_day:
        return f"{year:04d}-{month:02d}-{day + 1:02d}"
    if month < 12:
        return f"{year:04d}-{month + 1:02d}-01"

    return f"{year + 1:04d}-01-01"
