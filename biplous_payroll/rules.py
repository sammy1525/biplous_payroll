from __future__ import annotations

from decimal import Decimal

from biplous_payroll.taxes import decimal_value, hours_from_minutes, money


COMPANY_WORKING_DAYS = Decimal("26")
COMPANY_HOURS_PER_DAY = Decimal("8")


def day_rate(basic_salary, working_days=COMPANY_WORKING_DAYS) -> Decimal:
    return decimal_value(basic_salary) / decimal_value(working_days)


def hour_rate(
    basic_salary,
    working_days=COMPANY_WORKING_DAYS,
    hours_per_day=COMPANY_HOURS_PER_DAY,
) -> Decimal:
    return day_rate(basic_salary, working_days) / decimal_value(hours_per_day)


def overtime_pay(
    basic_salary,
    overtime_minutes,
    multiplier,
    working_days=COMPANY_WORKING_DAYS,
    hours_per_day=COMPANY_HOURS_PER_DAY,
) -> Decimal:
    return money(
        hour_rate(basic_salary, working_days, hours_per_day)
        * hours_from_minutes(overtime_minutes)
        * decimal_value(multiplier)
    )


def payable_overtime_minutes(is_eligible, overtime_minutes) -> int:
    """Return payable minutes while preserving calculated time for reports."""
    if not is_eligible:
        return 0
    return max(int(overtime_minutes or 0), 0)


def time_deduction(
    basic_salary,
    minutes,
    working_days=COMPANY_WORKING_DAYS,
    hours_per_day=COMPANY_HOURS_PER_DAY,
) -> Decimal:
    return money(
        hour_rate(basic_salary, working_days, hours_per_day)
        * hours_from_minutes(minutes)
    )


def late_arrival_deduction(basic_salary, late_minutes) -> Decimal:
    """Deduct lateness using the fixed company formula: basic / 26 / 8 / 60."""
    return money(
        decimal_value(basic_salary)
        / COMPANY_WORKING_DAYS
        / COMPANY_HOURS_PER_DAY
        / Decimal("60")
        * decimal_value(late_minutes)
    )


def daily_allowance(rate, physical_workdays) -> Decimal:
    return money(decimal_value(rate) * decimal_value(physical_workdays))


def allowance_workdays(calculated_workdays, approved_workdays=None) -> Decimal:
    """Use HR-approved allowance days when supplied, including an explicit 0."""
    workdays = (
        calculated_workdays
        if approved_workdays is None
        else approved_workdays
    )
    return max(decimal_value(workdays), Decimal("0"))


def worked_duration_minutes(first_punch, last_punch) -> int:
    return max(
        int((last_punch - first_punch).total_seconds() // 60),
        0,
    )


def paid_leave_amount(
    basic_salary,
    approved_days,
    working_days=COMPANY_WORKING_DAYS,
) -> Decimal:
    return money(day_rate(basic_salary, working_days) * decimal_value(approved_days))


def annual_leave_amount(
    basic_salary,
    approved_days,
    transport_amount=50_000,
    transport_divisor=21,
    working_days=COMPANY_WORKING_DAYS,
) -> Decimal:
    days = decimal_value(approved_days)
    return money(
        day_rate(basic_salary, working_days) * days
        + decimal_value(transport_amount)
        / decimal_value(transport_divisor)
        * days
    )


def mid_month_basic(basic_salary, percentage=40) -> Decimal:
    return money(
        decimal_value(basic_salary) * decimal_value(percentage) / Decimal("100")
    )


def direct_mid_month_pay(
    basic_salary,
    food_allowance_per_day,
    transport_allowance_per_day,
    percentage=40,
    allowance_days=24,
) -> dict:
    """Calculate the simple mid-month salary advance.

    Formula:
        total money = basic salary
            + (allowance days × daily food)
            + (allowance days × daily transport)
        advance = percentage of total money
            - ((food allowance + transport allowance) ÷ 2)

    Attendance, overtime, leave and deductions remain report-only and do not
    change this suggested advance.
    """
    food_allowance = money(
        decimal_value(food_allowance_per_day)
        * decimal_value(allowance_days)
    )
    transport_allowance = money(
        decimal_value(transport_allowance_per_day)
        * decimal_value(allowance_days)
    )
    total_money = money(
        decimal_value(basic_salary)
        + food_allowance
        + transport_allowance
    )
    mid_amount = money(
        total_money
        * decimal_value(percentage)
        / Decimal("100")
    )
    allowance_holdback = money(
        (food_allowance + transport_allowance) / Decimal("2")
    )
    return {
        "mid_formula_total_money": total_money,
        "mid_month_40": mid_amount,
        "allowance_days": decimal_value(allowance_days),
        "mid_month_food_allowance": food_allowance,
        "mid_month_transport_allowance": transport_allowance,
        "allowance_holdback": allowance_holdback,
        "actual_mid_month_pay": money(
            mid_amount - allowance_holdback
        ),
    }


def mid_month_report_amounts(
    total_month_pay,
    overtime_pay_amount,
    leave_pay,
    absent_late_deduction,
    advance_amounts,
) -> dict:
    """Build the complete amount payload required by generated report rows."""
    return {
        "total_month_pay": money(total_month_pay),
        "overtime_pay": money(overtime_pay_amount),
        "leave_pay": money(leave_pay),
        "absent_late_deduction": money(absent_late_deduction),
        **advance_amounts,
    }


def excel_mid_month_pay(
    total_month_pay,
    transport_allowance,
    food_allowance,
    percentage=40,
    loan=0,
    nssf=0,
    paye=0,
) -> dict:
    """Reproduce the supplied Excel mid-month payment columns."""
    total = money(total_month_pay)
    mid_amount = money(
        total * decimal_value(percentage) / Decimal("100")
    )
    holdback = money(
        (
            decimal_value(transport_allowance)
            + decimal_value(food_allowance)
        )
        / Decimal("2")
    )
    actual = money(
        mid_amount
        - holdback
        - decimal_value(loan)
        - decimal_value(nssf)
        - decimal_value(paye)
    )
    return {
        "total_month_pay": total,
        "mid_month_40": mid_amount,
        "allowance_holdback": holdback,
        "actual_mid_month_pay": actual,
    }


def count_payroll_absence(
    attendance_status,
    has_physical_punch=False,
    is_sunday=False,
    is_holiday=False,
) -> bool:
    """Ignore false Auto Attendance absences contradicted by punch/roster data."""
    return bool(
        attendance_status == "Absent"
        and not has_physical_punch
        and not is_sunday
        and not is_holiday
    )
