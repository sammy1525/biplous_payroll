from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta

import frappe
from frappe.utils import get_datetime, getdate

from biplous_payroll.rules import (
    count_payroll_absence,
    worked_duration_minutes,
)


LEAVE_KEYS = {
    "sick_leave_type": "sick_leave_days",
    "annual_leave_type": "annual_leave_days",
    "official_business_leave_type": "official_business_leave_days",
    "compassionate_leave_type": "compassionate_leave_days",
    "maternity_leave_type": "maternity_leave_days",
    "casual_leave_type": "casual_leave_days",
}


def empty_metrics() -> dict:
    return {
        "physical_workdays": 0.0,
        "total_worked_minutes": 0,
        "absent_days": 0.0,
        "sick_leave_days": 0.0,
        "annual_leave_days": 0.0,
        "official_business_leave_days": 0.0,
        "compassionate_leave_days": 0.0,
        "maternity_leave_days": 0.0,
        "casual_leave_days": 0.0,
        "normal_overtime_minutes": 0,
        "weekend_overtime_minutes": 0,
        "holiday_overtime_minutes": 0,
        "late_minutes": 0,
        "early_departure_minutes": 0,
        "incomplete_log_days": 0,
        "period_first_punch": None,
        "period_last_punch": None,
        "daily_punches": [],
    }


def collect_attendance_metrics(
    employee: str,
    start_date,
    end_date,
    settings,
    include_skipped_checkins: bool = False,
) -> dict:
    start_date = getdate(start_date)
    end_date = getdate(end_date)
    metrics = empty_metrics()
    employee_doc = frappe.get_cached_doc("Employee", employee)

    fields = [
        "time",
        "log_type",
        "shift",
        "skip_auto_attendance",
        "attendance",
    ]
    checkin_meta = frappe.get_meta("Employee Checkin")
    for optional in ("shift_start", "shift_end"):
        if checkin_meta.has_field(optional):
            fields.append(optional)

    checkin_filters = {
        "employee": employee,
        "time": [
            "between",
            [
                datetime.combine(start_date, time.min),
                datetime.combine(end_date + timedelta(days=1), time.max),
            ],
        ],
    }
    if not include_skipped_checkins:
        checkin_filters["skip_auto_attendance"] = 0

    checkins = frappe.get_all(
        "Employee Checkin",
        filters=checkin_filters,
        fields=fields,
        order_by="time asc",
        limit_page_length=0,
    )

    grouped = defaultdict(list)
    for checkin in checkins:
        shift_start = _datetime_or_none(checkin.get("shift_start"))
        work_date = shift_start.date() if shift_start else get_datetime(checkin.time).date()
        if start_date <= work_date <= end_date:
            grouped[work_date].append(checkin)

    exceptions = _approved_exceptions(employee, start_date, end_date)
    for work_date, logs in grouped.items():
        metrics["physical_workdays"] += 1
        _calculate_day_metrics(
            metrics,
            employee_doc,
            work_date,
            logs,
            settings,
            exceptions.get(work_date, {}),
        )

    _add_attendance_status_metrics(
        metrics,
        employee,
        start_date,
        end_date,
        settings,
        set(grouped),
    )
    return metrics


