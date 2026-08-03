import frappe


def execute():
    current = frappe.db.get_single_value(
        "Biplous Payroll Settings", "late_grace_minutes"
    )
    # 20 was the old application default. The supplied workbook has no
    # grace period, so only migrate untouched/default installations.
    if current in (None, 20, "20"):
        frappe.db.set_single_value(
            "Biplous Payroll Settings", "late_grace_minutes", 0
        )
