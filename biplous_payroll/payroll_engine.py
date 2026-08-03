from __future__ import annotations

from calendar import monthrange
from datetime import date
from decimal import Decimal

import frappe
from frappe.utils import cint, flt, getdate

from biplous_payroll.attendance import collect_attendance_metrics
from biplous_payroll.commission import total_due_commissions
from biplous_payroll.loan import total_due_loans
from biplous_payroll.rules import (
    COMPANY_HOURS_PER_DAY,
    COMPANY_WORKING_DAYS,
    allowance_workdays,
    annual_leave_amount,
    daily_allowance,
    direct_mid_month_pay,
    late_arrival_deduction,
    mid_month_report_amounts,
    overtime_pay,
    paid_leave_amount,
    payable_overtime_minutes,
)
from biplous_payroll.taxes import (
    annual_lst,
    calculate_paye,
    decimal_value,
    hours_from_minutes,
    money,
    nssf_contributions,
)


EARNING_COMPONENTS = {
    "basic": "Basic Salary",
    "normal_overtime": "Normal Overtime",
    "weekend_overtime": "Weekend Overtime",
    "holiday_overtime": "Holiday Overtime",
    "food_allowance": "Food Allowance",
    "transport_allowance": "Transport Allowance",
    "sick_leave_pay": "Sick Leave Pay",
    "annual_leave_pay": "Annual Leave Pay",
    "official_business_leave_pay": "Official Business Leave Pay",
    "compassionate_leave_pay": "Compassionate Leave Pay",
    "maternity_leave_pay": "Maternity Leave Pay",
    "casual_leave_pay": "Casual Leave Pay",
    "commission": "Commission",
    "special_transport": "Special Transport",
    "payment_in_lieu": "Payment in Lieu",
}

DEDUCTION_COMPONENTS = {
    "absent_leave_deduction": "Absent and Leave Day Deduction",
    "late_deduction": "Late Arrival Deduction",
    "early_departure_deduction": "Early Departure Deduction",
    "nssf_employee": "NSSF Employee Contribution",
    "paye": "PAYE",
    "lst": "Local Service Tax",
    "loan_deduction": "Loan Deduction",
    "mid_month_payment": "Mid-Month Salary Advance",
    "allowance_already_paid": "Allowance Already Paid",
}


