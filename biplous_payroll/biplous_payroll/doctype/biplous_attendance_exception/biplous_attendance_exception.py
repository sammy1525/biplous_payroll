import frappe
from frappe import _
from frappe.model.document import Document


class BiplousAttendanceException(Document):
    def validate(self):
        if self.exception_type == "Overtime Override" and not self.approved_overtime_minutes:
            frappe.throw(_("Enter Approved Overtime Minutes."))
        duplicate = frappe.db.exists(
            "Biplous Attendance Exception",
            {
                "employee": self.employee,
                "attendance_date": self.attendance_date,
                "exception_type": self.exception_type,
                "docstatus": ["<", 2],
                "name": ["!=", self.name],
            },
        )
        if duplicate:
            frappe.throw(
                _("An active {0} exception already exists for this employee and date.").format(
                    self.exception_type
                )
            )

