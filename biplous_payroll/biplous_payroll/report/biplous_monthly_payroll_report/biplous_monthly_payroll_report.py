import json

import frappe
from frappe import _
from frappe.utils import getdate


COMPONENT_FIELDS = {
    "Basic Salary": "basic_salary",
    "Food Allowance": "food_allowance",
    "Transport Allowance": "transport_allowance",
    "Normal Overtime": "normal_overtime",
    "Weekend Overtime": "weekend_overtime",
    "Holiday Overtime": "holiday_overtime",
    "Sick Leave Pay": "leave_pay",
    "Annual Leave Pay": "leave_pay",
    "Official Business Leave Pay": "leave_pay",
    "Compassionate Leave Pay": "leave_pay",
    "Maternity Leave Pay": "leave_pay",
    "Casual Leave Pay": "leave_pay",
    "Commission": "commission",
    "Special Transport": "special_transport",
    "Payment in Lieu": "payment_in_lieu",
    "Absent and Leave Day Deduction": "absent_leave_deduction",
    "Late Arrival Deduction": "late_deduction",
    "Early Departure Deduction": "early_departure_deduction",
    "NSSF Employee Contribution": "nssf",
    "PAYE": "paye",
    "Local Service Tax": "lst",
    "Loan Deduction": "loan",
    "Salary Advance": "advance",
    "Mid-Month Payment": "mid_month",
    "Mid-Month Salary Advance": "mid_month",
    "Allowance Already Paid": "allowance_already_paid",
}