def _calculate_day_metrics(
    metrics: dict,
    employee_doc,
    work_date: date,
    logs: list,
    settings,
    exceptions: dict,
):
    timestamps = sorted(get_datetime(log.time) for log in logs)
    excluded_checkins = sum(
        int(bool(log.get("skip_auto_attendance")))
        for log in logs
    )
    unmapped_checkins = sum(
        int(not bool(log.get("attendance")))
        for log in logs
    )
    in_times = sorted(
        get_datetime(log.time)
        for log in logs
        if (log.log_type or "").upper() == "IN"
    )
    out_times = sorted(
        get_datetime(log.time)
        for log in logs
        if (log.log_type or "").upper() == "OUT"
    )
    first_in = in_times[0] if in_times else timestamps[0]
    last_out = out_times[-1] if out_times else timestamps[-1]
    complete_punches = len(timestamps) >= 2
    duration_minutes = (
        worked_duration_minutes(first_in, last_out)
        if complete_punches
        else 0
    )
    metrics["total_worked_minutes"] += duration_minutes
    if not metrics["period_first_punch"]:
        metrics["period_first_punch"] = first_in.isoformat(
            sep=" ", timespec="seconds"
        )
    if complete_punches:
        metrics["period_last_punch"] = last_out.isoformat(
            sep=" ", timespec="seconds"
        )
    before_late = metrics["late_minutes"]
    before_early = metrics["early_departure_minutes"]
    before_normal_ot = metrics["normal_overtime_minutes"]
    before_weekend_ot = metrics["weekend_overtime_minutes"]
    before_holiday_ot = metrics["holiday_overtime_minutes"]

    checkin_shift_name = next((log.shift for log in logs if log.shift), None)
    checkin_shift_start = next(
        (
            _datetime_or_none(log.get("shift_start"))
            for log in logs
            if _datetime_or_none(log.get("shift_start"))
        ),
        None,
    )
    checkin_shift_end = next(
        (
            _datetime_or_none(log.get("shift_end"))
            for log in reversed(logs)
            if _datetime_or_none(log.get("shift_end"))
        ),
        None,
    )

    # A dated Shift Assignment is the authoritative schedule. Checkin shift
    # metadata can become stale when HR changes an assignment after import.
    assigned_shift_name = _shift_for_employee(employee_doc.name, work_date)
    if assigned_shift_name:
        shift_name = assigned_shift_name
        shift_start, shift_end = _shift_window(shift_name, work_date)
        shift_source = "Shift Assignment"
    elif checkin_shift_start and checkin_shift_end:
        shift_name = checkin_shift_name
        shift_start = checkin_shift_start
        shift_end = checkin_shift_end
        shift_source = "Employee Checkin"
    else:
        shift_name = checkin_shift_name or employee_doc.default_shift
        shift_start, shift_end = _shift_window(shift_name, work_date)
        shift_source = (
            "Employee Default Shift"
            if employee_doc.default_shift
            and shift_name == employee_doc.default_shift
            else "Employee Checkin"
        )

    if not shift_start or not shift_end:
        metrics["incomplete_log_days"] += 1
        _append_daily_punch(
            metrics,
            work_date,
            shift_name,
            first_in,
            last_out if complete_punches else None,
            len(timestamps),
            duration_minutes,
            0,
            0,
            True,
            shift_start=shift_start,
            shift_end=shift_end,
            shift_source=shift_source,
            checkin_shift=checkin_shift_name,
            excluded_checkins=excluded_checkins,
            unmapped_checkins=unmapped_checkins,
        )
        return

    if work_date.weekday() == 5:
        saturday_end = datetime.combine(
            work_date,
            _time_value(settings.saturday_overtime_after),
        )
        if shift_end.date() > work_date:
            saturday_end = saturday_end + timedelta(days=1)
        shift_end = min(shift_end, saturday_end)

    is_holiday = _is_holiday(
        employee_doc,
        shift_name,
        work_date,
        settings.holiday_list,
    )
    if "Overtime Override" in exceptions:
        overtime_minutes = int(exceptions["Overtime Override"] or 0)
    else:
        overtime_minutes = 0
        if complete_punches:
            overtime_minutes = max(
                int(
                    (
                        last_out - max(first_in, shift_end)
                    ).total_seconds()
                    // 60
                ),
                0,
            )

    if is_holiday:
        metrics["holiday_overtime_minutes"] += overtime_minutes
    elif work_date.weekday() in (5, 6):
        metrics["weekend_overtime_minutes"] += overtime_minutes
    else:
        metrics["normal_overtime_minutes"] += overtime_minutes

    if (
        not is_holiday
        and work_date.weekday() != 6
        and "Late Arrival" not in exceptions
        and "Both Late and Early" not in exceptions
    ):
        grace_end = shift_start + timedelta(minutes=int(settings.late_grace_minutes or 0))
        metrics["late_minutes"] += max(
            int((first_in - grace_end).total_seconds() // 60),
            0,
        )

    if not complete_punches:
        metrics["incomplete_log_days"] += 1
    elif (
        not is_holiday
        and work_date.weekday() != 6
        and "Early Departure" not in exceptions
        and "Both Late and Early" not in exceptions
    ):
        metrics["early_departure_minutes"] += max(
            int((shift_end - last_out).total_seconds() // 60),
            0,
        )

    day_overtime = (
        metrics["normal_overtime_minutes"] - before_normal_ot
        + metrics["weekend_overtime_minutes"] - before_weekend_ot
        + metrics["holiday_overtime_minutes"] - before_holiday_ot
    )
    _append_daily_punch(
        metrics,
        work_date,
        shift_name,
        first_in,
        last_out if complete_punches else None,
        len(timestamps),
        duration_minutes,
        day_overtime,
        metrics["late_minutes"] - before_late,
        not complete_punches,
        metrics["early_departure_minutes"] - before_early,
        shift_start=shift_start,
        shift_end=shift_end,
        shift_source=shift_source,
        is_holiday=is_holiday,
        checkin_shift=checkin_shift_name,
        excluded_checkins=excluded_checkins,
        unmapped_checkins=unmapped_checkins,
    )


def _append_daily_punch(
    metrics,
    work_date,
    shift_name,
    first_punch,
    last_punch,
    punch_count,
    worked_minutes,
    overtime_minutes,
    late_minutes,
    incomplete,
    early_departure_minutes=0,
    shift_start=None,
    shift_end=None,
    shift_source=None,
    is_holiday=False,
    checkin_shift=None,
    excluded_checkins=0,
    unmapped_checkins=0,
):
    metrics["daily_punches"].append(
        {
            "attendance_date": str(work_date),
            "shift": shift_name,
            "checkin_shift": checkin_shift,
            "shift_source": shift_source,
            "shift_start": (
                shift_start.isoformat(sep=" ", timespec="seconds")
                if shift_start
                else None
            ),
            "shift_end": (
                shift_end.isoformat(sep=" ", timespec="seconds")
                if shift_end
                else None
            ),
            "first_punch": first_punch.strftime("%H:%M:%S"),
            "last_punch": (
                last_punch.strftime("%H:%M:%S")
                if last_punch
                else None
            ),
            "punch_count": punch_count,
            "worked_hours": round(worked_minutes / 60, 3),
            "overtime_hours": round(overtime_minutes / 60, 3),
            "late_minutes": late_minutes,
            "early_departure_minutes": early_departure_minutes,
            "incomplete": bool(incomplete),
            "is_holiday": bool(is_holiday),
            "excluded_checkins": excluded_checkins,
            "unmapped_checkins": unmapped_checkins,
        }
    )


def _add_attendance_status_metrics(
    metrics: dict,
    employee: str,
    start_date,
    end_date,
    settings,
    physical_punch_dates,
):
    approved_leave_dates = _approved_leave_dates(
        employee,
        start_date,
        end_date,
        settings,
    )
    for _attendance_date, leave in approved_leave_dates.items():
        metrics[leave["metric"]] += leave["days"]

    attendance_meta = frappe.get_meta("Attendance")
    fields = ["attendance_date", "status"]
    if attendance_meta.has_field("leave_type"):
        fields.append("leave_type")
    records = frappe.get_all(
        "Attendance",
        filters={
            "employee": employee,
            "attendance_date": ["between", [start_date, end_date]],
            "docstatus": 1,
        },
        fields=fields,
        limit_page_length=0,
    )

    employee_doc = frappe.get_cached_doc("Employee", employee)
    for record in records:
        attendance_date = getdate(record.attendance_date)
        shift_name = (
            _shift_for_employee(employee, attendance_date)
            or employee_doc.default_shift
        )
        is_holiday = _is_holiday(
            employee_doc,
            shift_name,
            attendance_date,
            settings.holiday_list,
        )
        if (
            attendance_date not in approved_leave_dates
            and count_payroll_absence(
                record.status,
                has_physical_punch=(
                    attendance_date in physical_punch_dates
                ),
                is_sunday=attendance_date.weekday() == 6,
                is_holiday=is_holiday,
            )
        ):
            metrics["absent_days"] += 1


def _approved_leave_dates(employee: str, start_date, end_date, settings) -> dict:
    leave_map = {
        settings.get(fieldname): metric
        for fieldname, metric in LEAVE_KEYS.items()
        if settings.get(fieldname)
    }
    if not leave_map:
        return {}

    applications = frappe.get_all(
        "Leave Application",
        filters={
            "employee": employee,
            "docstatus": 1,
            "status": "Approved",
            "from_date": ["<=", end_date],
            "to_date": [">=", start_date],
            "leave_type": ["in", list(leave_map)],
        },
        fields=[
            "leave_type",
            "from_date",
            "to_date",
            "half_day",
            "half_day_date",
        ],
        limit_page_length=0,
    )
    employee_doc = frappe.get_cached_doc("Employee", employee)
    approved = {}
    for application in applications:
        current = max(getdate(application.from_date), getdate(start_date))
        last = min(getdate(application.to_date), getdate(end_date))
        while current <= last:
            shift_name = _shift_for_employee(employee, current) or employee_doc.default_shift
            if current.weekday() != 6 and not _is_holiday(
                employee_doc,
                shift_name,
                current,
                settings.holiday_list,
            ):
                days = (
                    0.5
                    if application.half_day
                    and application.half_day_date
                    and getdate(application.half_day_date) == current
                    else 1.0
                )
                approved[current] = {
                    "metric": leave_map[application.leave_type],
                    "days": days,
                }
            current += timedelta(days=1)
    return approved


def _approved_exceptions(employee: str, start_date, end_date) -> dict:
    result = defaultdict(dict)
    records = frappe.get_all(
        "Biplous Attendance Exception",
        filters={
            "employee": employee,
            "attendance_date": ["between", [start_date, end_date]],
            "docstatus": 1,
        },
        fields=["attendance_date", "exception_type", "approved_overtime_minutes"],
        limit_page_length=0,
    )
    for record in records:
        result[getdate(record.attendance_date)][record.exception_type] = (
            record.approved_overtime_minutes
        )
    return result


def _shift_for_employee(employee: str, work_date: date) -> str | None:
    rows = frappe.db.sql(
        """
        SELECT shift_type
        FROM `tabShift Assignment`
        WHERE employee = %s
          AND docstatus = 1
          AND start_date <= %s
          AND (end_date IS NULL OR end_date >= %s)
        ORDER BY start_date DESC, creation DESC
        LIMIT 1
        """,
        (employee, work_date, work_date),
    )
    return rows[0][0] if rows else None


def _shift_window(shift_name: str | None, work_date: date):
    if not shift_name:
        return None, None
    values = frappe.db.get_value(
        "Shift Type",
        shift_name,
        ["start_time", "end_time"],
        as_dict=True,
    )
    if not values:
        return None, None
    start = datetime.combine(work_date, _time_value(values.start_time))
    end = datetime.combine(work_date, _time_value(values.end_time))
    if end <= start:
        end += timedelta(days=1)
    return start, end


def _is_holiday(employee_doc, shift_name, work_date: date, fallback_holiday_list):
    holiday_list = None
    if shift_name:
        holiday_list = frappe.db.get_value("Shift Type", shift_name, "holiday_list")
    holiday_list = (
        holiday_list
        or employee_doc.holiday_list
        or fallback_holiday_list
        or frappe.db.get_value("Company", employee_doc.company, "default_holiday_list")
    )
    return bool(
        holiday_list
        and frappe.db.exists(
            "Holiday",
            {"parent": holiday_list, "holiday_date": work_date},
        )
    )


def _datetime_or_none(value):
    return get_datetime(value) if value else None


def _time_value(value) -> time:
    if isinstance(value, time):
        return value
    if isinstance(value, timedelta):
        seconds = int(value.total_seconds()) % 86_400
        return time(seconds // 3600, (seconds % 3600) // 60, seconds % 60)
    text = str(value or "00:00:00").split(".")[0]
    return datetime.strptime(text, "%H:%M:%S").time()
