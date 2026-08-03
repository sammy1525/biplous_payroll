from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import add_months, flt, getdate

from biplous_payroll.taxes import nssf_contributions


NSSF_COMPONENT = "NSSF Employee Contribution"


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not filters.get("company") or not filters.get("payroll_month"):
        frappe.throw(_("Company and Payroll Month are required."))

    settings = frappe.get_cached_doc("Biplous Payroll Settings")
    month = getdate(filters.payroll_month)
    status = filters.get("salary_slip_status") or "Submitted"
    docstatus_condition = {
        "Submitted": "slip.docstatus = 1",
        "Draft": "slip.docstatus = 0",
        "Draft and Submitted": "slip.docstatus IN (0, 1)",
    }.get(status)
    if not docstatus_condition:
        frappe.throw(_("Invalid Salary Slip Status."))

    slips = frappe.db.sql(
        f"""
        SELECT
            slip.name AS salary_slip,
            slip.docstatus,
            slip.employee,
            slip.employee_name,
            slip.currency,
            slip.gross_pay,
            slip.custom_biplous_payroll_metrics,
            employee.custom_nssf_number AS nssf_number,
            employee.custom_nssf_applicable AS nssf_applicable
        FROM `tabSalary Slip` slip
        INNER JOIN `tabEmployee` employee
          ON employee.name = slip.employee
        WHERE {docstatus_condition}
          AND slip.company = %(company)s
          AND YEAR(slip.end_date) = %(year)s
          AND MONTH(slip.end_date) = %(month)s
          AND slip.custom_biplous_payroll_calculated = 1
        ORDER BY slip.employee_name
        """,
        {
            "company": filters.company,
            "year": month.year,
            "month": month.month,
        },
        as_dict=True,
    )
    if not slips:
        return _columns(), []

    employee_nssf = {
        row.parent: flt(row.amount)
        for row in frappe.get_all(
            "Salary Detail",
            filters={
                "parent": ["in", [row.salary_slip for row in slips]],
                "parenttype": "Salary Slip",
                "salary_component": NSSF_COMPONENT,
            },
            fields=["parent", "amount"],
            limit_page_length=0,
        )
    }

    employee_rate = flt(settings.nssf_employee_rate)
    employer_rate = flt(settings.nssf_employer_rate)
    data = []
    for row in slips:
        try:
            metrics = json.loads(
                row.custom_biplous_payroll_metrics or "{}"
            )
        except (TypeError, ValueError):
            metrics = {}

        statutory_gross = flt(
            metrics.get("statutory_gross", row.gross_pay)
        )
        applicable = bool(row.nssf_applicable)
        fallback = nssf_contributions(
            statutory_gross,
            employee_rate,
            employer_rate,
        )
        employee_amount = 0
        employer_amount = 0
        if applicable:
            employee_amount = employee_nssf.get(
                row.salary_slip,
                flt(fallback["employee"]),
            )
            employer_amount = flt(
                metrics.get(
                    "nssf_employer",
                    flt(fallback["employer"]),
                )
            )

        data.append(
            {
                "salary_slip": row.salary_slip,
                "salary_slip_status": (
                    _("Submitted") if row.docstatus == 1 else _("Draft")
                ),
                "employee": row.employee,
                "employee_name": row.employee_name,
                "nssf_number": row.nssf_number,
                "nssf_applicable": int(applicable),
                "statutory_gross": statutory_gross,
                "employee_rate": employee_rate if applicable else 0,
                "employee_nssf": employee_amount,
                "employer_rate": employer_rate if applicable else 0,
                "employer_nssf": employer_amount,
                "total_nssf": employee_amount + employer_amount,
                "currency": row.currency or "UGX",
            }
        )

    employee_total = sum(flt(row["employee_nssf"]) for row in data)
    employer_total = sum(flt(row["employer_nssf"]) for row in data)
    due_date = getdate(add_months(month, 1)).replace(day=15)
    summary = [
        {
            "label": _("Employees"),
            "value": len(data),
            "datatype": "Int",
        },
        {
            "label": _("Employee Contributions"),
            "value": employee_total,
            "datatype": "Currency",
            "currency": "UGX",
        },
        {
            "label": _("Employer Contributions"),
            "value": employer_total,
            "datatype": "Currency",
            "currency": "UGX",
        },
        {
            "label": _("Total NSSF Payable"),
            "value": employee_total + employer_total,
            "datatype": "Currency",
            "currency": "UGX",
            "indicator": "Blue",
        },
    ]
    message = _(
        "The configured NSSF rates are Employee {0}% and Employer {1}%. "
        "The contribution for this payroll month is due by {2}."
    ).format(employee_rate, employer_rate, due_date)
    return _columns(), data, message, None, summary


def _columns():
    return [
        {
            "label": _("Salary Slip"),
            "fieldname": "salary_slip",
            "fieldtype": "Link",
            "options": "Salary Slip",
            "width": 160,
        },
        {
            "label": _("Status"),
            "fieldname": "salary_slip_status",
            "fieldtype": "Data",
            "width": 90,
        },
        {
            "label": _("Employee"),
            "fieldname": "employee",
            "fieldtype": "Link",
            "options": "Employee",
            "width": 125,
        },
        {
            "label": _("Employee Name"),
            "fieldname": "employee_name",
            "fieldtype": "Data",
            "width": 200,
        },
        {
            "label": _("NSSF Number"),
            "fieldname": "nssf_number",
            "fieldtype": "Data",
            "width": 135,
        },
        {
            "label": _("Applicable"),
            "fieldname": "nssf_applicable",
            "fieldtype": "Check",
            "width": 80,
        },
        {
            "label": _("NSSF Gross"),
            "fieldname": "statutory_gross",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        },
        {
            "label": _("Employee Rate"),
            "fieldname": "employee_rate",
            "fieldtype": "Percent",
            "width": 105,
        },
        {
            "label": _("Employee NSSF"),
            "fieldname": "employee_nssf",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 125,
        },
        {
            "label": _("Employer Rate"),
            "fieldname": "employer_rate",
            "fieldtype": "Percent",
            "width": 105,
        },
        {
            "label": _("Employer NSSF"),
            "fieldname": "employer_nssf",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 125,
        },
        {
            "label": _("Total NSSF"),
            "fieldname": "total_nssf",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 125,
        },
        {
            "label": _("Currency"),
            "fieldname": "currency",
            "fieldtype": "Data",
            "width": 80,
        },
    ]
