from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, getdate


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not filters.get("company") or not filters.get("payroll_month"):
        frappe.throw(_("Company and Payroll Month are required."))

    settings = frappe.get_cached_doc("Biplous Payroll Settings")
    month = getdate(filters.payroll_month)
    rows = frappe.db.sql(
        """
        SELECT
            slip.name AS salary_slip,
            slip.employee,
            slip.employee_name,
            employee.bank_name,
            employee.bank_ac_no AS bank_account,
            slip.net_pay
        FROM `tabSalary Slip` slip
        INNER JOIN `tabEmployee` employee
          ON employee.name = slip.employee
        WHERE slip.docstatus = 1
          AND slip.company = %(company)s
          AND YEAR(slip.end_date) = %(year)s
          AND MONTH(slip.end_date) = %(month)s
          AND slip.net_pay > 0
        ORDER BY employee.bank_name, slip.employee_name
        """,
        {
            "company": filters.company,
            "year": month.year,
            "month": month.month,
        },
        as_dict=True,
    )

    data = []
    for row in rows:
        bank_group = _bank_group(row.bank_name)
        if filters.get("bank") and bank_group != filters.bank:
            continue
        source_account, bank_code = _bank_settings(bank_group, settings)
        bank_account = str(row.bank_account or "").strip()
        ready = bool(
            bank_group != "Other / Missing"
            and bank_account
            and source_account
        )
        data.append(
            {
                **row,
                "bank_group": bank_group,
                "source_account": source_account,
                "bank_code": bank_code,
                "currency": "UGX",
                "payment_details": f"Salary {month:%B %Y}",
                "status": _("Ready") if ready else _("Review Bank Details"),
            }
        )

    ready_total = sum(
        flt(row.net_pay) for row in data if row.status == _("Ready")
    )
    review_total = sum(
        flt(row.net_pay)
        for row in data
        if row.status == _("Review Bank Details")
    )
    summary = [
        {
            "label": _("Employees"),
            "value": len(data),
            "datatype": "Int",
        },
        {
            "label": _("Ready for Bank"),
            "value": ready_total,
            "datatype": "Currency",
            "currency": "UGX",
        },
        {
            "label": _("Needs Review"),
            "value": review_total,
            "datatype": "Currency",
            "currency": "UGX",
            "indicator": "Orange" if review_total else "Green",
        },
        {
            "label": _("Total Net Payroll"),
            "value": ready_total + review_total,
            "datatype": "Currency",
            "currency": "UGX",
        },
    ]
    return _columns(), data, None, None, summary


def _bank_group(bank_name):
    normalized = (bank_name or "").strip().lower()
    if "standard chartered" in normalized or normalized == "scb":
        return "Standard Chartered"
    if "centenary" in normalized:
        return "Centenary"
    return "Other / Missing"


def _bank_settings(bank_group, settings):
    if bank_group == "Standard Chartered":
        return settings.scb_debit_account, settings.scb_bank_code
    if bank_group == "Centenary":
        return settings.centenary_debit_account, ""
    return "", ""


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
            "label": _("Bank Group"),
            "fieldname": "bank_group",
            "fieldtype": "Data",
            "width": 145,
        },
        {
            "label": _("Bank Name"),
            "fieldname": "bank_name",
            "fieldtype": "Data",
            "width": 170,
        },
        {
            "label": _("Bank Account"),
            "fieldname": "bank_account",
            "fieldtype": "Data",
            "width": 150,
        },
        {
            "label": _("Net Pay"),
            "fieldname": "net_pay",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 125,
        },
        {
            "label": _("Debit Account"),
            "fieldname": "source_account",
            "fieldtype": "Data",
            "width": 150,
        },
        {
            "label": _("Bank Code"),
            "fieldname": "bank_code",
            "fieldtype": "Data",
            "width": 90,
        },
        {
            "label": _("Currency"),
            "fieldname": "currency",
            "fieldtype": "Data",
            "width": 80,
        },
        {
            "label": _("Payment Details"),
            "fieldname": "payment_details",
            "fieldtype": "Data",
            "width": 150,
        },
        {
            "label": _("Status"),
            "fieldname": "status",
            "fieldtype": "Data",
            "width": 145,
        },
    ]