def calculate_employee_payroll(
    employee: str,
    start_date,
    end_date,
    basic_salary,
    adjustment_override=None,
    salary_slip=None,
) -> dict:
    settings = frappe.get_cached_doc("Biplous Payroll Settings")
    if not settings.enabled:
        return {}

    start_date = getdate(start_date)
    end_date = getdate(end_date)
    employee_doc = frappe.get_cached_doc("Employee", employee)
    basic = max(decimal_value(basic_salary), Decimal("0"))
    working_days = COMPANY_WORKING_DAYS
    hours_per_day = COMPANY_HOURS_PER_DAY
    day_rate = basic / decimal_value(working_days)
    metrics = collect_attendance_metrics(
        employee,
        start_date,
        end_date,
        settings,
        # Keep Salary Slips and payroll previews consistent with the
        # Biplous Daily Attendance Report. BioTime punches can remain
        # excluded/unmapped in HRMS even when the stored IN/OUT pair is valid.
        include_skipped_checkins=True,
    )
    adjustment = (
        adjustment_override
        if adjustment_override is not None
        else get_monthly_adjustment(employee, end_date)
    )
    approved_workdays = _adjustment_value(
        adjustment,
        "approved_workdays",
    )
    payable_allowance_workdays = allowance_workdays(
        metrics["physical_workdays"],
        approved_workdays,
    )
    calculated_normal_minutes = metrics["normal_overtime_minutes"]
    calculated_weekend_minutes = metrics["weekend_overtime_minutes"]
    calculated_holiday_minutes = metrics["holiday_overtime_minutes"]
    overtime_eligible = bool(
        cint(getattr(employee_doc, "custom_overtime_eligible", 1))
    )
    approved_normal_minutes = (
        int(adjustment.approved_normal_overtime_minutes)
        if adjustment
        else calculated_normal_minutes
    )
    approved_weekend_minutes = (
        int(adjustment.approved_weekend_overtime_minutes)
        if adjustment
        else calculated_weekend_minutes
    )
    approved_holiday_minutes = (
        int(adjustment.approved_holiday_overtime_minutes)
        if adjustment
        else calculated_holiday_minutes
    )
    payable_normal_minutes = payable_overtime_minutes(
        overtime_eligible,
        approved_normal_minutes,
    )
    payable_weekend_minutes = payable_overtime_minutes(
        overtime_eligible,
        approved_weekend_minutes,
    )
    payable_holiday_minutes = payable_overtime_minutes(
        overtime_eligible,
        approved_holiday_minutes,
    )

    normal_hours = hours_from_minutes(payable_normal_minutes)
    weekend_hours = hours_from_minutes(payable_weekend_minutes)
    holiday_hours = hours_from_minutes(payable_holiday_minutes)
    total_overtime_hours = normal_hours + weekend_hours + holiday_hours
    total_worked_hours = hours_from_minutes(metrics["total_worked_minutes"])
    late_hours = hours_from_minutes(metrics["late_minutes"])
    early_hours = hours_from_minutes(metrics["early_departure_minutes"])

    leave_days = {
        key: decimal_value(metrics[key])
        for key in (
            "sick_leave_days",
            "annual_leave_days",
            "official_business_leave_days",
            "compassionate_leave_days",
            "maternity_leave_days",
            "casual_leave_days",
        )
    }
    # The supplied workbook deducts absent days, while approved paid leave
    # is added through its own earning component.
    non_work_days = decimal_value(metrics["absent_days"])

    earnings = {
        "basic": money(basic),
        "normal_overtime": overtime_pay(
            basic,
            payable_normal_minutes,
            settings.normal_overtime_multiplier,
            working_days,
            hours_per_day,
        ),
        "weekend_overtime": overtime_pay(
            basic,
            payable_weekend_minutes,
            settings.weekend_overtime_multiplier,
            working_days,
            hours_per_day,
        ),
        "holiday_overtime": overtime_pay(
            basic,
            payable_holiday_minutes,
            settings.holiday_overtime_multiplier,
            working_days,
            hours_per_day,
        ),
        "food_allowance": daily_allowance(
            employee_doc.custom_food_allowance_per_workday,
            payable_allowance_workdays,
        ),
        "transport_allowance": daily_allowance(
            employee_doc.custom_transport_allowance_per_workday,
            payable_allowance_workdays,
        ),
        "sick_leave_pay": paid_leave_amount(
            basic, leave_days["sick_leave_days"], working_days
        ),
        "annual_leave_pay": annual_leave_amount(
            basic,
            leave_days["annual_leave_days"],
            settings.annual_leave_transport_amount,
            settings.annual_leave_transport_divisor,
            working_days,
        ),
        "official_business_leave_pay": paid_leave_amount(
            basic, leave_days["official_business_leave_days"], working_days
        ),
        "compassionate_leave_pay": paid_leave_amount(
            basic, leave_days["compassionate_leave_days"], working_days
        ),
        "maternity_leave_pay": paid_leave_amount(
            basic, leave_days["maternity_leave_days"], working_days
        ),
        "casual_leave_pay": paid_leave_amount(
            basic, leave_days["casual_leave_days"], working_days
        ),
        "commission": money(
            flt(adjustment.commission if adjustment else 0)
            + total_due_commissions(
                employee,
                start_date,
                end_date,
                salary_slip,
            )
        ),
        "special_transport": money(
            adjustment.special_transport if adjustment else 0
        ),
        "payment_in_lieu": money(
            day_rate
            * decimal_value(
                adjustment.payment_in_lieu_days if adjustment else 0
            )
        ),
    }

    attendance_deductions = {
        "absent_leave_deduction": money(day_rate * non_work_days),
        "late_deduction": late_arrival_deduction(
            basic, metrics["late_minutes"]
        ),
        # The manual payroll does not deduct early departure.
        "early_departure_deduction": Decimal("0"),
    }
    gross_earnings = sum(earnings.values(), Decimal("0"))
    attendance_deduction_total = sum(
        attendance_deductions.values(),
        Decimal("0"),
    )
    statutory_gross = max(
        gross_earnings - attendance_deduction_total,
        Decimal("0"),
    )

    lst = Decimal("0")
    if (
        employee_doc.custom_lst_applicable
        and end_date.month == int(settings.lst_month or 9)
        and not _lst_already_deducted(employee, end_date.year)
    ):
        lst = annual_lst(statutory_gross)

    nssf_employee = Decimal("0")
    nssf_employer = Decimal("0")
    if employee_doc.custom_nssf_applicable:
        nssf = nssf_contributions(
            statutory_gross,
            settings.nssf_employee_rate,
            settings.nssf_employer_rate,
        )
        nssf_employee = nssf["employee"]
        nssf_employer = nssf["employer"]

    paye_chargeable_income = max(statutory_gross - lst, Decimal("0"))
    paye = calculate_paye(
        paye_chargeable_income,
        employee_doc.custom_tax_residency or "Resident",
    )
    deductions = {
        **attendance_deductions,
        "nssf_employee": nssf_employee,
        "paye": paye,
        "lst": lst,
        "loan_deduction": money(
            total_due_loans(employee, start_date, end_date)
        ),
        "mid_month_payment": money(
            get_mid_month_payment(
                employee,
                start_date,
                end_date,
                basic,
                settings,
                employee_doc,
            )
        ),
        "allowance_already_paid": money(
            adjustment.allowance_already_paid if adjustment else 0
        ),
    }

    total_deductions = sum(deductions.values(), Decimal("0"))
    return {
        "earnings": {key: float(value) for key, value in earnings.items()},
        "deductions": {
            key: float(value)
            for key, value in deductions.items()
        },
        "metrics": {
            **metrics,
            "normal_overtime_hours": float(normal_hours),
            "weekend_overtime_hours": float(weekend_hours),
            "holiday_overtime_hours": float(holiday_hours),
            "total_overtime_hours": float(total_overtime_hours),
            "calculated_normal_overtime_minutes": calculated_normal_minutes,
            "calculated_weekend_overtime_minutes": calculated_weekend_minutes,
            "calculated_holiday_overtime_minutes": calculated_holiday_minutes,
            "overtime_eligible": overtime_eligible,
            "approved_normal_overtime_minutes": payable_normal_minutes,
            "approved_weekend_overtime_minutes": payable_weekend_minutes,
            "approved_holiday_overtime_minutes": payable_holiday_minutes,
            "total_worked_hours": float(total_worked_hours),
            "late_hours": float(late_hours),
            "early_departure_hours": float(early_hours),
            "statutory_gross": float(money(statutory_gross)),
            "paye_chargeable_income": float(money(paye_chargeable_income)),
            "nssf_employer": float(nssf_employer),
            "approved_workdays": float(payable_allowance_workdays),
        },
        "gross_earnings": float(money(gross_earnings)),
        "total_deductions": float(money(total_deductions)),
        "net_pay": float(money(gross_earnings - total_deductions)),
    }


