from __future__ import annotations

from calendar import monthrange
from datetime import date

import frappe
from frappe.utils import getdate


def link_salary_slip(doc, method=None):
    if not _is_biplous_salary_slip(doc):
        return

    month_start, month_end = _month_window(doc.end_date)
    rows = frappe.db.sql(
        """
        SELECT row.name
        FROM `tabBiplous Mid Month Payroll Employee` row
        INNER JOIN `tabBiplous Mid Month Payroll` parent
          ON parent.name = row.parent
        WHERE parent.docstatus = 1
          AND row.employee = %s
          AND row.paid = 1
          AND parent.payroll_month BETWEEN %s AND %s
        """,
        (doc.employee, month_start, month_end),
        as_dict=True,
    )
    for row in rows:
        frappe.db.set_value(
            "Biplous Mid Month Payroll Employee",
            row.name,
            "salary_slip",
            doc.name,
            update_modified=False,
        )


def unlink_salary_slip(doc, method=None):
    frappe.db.sql(
        """
        UPDATE `tabBiplous Mid Month Payroll Employee`
        SET salary_slip = NULL
        WHERE salary_slip = %s
        """,
        (doc.name,),
    )


def _is_biplous_salary_slip(doc) -> bool:
    settings = frappe.get_cached_doc("Biplous Payroll Settings")
    return bool(
        settings.enabled
        and settings.salary_structure
        and doc.salary_structure == settings.salary_structure
    )


def _month_window(value):
    end_date = getdate(value)
    return (
        date(end_date.year, end_date.month, 1),
        date(
            end_date.year,
            end_date.month,
            monthrange(end_date.year, end_date.month)[1],
        ),
    )
