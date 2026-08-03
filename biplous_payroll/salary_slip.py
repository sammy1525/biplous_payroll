from __future__ import annotations

import json

import frappe
from frappe.utils import flt

from biplous_payroll.payroll_engine import (
    DEDUCTION_COMPONENTS,
    EARNING_COMPONENTS,
    calculate_employee_payroll,
)


def apply_biplous_payroll(doc, method=None):
    if not doc.employee or not doc.start_date or not doc.end_date:
        return
    settings = frappe.get_cached_doc("Biplous Payroll Settings")
    if (
        not settings.enabled
        or not settings.company
        or not settings.salary_structure
        or doc.company != settings.company
        or doc.salary_structure != settings.salary_structure
    ):
        return
    basic = _basic_salary(doc)
    if basic <= 0:
        return

    result = calculate_employee_payroll(
        doc.employee,
        doc.start_date,
        doc.end_date,
        basic,
        salary_slip=doc.name,
    )
    if not result:
        return

    for key, component in EARNING_COMPONENTS.items():
        _upsert_component(doc, "earnings", component, result["earnings"][key])
    for key, component in DEDUCTION_COMPONENTS.items():
        _upsert_component(
            doc,
            "deductions",
            component,
            result["deductions"][key],
        )

    doc.custom_biplous_payroll_calculated = 1
    doc.custom_biplous_physical_workdays = result["metrics"][
        "physical_workdays"
    ]
    doc.custom_biplous_total_worked_hours = result["metrics"][
        "total_worked_hours"
    ]
    doc.custom_biplous_period_first_punch = result["metrics"].get(
        "period_first_punch"
    )
    doc.custom_biplous_period_last_punch = result["metrics"].get(
        "period_last_punch"
    )
    doc.custom_biplous_late_minutes = result["metrics"].get(
        "late_minutes", 0
    )
    doc.custom_biplous_incomplete_punch_days = result["metrics"].get(
        "incomplete_log_days", 0
    )
    doc.custom_biplous_normal_overtime_hours = result["metrics"][
        "normal_overtime_hours"
    ]
    doc.custom_biplous_weekend_overtime_hours = result["metrics"][
        "weekend_overtime_hours"
    ]
    doc.custom_biplous_holiday_overtime_hours = result["metrics"][
        "holiday_overtime_hours"
    ]
    doc.custom_biplous_total_overtime_hours = result["metrics"][
        "total_overtime_hours"
    ]
    calculated_overtime_minutes = sum(
        result["metrics"].get(fieldname, 0)
        for fieldname in (
            "calculated_normal_overtime_minutes",
            "calculated_weekend_overtime_minutes",
            "calculated_holiday_overtime_minutes",
        )
    )
    doc.custom_biplous_calculated_overtime_hours = (
        calculated_overtime_minutes / 60
    )
    mid_month_payment = result["deductions"]["mid_month_payment"]
    doc.custom_biplous_mid_month_payment = mid_month_payment
    doc.custom_biplous_total_month_pay = result["metrics"][
        "statutory_gross"
    ]
    doc.custom_biplous_commission = result["earnings"]["commission"]
    doc.custom_biplous_special_transport = result["earnings"][
        "special_transport"
    ]
    doc.custom_biplous_payment_in_lieu = result["earnings"][
        "payment_in_lieu"
    ]
    doc.custom_biplous_allowance_already_paid = result["deductions"][
        "allowance_already_paid"
    ]
    doc.custom_biplous_payroll_metrics = json.dumps(
        result["metrics"],
        sort_keys=True,
    )


def _basic_salary(doc) -> float:
    for row in doc.get("earnings") or []:
        if row.salary_component == "Basic Salary":
            return flt(row.amount or row.default_amount)
    return flt(getattr(doc, "base", 0))


def _upsert_component(doc, table: str, component: str, amount):
    rows = doc.get(table) or []
    row = next(
        (item for item in rows if item.salary_component == component),
        None,
    )
    if not row:
        row = doc.append(table, {"salary_component": component})
    row.amount = flt(amount)
    if row.meta.has_field("default_amount"):
        row.default_amount = flt(amount)
    if row.meta.has_field("amount_based_on_formula"):
        row.amount_based_on_formula = 0