def get_monthly_adjustment(employee: str, end_date):
    end_date = getdate(end_date)
    month_start = date(end_date.year, end_date.month, 1)
    month_end = date(
        end_date.year,
        end_date.month,
        monthrange(end_date.year, end_date.month)[1],
    )
    rows = frappe.db.sql(
        """
        SELECT
            row.approved_workdays,
            row.approved_normal_overtime_minutes,
            row.approved_weekend_overtime_minutes,
            row.approved_holiday_overtime_minutes,
            row.allowance_already_paid,
            row.commission,
            row.special_transport,
            row.payment_in_lieu_days
        FROM `tabBiplous Monthly Payroll Adjustment Employee` row
        INNER JOIN `tabBiplous Monthly Payroll Adjustment` parent
          ON parent.name = row.parent
        WHERE parent.docstatus = 1
          AND row.employee = %s
          AND parent.payroll_month BETWEEN %s AND %s
        ORDER BY parent.modified DESC
        LIMIT 1
        """,
        (employee, month_start, month_end),
        as_dict=True,
    )
    return rows[0] if rows else None


def _adjustment_value(adjustment, fieldname):
    if adjustment is None:
        return None
    if hasattr(adjustment, "get"):
        return adjustment.get(fieldname)
    return getattr(adjustment, fieldname, None)


def get_mid_month_payment(
    employee: str,
    start_date,
    end_date,
    basic_salary=None,
    settings=None,
    employee_doc=None,
) -> float:
    start_date = getdate(start_date)
    end_date = getdate(end_date)
    settings = settings or frappe.get_cached_doc("Biplous Payroll Settings")
    if not settings.enable_mid_month_payroll:
        return 0

    month_start = date(end_date.year, end_date.month, 1)
    month_end = date(
        end_date.year,
        end_date.month,
        monthrange(end_date.year, end_date.month)[1],
    )
    rows = frappe.db.sql(
        """
        SELECT COUNT(row.name), COALESCE(SUM(row.approved_amount), 0)
        FROM `tabBiplous Mid Month Payroll Employee` row
        INNER JOIN `tabBiplous Mid Month Payroll` parent
          ON parent.name = row.parent
        WHERE parent.docstatus = 1
          AND row.employee = %s
          AND row.paid = 1
          AND parent.payroll_month BETWEEN %s AND %s
        """,
        (employee, month_start, month_end),
    )
    if rows and rows[0][0]:
        return flt(rows[0][1])
    # Never deduct an unpaid suggestion. Only an approved amount from a
    # submitted advance batch is a real month-end deduction.
    return 0


