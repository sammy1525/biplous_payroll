from datetime import datetime
from decimal import Decimal
from unittest import TestCase

from biplous_payroll.rules import (
    COMPANY_HOURS_PER_DAY,
    COMPANY_WORKING_DAYS,
    allowance_workdays,
    annual_leave_amount,
    count_payroll_absence,
    daily_allowance,
    day_rate,
    direct_mid_month_pay,
    excel_mid_month_pay,
    late_arrival_deduction,
    mid_month_basic,
    mid_month_report_amounts,
    overtime_pay,
    paid_leave_amount,
    payable_overtime_minutes,
    time_deduction,
    worked_duration_minutes,
)


class TestBiplousPayrollRules(TestCase):
    def test_company_payroll_rate_is_fixed_at_26_days_and_8_hours(self):
        self.assertEqual(COMPANY_WORKING_DAYS, Decimal("26"))
        self.assertEqual(COMPANY_HOURS_PER_DAY, Decimal("8"))

    def test_ddamba_day_based_amounts_use_26_days(self):
        self.assertEqual(
            day_rate(375_000).quantize(Decimal("1")),
            Decimal("14423"),
        )
        self.assertEqual(paid_leave_amount(375_000, 1), Decimal("14423"))

    def test_ddamba_hourly_amounts_use_26_days_and_8_hours(self):
        self.assertEqual(overtime_pay(375_000, 60, 1), Decimal("1803"))

    def test_exact_minute_overtime(self):
        self.assertEqual(
            overtime_pay(2_080_000, 105, 2),
            Decimal("35000"),
        )

    def test_overtime_can_be_disabled_per_employee(self):
        self.assertEqual(
            payable_overtime_minutes(False, 240),
            0,
        )
        self.assertEqual(
            payable_overtime_minutes(True, 240),
            240,
        )

    def test_twenty_minute_grace_is_applied_before_deduction(self):
        # Attendance collection supplies only minutes beyond the grace.
        self.assertEqual(
            time_deduction(2_080_000, 15),
            Decimal("2500"),
        )

    def test_late_arrival_uses_fixed_26_day_8_hour_formula(self):
        self.assertEqual(
            late_arrival_deduction(375_000, 10),
            Decimal("300"),
        )

    def test_physical_day_allowance(self):
        self.assertEqual(daily_allowance(15_000, 11), Decimal("165000"))

    def test_hr_can_override_allowance_workdays(self):
        self.assertEqual(
            allowance_workdays(20, 17),
            Decimal("17"),
        )
        self.assertEqual(
            allowance_workdays(20, 0),
            Decimal("0"),
        )

    def test_allowance_workdays_fall_back_to_calculated_days(self):
        self.assertEqual(
            allowance_workdays(20, None),
            Decimal("20"),
        )
        self.assertEqual(
            allowance_workdays(20, -2),
            Decimal("0"),
        )

    def test_first_to_last_punch_worked_minutes(self):
        first_punch = datetime(2026, 6, 2, 8, 28)
        last_punch = datetime(2026, 6, 2, 18, 13)
        self.assertEqual(
            worked_duration_minutes(first_punch, last_punch),
            585,
        )

    def test_annual_leave_formula(self):
        self.assertEqual(
            annual_leave_amount(2_600_000, 7, 50_000, 21),
            Decimal("716667"),
        )

    def test_mid_month_basic(self):
        self.assertEqual(mid_month_basic(1_000_000, 40), Decimal("400000"))

    def test_direct_mid_month_formula(self):
        result = direct_mid_month_pay(
            basic_salary=605_000,
            food_allowance_per_day=5_000,
            transport_allowance_per_day=5_000,
        )
        self.assertEqual(
            result["mid_formula_total_money"],
            Decimal("845000"),
        )
        self.assertEqual(result["mid_month_40"], Decimal("338000"))
        self.assertEqual(
            result["mid_month_food_allowance"],
            Decimal("120000"),
        )
        self.assertEqual(
            result["mid_month_transport_allowance"],
            Decimal("120000"),
        )
        self.assertEqual(
            result["allowance_holdback"],
            Decimal("120000"),
        )
        self.assertEqual(
            result["actual_mid_month_pay"],
            Decimal("218000"),
        )

    def test_direct_mid_month_editable_allowance_days(self):
        result = direct_mid_month_pay(
            basic_salary=605_000,
            food_allowance_per_day=5_000,
            transport_allowance_per_day=5_000,
            allowance_days=10,
        )
        self.assertEqual(
            result["mid_formula_total_money"],
            Decimal("705000"),
        )
        self.assertEqual(
            result["actual_mid_month_pay"],
            Decimal("232000"),
        )

    def test_mid_month_report_payload_has_total_month_pay(self):
        advance = direct_mid_month_pay(
            basic_salary=605_000,
            food_allowance_per_day=5_000,
            transport_allowance_per_day=5_000,
        )
        result = mid_month_report_amounts(
            total_month_pay=845_000,
            overtime_pay_amount=0,
            leave_pay=0,
            absent_late_deduction=0,
            advance_amounts=advance,
        )
        self.assertEqual(result["total_month_pay"], Decimal("845000"))
        self.assertEqual(
            result["actual_mid_month_pay"],
            Decimal("218000"),
        )

    def test_excel_mid_month_jimmy_example(self):
        result = excel_mid_month_pay(
            Decimal("2308043.26923077"),
            Decimal("180000"),
            Decimal("180000"),
        )
        self.assertEqual(
            result["mid_month_40"], Decimal("923217")
        )
        self.assertEqual(
            result["allowance_holdback"], Decimal("180000")
        )
        self.assertEqual(
            result["actual_mid_month_pay"], Decimal("743217")
        )

    def test_punch_and_sunday_override_false_absence(self):
        self.assertFalse(
            count_payroll_absence(
                "Absent", has_physical_punch=True
            )
        )
        self.assertFalse(
            count_payroll_absence("Absent", is_sunday=True)
        )
        self.assertFalse(
            count_payroll_absence("Absent", is_holiday=True)
        )
        self.assertTrue(count_payroll_absence("Absent"))
