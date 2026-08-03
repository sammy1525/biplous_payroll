import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from biplous_payroll.taxes import loan_installment


class BiplousEmployeeLoan(Document):
    def validate(self):
        if not 1 <= int(self.cycles or 0) <= 12:
            frappe.throw(_("Repayment Cycles must be between 1 and 12."))
        if flt(self.original_amount) <= 0:
            frappe.throw(_("Original Loan Amount must be greater than zero."))

        self.monthly_installment = float(
            loan_installment(self.original_amount, int(self.cycles))
        )
        paid = frappe.db.sql(
            """
            SELECT COALESCE(SUM(amount), 0)
            FROM `tabBiplous Loan Repayment`
            WHERE loan = %s
            """,
            self.name,
        )[0][0] if not self.is_new() else 0
        self.paid_amount = flt(paid)
        self.outstanding_balance = max(
            flt(self.original_amount) - self.paid_amount,
            0,
        )
        self.cycles_paid = frappe.db.count(
            "Biplous Loan Repayment",
            {"loan": self.name},
        ) if not self.is_new() else 0
        if self.outstanding_balance <= 0 and self.status == "Active":
            self.status = "Paid"

