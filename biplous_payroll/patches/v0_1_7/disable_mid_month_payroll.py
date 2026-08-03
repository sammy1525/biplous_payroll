import frappe


def execute():
    frappe.db.set_single_value(
        "Biplous Payroll Settings",
        "enable_mid_month_payroll",
        0,
    )
