import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class BiplousEmployeeCommission(Document):
    def validate(self):
        if flt(self.amount) <= 0:
            frappe.throw(_("Commission Amount must be greater than zero."))

    def before_cancel(self):
        if (
            self.salary_slip
            and frappe.db.get_value(
                "Salary Slip",
                self.salary_slip,
                "docstatus",
            )
            == 1
        ):
            frappe.throw(
                _(
                    "Cancel Salary Slip {0} before cancelling this "
                    "commission."
                ).format(frappe.bold(self.salary_slip))
            )