def calculate_mid_month_payroll(
    employee,
    start_date,
    end_date,
    basic_salary,
    settings=None,
    employee_doc=None,
) -> dict:
    """Calculate mid-month audit columns and the direct advance suggestion."""
    settings = settings or frappe.get_cached_doc(
        "Biplous Payroll Settings"
    )
    employee_doc = employee_doc or frappe.get_cached_doc(
        "Employee", employee
    )
    basic = decimal_value(basic_salary)
    working_days = COMPANY_WORKING_DAYS
    hours_per_day = COMPANY_HOURS_PER_DAY
    metrics = collect_attendance_metrics(
        employee,
        start_date,
        end_date,
        settings,
        include_skipped_checkins=True,
    )
    overtime_eligible = bool(
        cint(getattr(employee_doc, "custom_overtime_eligible", 1))
    )

    normal_ot = overtime_pay(
        basic,
        payable_overtime_minutes(
            overtime_eligible,
            metrics["normal_overtime_minutes"],
        ),
        settings.normal_overtime_multiplier,
        working_days,
        hours_per_day,
    )
    weekend_ot = overtime_pay(
        basic,
        payable_overtime_minutes(
            overtime_eligible,
            metrics["weekend_overtime_minutes"],
        ),
        settings.weekend_overtime_multiplier,
        working_days,
        hours_per_day,
    )
    holiday_ot = overtime_pay(
        basic,
        payable_overtime_minutes(
            overtime_eligible,
            metrics["holiday_overtime_minutes"],
        ),
        settings.holiday_overtime_multiplier,
        working_days,
        hours_per_day,
    )
    food = daily_allowance(
        employee_doc.custom_food_allowance_per_workday,
        metrics["physical_workdays"],
    )
    transport = daily_allowance(
        employee_doc.custom_transport_allowance_per_workday,
        metrics["physical_workdays"],
    )
    leave_days = {
        key: decimal_value(metrics[key])
        for key in (
            "sick_leave_days",
            "annual_leave_days",
            "official_business_leave_days",
            "compassionate_leave_days",
            "maternity_leave_days",
            "casual_leave_days",
        )
    }
    leave_pay = (
        paid_leave_amount(
            basic, leave_days["sick_leave_days"], working_days
        )
        + annual_leave_amount(
            basic,
            leave_days["annual_leave_days"],
            settings.annual_leave_transport_amount,
            settings.annual_leave_transport_divisor,
            working_days,
        )
        + paid_leave_amount(
            basic,
            leave_days["official_business_leave_days"],
            working_days,
        )
        + paid_leave_amount(
            basic,
            leave_days["compassionate_leave_days"],
            working_days,
        )
        + paid_leave_amount(
            basic,
            leave_days["maternity_leave_days"],
            working_days,
        )
        + paid_leave_amount(
            basic,
            leave_days["casual_leave_days"],
            working_days,
        )
    )
    absent_deduction = money(
        basic
        / decimal_value(working_days)
        * decimal_value(metrics["absent_days"])
    )
    late_deduction = late_arrival_deduction(
        basic,
        metrics["late_minutes"],
    )
    total_month_pay = money(
        basic
        + normal_ot
        + weekend_ot
        + holiday_ot
        + food
        + transport
        + leave_pay
        - absent_deduction
        - late_deduction
    )
    amounts = direct_mid_month_pay(
        basic,
        employee_doc.custom_food_allowance_per_workday,
        employee_doc.custom_transport_allowance_per_workday,
        settings.mid_month_percentage,
        getattr(settings, "mid_month_allowance_days", 24) or 24,
    )
    report_amounts = mid_month_report_amounts(
        total_month_pay,
        normal_ot + weekend_ot + holiday_ot,
        leave_pay,
        absent_deduction + late_deduction,
        amounts,
    )
    return {
        "metrics": metrics,
        "overtime_eligible": overtime_eligible,
        "basic_salary": float(money(basic)),
        "food_allowance_per_day": float(
            money(employee_doc.custom_food_allowance_per_workday)
        ),
        "transport_allowance_per_day": float(
            money(employee_doc.custom_transport_allowance_per_workday)
        ),
        "food_allowance": float(food),
        "transport_allowance": float(transport),
        **{
            key: float(value)
            for key, value in report_amounts.items()
        },
    }


def _lst_already_deducted(employee: str, year: int) -> bool:
    return bool(
        frappe.db.sql(
            """
            SELECT slip.name
            FROM `tabSalary Slip` slip
            INNER JOIN `tabSalary Detail` detail
              ON detail.parent = slip.name
             AND detail.parenttype = 'Salary Slip'
            WHERE slip.employee = %s
              AND slip.docstatus = 1
              AND YEAR(slip.end_date) = %s
              AND detail.salary_component = 'Local Service Tax'
              AND detail.amount > 0
            LIMIT 1
            """,
            (employee, year),
        )
    )
