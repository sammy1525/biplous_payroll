from __future__ import annotations

import frappe
from frappe.utils import flt, getdate


def get_due_loans(employee: str, period_start, period_end) -> list[dict]:
    period_start = getdate(period_start)
    period_end = getdate(period_end)
    loans = frappe.get_all(
        "Biplous Employee Loan",
        filters={
            "employee": employee,
            "status": "Active",
            "start_month": ["<=", period_end],
        },
        fields=[
            "name",
            "original_amount",
            "monthly_installment",
            "outstanding_balance",
            "start_month",
        ],
        order_by="start_month asc, creation asc",
    )

    result = []
    for loan in loans:
        already_paid_this_period = frappe.db.exists(
            "Biplous Loan Repayment",
            {
                "loan": loan.name,
                "posting_date": ["between", [period_start, period_end]],
            },
        )
        if already_paid_this_period:
            continue

        outstanding = flt(loan.outstanding_balance)
        if outstanding <= 0:
            outstanding = _loan_outstanding(loan.name, loan.original_amount)
        amount = min(flt(loan.monthly_installment), outstanding)
        if amount > 0:
            result.append({"loan": loan.name, "amount": amount})
    return result


def total_due_loans(employee: str, period_start, period_end) -> float:
    return sum(
        flt(row["amount"])
        for row in get_due_loans(employee, period_start, period_end)
    )


def record_salary_slip_repayments(doc, method=None):
    if not getattr(doc, "custom_biplous_payroll_calculated", 0):
        return
    for row in get_due_loans(doc.employee, doc.start_date, doc.end_date):
        if frappe.db.exists(
            "Biplous Loan Repayment",
            {"loan": row["loan"], "salary_slip": doc.name},
        ):
            continue
        repayment = frappe.new_doc("Biplous Loan Repayment")
        repayment.loan = row["loan"]
        repayment.employee = doc.employee
        repayment.salary_slip = doc.name
        repayment.posting_date = doc.end_date
        repayment.amount = row["amount"]
        repayment.insert(ignore_permissions=True)
        _refresh_loan(row["loan"])


def reverse_salary_slip_repayments(doc, method=None):
    names = frappe.get_all(
        "Biplous Loan Repayment",
        filters={"salary_slip": doc.name},
        pluck="name",
    )
    loans = set()
    for name in names:
        loans.add(frappe.db.get_value("Biplous Loan Repayment", name, "loan"))
        frappe.delete_doc(
            "Biplous Loan Repayment",
            name,
            ignore_permissions=True,
            force=True,
        )
    for loan in loans:
        _refresh_loan(loan)


def _loan_outstanding(loan_name: str, original_amount) -> float:
    paid = frappe.db.sql(
        """
        SELECT COALESCE(SUM(amount), 0)
        FROM `tabBiplous Loan Repayment`
        WHERE loan = %s
        """,
        loan_name,
    )[0][0]
    return max(flt(original_amount) - flt(paid), 0)


def _refresh_loan(loan_name: str):
    original = frappe.db.get_value(
        "Biplous Employee Loan",
        loan_name,
        "original_amount",
    )
    paid, cycles = frappe.db.sql(
        """
        SELECT COALESCE(SUM(amount), 0), COUNT(*)
        FROM `tabBiplous Loan Repayment`
        WHERE loan = %s
        """,
        loan_name,
    )[0]
    outstanding = max(flt(original) - flt(paid), 0)
    frappe.db.set_value(
        "Biplous Employee Loan",
        loan_name,
        {
            "paid_amount": paid,
            "outstanding_balance": outstanding,
            "cycles_paid": cycles,
            "status": "Paid" if outstanding <= 0 else "Active",
        },
        update_modified=True,
    )
