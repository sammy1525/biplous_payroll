from __future__ import annotations

import frappe
from frappe.utils import flt, getdate


def get_due_commissions(
    employee: str,
    period_start,
    period_end,
    salary_slip=None,
) -> list[dict]:
    period_start = getdate(period_start)
    period_end = getdate(period_end)
    salary_slip = salary_slip or ""
    return frappe.db.sql(
        """
        SELECT name, amount, commission_date
        FROM `tabBiplous Employee Commission`
        WHERE employee = %s
          AND docstatus = 1
          AND commission_date BETWEEN %s AND %s
          AND (
              salary_slip IS NULL
              OR salary_slip = ''
              OR salary_slip = %s
          )
        ORDER BY commission_date, creation
        """,
        (
            employee,
            period_start,
            period_end,
            salary_slip,
        ),
        as_dict=True,
    )


def total_due_commissions(
    employee: str,
    period_start,
    period_end,
    salary_slip=None,
) -> float:
    return sum(
        flt(row.amount)
        for row in get_due_commissions(
            employee,
            period_start,
            period_end,
            salary_slip,
        )
    )


def link_salary_slip_commissions(doc, method=None):
    if not getattr(doc, "custom_biplous_payroll_calculated", 0):
        return
    for row in get_due_commissions(
        doc.employee,
        doc.start_date,
        doc.end_date,
        doc.name,
    ):
        frappe.db.set_value(
            "Biplous Employee Commission",
            row.name,
            {
                "salary_slip": doc.name,
                "paid_on": doc.end_date,
            },
            update_modified=True,
        )


def unlink_salary_slip_commissions(doc, method=None):
    names = frappe.get_all(
        "Biplous Employee Commission",
        filters={"salary_slip": doc.name},
        pluck="name",
    )
    for name in names:
        frappe.db.set_value(
            "Biplous Employee Commission",
            name,
            {
                "salary_slip": None,
                "paid_on": None,
            },
            update_modified=True,
        )
