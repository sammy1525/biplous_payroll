import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class BiplousPayrollSettings(Document):
    def validate(self):
        self.standard_working_days = 26
        self.standard_hours_per_day = 8
        standard_working_days = cint(self.standard_working_days)
        standard_hours_per_day = flt(self.standard_hours_per_day)
        mid_month_percentage = flt(self.mid_month_percentage)
        mid_month_allowance_days = cint(self.mid_month_allowance_days)
        late_grace_minutes = cint(self.late_grace_minutes)
        annual_leave_transport_divisor = cint(
            self.annual_leave_transport_divisor
        )
        lst_month = cint(self.lst_month)

        if standard_working_days <= 0:
            frappe.throw(_("Standard Working Days must be greater than zero."))
        if standard_hours_per_day <= 0:
            frappe.throw(_("Standard Hours Per Day must be greater than zero."))
        if not 0 <= mid_month_percentage <= 100:
            frappe.throw(_("Mid-Month Percentage must be between 0 and 100."))
        if mid_month_allowance_days <= 0:
            frappe.throw(
                _("Mid-Month Allowance Days must be greater than zero.")
            )
        if late_grace_minutes < 0:
            frappe.throw(_("Late Grace Minutes cannot be negative."))
        if annual_leave_transport_divisor <= 0:
            frappe.throw(
                _("Annual Leave Transport Divisor must be greater than zero.")
            )
        if not 1 <= lst_month <= 12:
            frappe.throw(_("Annual LST Deduction Month must be between 1 and 12."))

    @frappe.whitelist()
    def setup_payroll(self):
        from biplous_payroll.install import setup_salary_components_and_structure

        return setup_salary_components_and_structure()
