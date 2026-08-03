from decimal import Decimal
from unittest import TestCase

from biplous_payroll.taxes import (
    annual_lst,
    hours_from_minutes,
    loan_installment,
    nssf_contributions,
    nonresident_paye,
    resident_paye,
)


class TestUgandaPayrollRules(TestCase):
    def test_resident_paye_boundaries(self):
        self.assertEqual(resident_paye(235_000), Decimal("0"))
        self.assertEqual(resident_paye(335_000), Decimal("10000"))
        self.assertEqual(resident_paye(410_000), Decimal("25000"))
        self.assertEqual(resident_paye(500_000), Decimal("52000"))
        self.assertEqual(resident_paye(15_000_000), Decimal("4902000"))

    def test_nonresident_paye_boundaries(self):
        self.assertEqual(nonresident_paye(200_000), Decimal("20000"))
        self.assertEqual(nonresident_paye(335_000), Decimal("33500"))
        self.assertEqual(nonresident_paye(410_000), Decimal("48500"))
        self.assertEqual(nonresident_paye(15_000_000), Decimal("4925500"))

    def test_lst_bands(self):
        self.assertEqual(annual_lst(100_000), Decimal("0"))
        self.assertEqual(annual_lst(100_001), Decimal("5000"))
        self.assertEqual(annual_lst(450_000), Decimal("30000"))
        self.assertEqual(annual_lst(1_000_001), Decimal("100000"))

    def test_loan_cycles(self):
        self.assertEqual(loan_installment(1_200_000, 12), Decimal("100000"))
        self.assertEqual(loan_installment(500_000, 3), Decimal("166667"))
        with self.assertRaises(ValueError):
            loan_installment(500_000, 13)

    def test_nssf_employee_employer_and_total(self):
        result = nssf_contributions(1_000_000, 5, 10)
        self.assertEqual(result["employee"], Decimal("50000"))
        self.assertEqual(result["employer"], Decimal("100000"))
        self.assertEqual(result["total"], Decimal("150000"))

    def test_minute_conversion(self):
        self.assertEqual(hours_from_minutes(105), Decimal("1.7500"))
