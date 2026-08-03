import frappe
from frappe import _
from frappe.model.document import Document


class BiplousLoanRepayment(Document):
    def validate(self):
        duplicate = frappe.db.exists(
            "Biplous Loan Repayment",
            {
                "loan": self.loan,
                "salary_slip": self.salary_slip,
                "name": ["!=", self.name],
            },
        )
        if duplicate:
            frappe.throw(
                _("Loan {0} already has a repayment for Salary Slip {1}.").format(
                    self.loan,
                    self.salary_slip,
                )
            )

