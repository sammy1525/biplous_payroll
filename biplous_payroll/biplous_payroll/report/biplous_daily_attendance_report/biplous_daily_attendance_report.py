from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, getdate

from biplous_payroll.attendance import (
    _shift_for_employee,
    _shift_window,
    collect_attendance_metrics,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not filters.get("employee"):
        frappe.throw(_("Employee is required."))
    if not filters.get("from_date") or not filters.get("to_date"):
        frappe.throw(_("From Date and To Date are required."))

    from_date = getdate(filters.from_date)
    to_date = getdate(filters.to_date)
    if from_date > to_date:
        frappe.throw(_("From Date cannot be after To Date."))

    employee = frappe.get_cached_doc("Employee", filters.employee)
    settings = frappe.get_cached_doc("Biplous Payroll Settings")
    metrics = collect_attendance_metrics(
        employee.name,
        from_date,
        to_date,
        settings,
        include_skipped_checkins=True,
    )

    attendance = _attendance_by_date(employee.name, from_date, to_date)
    daily = {
        getdate(row["attendance_date"]): frappe._dict(row)
        for row in metrics["daily_punches"]
    }
    dates = sorted(set(daily) | set(attendance))
    data = []

    for attendance_date in dates:
        punch = daily.get(attendance_date, frappe._dict())
        attendance_row = attendance.get(attendance_date, frappe._dict())
        effective_shift = punch.get("shift")
        shift_start = punch.get("shift_start")
        shift_end = punch.get("shift_end")
        shift_source = punch.get("shift_source")

        if not effective_shift:
            assigned_shift = _shift_for_employee(
                employee.name,
                attendance_date,
            )
            effective_shift = assigned_shift or employee.default_shift
            resolved_start, resolved_end = _shift_window(
                effective_shift,
                attendance_date,
            )
            shift_start = resolved_start
            shift_end = resolved_end
            if assigned_shift:
                shift_source = "Shift Assignment"
            elif employee.default_shift:
                shift_source = "Employee Default Shift"
            else:
                shift_source = None

        notes = _notes(
            punch,
            attendance_row,
            effective_shift,
        )
        row = {
            "attendance_date": attendance_date,
            "day": attendance_date.strftime("%A"),
            "attendance": attendance_row.get("name"),
            "attendance_status": attendance_row.get("status")
            or _("Not Generated"),
            "attendance_shift": attendance_row.get("shift"),
            "checkin_shift": punch.get("checkin_shift"),
            "effective_shift": effective_shift,
            "shift_source": shift_source,
            "shift_start": shift_start,
            "shift_end": shift_end,
            "first_punch": punch.get("first_punch"),
            "last_punch": punch.get("last_punch"),
            "punch_count": punch.get("punch_count", 0),
            "excluded_checkins": punch.get("excluded_checkins", 0),
            "unmapped_checkins": punch.get("unmapped_checkins", 0),
            "worked_hours": punch.get("worked_hours", 0),
            "late_minutes": punch.get("late_minutes", 0),
            "early_departure_minutes": punch.get(
                "early_departure_minutes",
                0,
            ),
            "overtime_hours": punch.get("overtime_hours", 0),
            "incomplete": int(bool(punch.get("incomplete"))),
            "is_holiday": int(bool(punch.get("is_holiday"))),
            "notes": notes,
        }
        if filters.get("show_only_issues") and not notes:
            continue
        data.append(row)

    summary = [
        {
            "label": _("Physical Days"),
            "value": metrics["physical_workdays"],
            "datatype": "Float",
        },
        {
            "label": _("Worked Hours"),
            "value": flt(metrics["total_worked_minutes"]) / 60,
            "datatype": "Float",
        },
        {
            "label": _("Late Minutes"),
            "value": metrics["late_minutes"],
            "datatype": "Int",
            "indicator": "Orange" if metrics["late_minutes"] else "Green",
        },
        {
            "label": _("Early Minutes"),
            "value": metrics["early_departure_minutes"],
            "datatype": "Int",
        },
        {
            "label": _("Overtime Hours"),
            "value": (
                metrics["normal_overtime_minutes"]
                + metrics["weekend_overtime_minutes"]
                + metrics["holiday_overtime_minutes"]
            )
            / 60,
            "datatype": "Float",
        },
        {
            "label": _("Incomplete Days"),
            "value": metrics["incomplete_log_days"],
            "datatype": "Int",
            "indicator": (
                "Orange" if metrics["incomplete_log_days"] else "Green"
            ),
        },
        {
            "label": _("Payroll Absences"),
            "value": metrics["absent_days"],
            "datatype": "Float",
            "indicator": "Red" if metrics["absent_days"] else "Green",
        },
    ]
    message = _(
        "This diagnostic report includes all stored Employee Checkins, "
        "including checkins excluded from Auto Attendance or not linked "
        "to Attendance. Late time uses the dated Shift Assignment first, "
        "then Checkin metadata, then the Employee Default Shift."
    )
    return _columns(), data, message, None, summary


def _attendance_by_date(employee, from_date, to_date):
    rows = frappe.get_all(
        "Attendance",
        filters={
            "employee": employee,
            "attendance_date": ["between", [from_date, to_date]],
            "docstatus": ["<", 2],
        },
        fields=[
            "name",
            "attendance_date",
            "status",
            "shift",
            "working_hours",
            "docstatus",
        ],
        order_by="attendance_date",
        limit_page_length=0,
    )
    return {
        getdate(row.attendance_date): frappe._dict(row)
        for row in rows
    }


def _notes(punch, attendance, effective_shift):
    notes = []
    if punch.get("incomplete"):
        notes.append(_("Incomplete punch"))
    if punch.get("excluded_checkins"):
        notes.append(
            _("{0} checkin(s) excluded from Auto Attendance").format(
                punch.excluded_checkins
            )
        )
    if punch.get("unmapped_checkins"):
        notes.append(
            _("{0} checkin(s) not linked to Attendance").format(
                punch.unmapped_checkins
            )
        )
    if punch.get("late_minutes"):
        notes.append(
            _("Late by {0} minutes").format(punch.late_minutes)
        )
    if punch.get("is_holiday"):
        notes.append(_("Holiday"))
    if (
        punch.get("punch_count")
        and attendance.get("status") == "Absent"
    ):
        notes.append(_("Attendance says Absent despite physical punch"))
    if (
        punch.get("checkin_shift")
        and effective_shift
        and punch.checkin_shift != effective_shift
    ):
        notes.append(
            _("Checkin shift {0} differs from effective shift {1}").format(
                punch.checkin_shift,
                effective_shift,
            )
        )
    if (
        attendance.get("shift")
        and effective_shift
        and attendance.shift != effective_shift
    ):
        notes.append(
            _("Attendance shift {0} differs from effective shift {1}").format(
                attendance.shift,
                effective_shift,
            )
        )
    if not attendance:
        notes.append(_("Attendance not generated"))
    return "; ".join(notes)


def _columns():
    return [
        {
            "label": _("Date"),
            "fieldname": "attendance_date",
            "fieldtype": "Date",
            "width": 100,
        },
        {
            "label": _("Day"),
            "fieldname": "day",
            "fieldtype": "Data",
            "width": 95,
        },
        {
            "label": _("Attendance"),
            "fieldname": "attendance",
            "fieldtype": "Link",
            "options": "Attendance",
            "width": 145,
        },
        {
            "label": _("Status"),
            "fieldname": "attendance_status",
            "fieldtype": "Data",
            "width": 105,
        },
        {
            "label": _("Attendance Shift"),
            "fieldname": "attendance_shift",
            "fieldtype": "Link",
            "options": "Shift Type",
            "width": 125,
        },
        {
            "label": _("Checkin Shift"),
            "fieldname": "checkin_shift",
            "fieldtype": "Link",
            "options": "Shift Type",
            "width": 115,
        },
        {
            "label": _("Effective Shift"),
            "fieldname": "effective_shift",
            "fieldtype": "Link",
            "options": "Shift Type",
            "width": 120,
        },
        {
            "label": _("Shift Source"),
            "fieldname": "shift_source",
            "fieldtype": "Data",
            "width": 125,
        },
        {
            "label": _("Shift Start"),
            "fieldname": "shift_start",
            "fieldtype": "Datetime",
            "width": 145,
        },
        {
            "label": _("Shift End"),
            "fieldname": "shift_end",
            "fieldtype": "Datetime",
            "width": 145,
        },
        {
            "label": _("First Punch"),
            "fieldname": "first_punch",
            "fieldtype": "Time",
            "width": 95,
        },
        {
            "label": _("Last Punch"),
            "fieldname": "last_punch",
            "fieldtype": "Time",
            "width": 95,
        },
        {
            "label": _("Punches"),
            "fieldname": "punch_count",
            "fieldtype": "Int",
            "width": 75,
        },
        {
            "label": _("Excluded"),
            "fieldname": "excluded_checkins",
            "fieldtype": "Int",
            "width": 75,
        },
        {
            "label": _("Unmapped"),
            "fieldname": "unmapped_checkins",
            "fieldtype": "Int",
            "width": 80,
        },
        {
            "label": _("Worked Hours"),
            "fieldname": "worked_hours",
            "fieldtype": "Float",
            "precision": 2,
            "width": 105,
        },
        {
            "label": _("Late Minutes"),
            "fieldname": "late_minutes",
            "fieldtype": "Int",
            "width": 95,
        },
        {
            "label": _("Early Minutes"),
            "fieldname": "early_departure_minutes",
            "fieldtype": "Int",
            "width": 95,
        },
        {
            "label": _("OT Hours"),
            "fieldname": "overtime_hours",
            "fieldtype": "Float",
            "precision": 2,
            "width": 90,
        },
        {
            "label": _("Incomplete"),
            "fieldname": "incomplete",
            "fieldtype": "Check",
            "width": 85,
        },
        {
            "label": _("Holiday"),
            "fieldname": "is_holiday",
            "fieldtype": "Check",
            "width": 75,
        },
        {
            "label": _("Review Notes"),
            "fieldname": "notes",
            "fieldtype": "Data",
            "width": 300,
        },
    ]