def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = [
        {"label": _("Salary Slip"), "fieldname": "salary_slip", "fieldtype": "Link", "options": "Salary Slip", "width": 150},
        {"label": _("Employee"), "fieldname": "employee", "fieldtype": "Link", "options": "Employee", "width": 120},
        {"label": _("Employee Name"), "fieldname": "employee_name", "fieldtype": "Data", "width": 200},
        {"label": _("Physical Days"), "fieldname": "physical_workdays", "fieldtype": "Float", "precision": 2, "width": 95},
        {"label": _("Worked Hours"), "fieldname": "total_worked_hours", "fieldtype": "Float", "precision": 2, "width": 105},
        {"label": _("First Punch"), "fieldname": "first_punch", "fieldtype": "Datetime", "width": 145},
        {"label": _("Last Punch"), "fieldname": "last_punch", "fieldtype": "Datetime", "width": 145},
        {"label": _("Late Minutes"), "fieldname": "late_minutes", "fieldtype": "Int", "width": 95},
        {"label": _("Incomplete Days"), "fieldname": "incomplete_punch_days", "fieldtype": "Int", "width": 110},
        {"label": _("Normal OT Hours"), "fieldname": "normal_overtime_hours", "fieldtype": "Float", "precision": 2, "width": 115},
        {"label": _("Weekend OT Hours"), "fieldname": "weekend_overtime_hours", "fieldtype": "Float", "precision": 2, "width": 125},
        {"label": _("Holiday OT Hours"), "fieldname": "holiday_overtime_hours", "fieldtype": "Float", "precision": 2, "width": 120},
        {"label": _("Approved OT Hours"), "fieldname": "total_overtime_hours", "fieldtype": "Float", "precision": 2, "width": 125},
        {"label": _("Calculated OT Hours"), "fieldname": "calculated_overtime_hours", "fieldtype": "Float", "precision": 2, "width": 135},
        {"label": _("Basic"), "fieldname": "basic_salary", "fieldtype": "Currency", "width": 100},
        {"label": _("Food"), "fieldname": "food_allowance", "fieldtype": "Currency", "width": 90},
        {"label": _("Transport"), "fieldname": "transport_allowance", "fieldtype": "Currency", "width": 100},
        {"label": _("Normal OT"), "fieldname": "normal_overtime", "fieldtype": "Currency", "width": 100},
        {"label": _("Weekend OT"), "fieldname": "weekend_overtime", "fieldtype": "Currency", "width": 105},
        {"label": _("Holiday OT"), "fieldname": "holiday_overtime", "fieldtype": "Currency", "width": 100},
        {"label": _("Leave Pay"), "fieldname": "leave_pay", "fieldtype": "Currency", "width": 100},
        {"label": _("Commission"), "fieldname": "commission", "fieldtype": "Currency", "width": 100},
        {"label": _("Special Transport"), "fieldname": "special_transport", "fieldtype": "Currency", "width": 120},
        {"label": _("Payment in Lieu"), "fieldname": "payment_in_lieu", "fieldtype": "Currency", "width": 115},
        {"label": _("Gross"), "fieldname": "gross_pay", "fieldtype": "Currency", "width": 105},
        {"label": _("Absent/Leave Deduction"), "fieldname": "absent_leave_deduction", "fieldtype": "Currency", "width": 150},
        {"label": _("Late Deduction"), "fieldname": "late_deduction", "fieldtype": "Currency", "width": 110},
        {"label": _("Early Deduction"), "fieldname": "early_departure_deduction", "fieldtype": "Currency", "width": 110},
        {"label": _("NSSF"), "fieldname": "nssf", "fieldtype": "Currency", "width": 90},
        {"label": _("Employer NSSF"), "fieldname": "employer_nssf", "fieldtype": "Currency", "width": 110},
        {"label": _("PAYE"), "fieldname": "paye", "fieldtype": "Currency", "width": 90},
        {"label": _("LST"), "fieldname": "lst", "fieldtype": "Currency", "width": 80},
        {"label": _("Loan"), "fieldname": "loan", "fieldtype": "Currency", "width": 90},
        {"label": _("Advance"), "fieldname": "advance", "fieldtype": "Currency", "width": 90},
        {"label": _("Mid-Month Advance"), "fieldname": "mid_month", "fieldtype": "Currency", "width": 130},
        {"label": _("Allowance Already Paid"), "fieldname": "allowance_already_paid", "fieldtype": "Currency", "width": 145},
        {"label": _("End-Month Pay"), "fieldname": "net_pay", "fieldtype": "Currency", "width": 130},
        {"label": _("Gross Before Statutory/Paid Deductions"), "fieldname": "total_month_pay", "fieldtype": "Currency", "width": 210},
    ]

    conditions = ["docstatus = 1", "custom_biplous_payroll_calculated = 1"]
    values = {}
    if filters.get("company"):
        conditions.append("company = %(company)s")
        values["company"] = filters.company
    if filters.get("payroll_month"):
        month = getdate(filters.payroll_month)
        conditions.append("YEAR(end_date) = %(year)s AND MONTH(end_date) = %(month)s")
        values.update({"year": month.year, "month": month.month})

    slips = frappe.db.sql(
        f"""
        SELECT
            name AS salary_slip,
            employee,
            employee_name,
            gross_pay,
            net_pay,
            custom_biplous_payroll_metrics
        FROM `tabSalary Slip`
        WHERE {' AND '.join(conditions)}
        ORDER BY employee_name
        """,
        values,
        as_dict=True,
    )
    if not slips:
        return columns, []

    details = frappe.get_all(
        "Salary Detail",
        filters={
            "parent": ["in", [row.salary_slip for row in slips]],
            "parenttype": "Salary Slip",
            "salary_component": ["in", list(COMPONENT_FIELDS)],
        },
        fields=["parent", "salary_component", "amount"],
        limit_page_length=0,
    )
    by_slip = {}
    for detail in details:
        fieldname = COMPONENT_FIELDS[detail.salary_component]
        values_for_slip = by_slip.setdefault(detail.parent, {})
        values_for_slip[fieldname] = (
            values_for_slip.get(fieldname, 0) + (detail.amount or 0)
        )

    for row in slips:
        row.update(by_slip.get(row.salary_slip, {}))
        for fieldname in COMPONENT_FIELDS.values():
            row.setdefault(fieldname, 0)
        try:
            metrics = json.loads(row.custom_biplous_payroll_metrics or "{}")
        except (TypeError, ValueError):
            metrics = {}
        row.physical_workdays = metrics.get("physical_workdays", 0)
        row.total_worked_hours = metrics.get("total_worked_hours", 0)
        row.first_punch = metrics.get("period_first_punch")
        row.last_punch = metrics.get("period_last_punch")
        row.late_minutes = metrics.get("late_minutes", 0)
        row.incomplete_punch_days = metrics.get(
            "incomplete_log_days", 0
        )
        row.normal_overtime_hours = metrics.get("normal_overtime_hours", 0)
        row.weekend_overtime_hours = metrics.get("weekend_overtime_hours", 0)
        row.holiday_overtime_hours = metrics.get("holiday_overtime_hours", 0)
        row.total_overtime_hours = metrics.get("total_overtime_hours", 0)
        row.calculated_overtime_hours = sum(
            metrics.get(fieldname, 0)
            for fieldname in (
                "calculated_normal_overtime_minutes",
                "calculated_weekend_overtime_minutes",
                "calculated_holiday_overtime_minutes",
            )
        ) / 60
        row.employer_nssf = metrics.get("nssf_employer", 0)
        row.total_month_pay = metrics.get(
            "statutory_gross",
            row.gross_pay or 0,
        )
    return columns, slips
