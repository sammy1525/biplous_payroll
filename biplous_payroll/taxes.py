from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


MONEY = Decimal("1")


def decimal_value(value) -> Decimal:
    if value in (None, ""):
        return Decimal("0")
    return Decimal(str(value))


def money(value) -> Decimal:
    return decimal_value(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def resident_paye(chargeable_income) -> Decimal:
    income = max(decimal_value(chargeable_income), Decimal("0"))
    if income <= 235_000:
        tax = Decimal("0")
    elif income <= 335_000:
        tax = (income - 235_000) * Decimal("0.10")
    elif income <= 410_000:
        tax = 10_000 + (income - 335_000) * Decimal("0.20")
    elif income <= 10_000_000:
        tax = 25_000 + (income - 410_000) * Decimal("0.30")
    else:
        tax = (
            25_000
            + (income - 410_000) * Decimal("0.30")
            + (income - 10_000_000) * Decimal("0.10")
        )
    return money(tax)


def nonresident_paye(chargeable_income) -> Decimal:
    income = max(decimal_value(chargeable_income), Decimal("0"))
    if income <= 335_000:
        tax = income * Decimal("0.10")
    elif income <= 410_000:
        tax = 33_500 + (income - 335_000) * Decimal("0.20")
    elif income <= 10_000_000:
        tax = 48_500 + (income - 410_000) * Decimal("0.30")
    else:
        tax = (
            48_500
            + (income - 410_000) * Decimal("0.30")
            + (income - 10_000_000) * Decimal("0.10")
        )
    return money(tax)


def calculate_paye(chargeable_income, residency: str = "Resident") -> Decimal:
    if (residency or "Resident").strip().lower() == "non-resident":
        return nonresident_paye(chargeable_income)
    return resident_paye(chargeable_income)


def annual_lst(monthly_income) -> Decimal:
    income = max(decimal_value(monthly_income), Decimal("0"))
    bands = (
        (100_000, 0),
        (200_000, 5_000),
        (300_000, 10_000),
        (400_000, 20_000),
        (500_000, 30_000),
        (600_000, 40_000),
        (700_000, 60_000),
        (800_000, 70_000),
        (900_000, 80_000),
        (1_000_000, 90_000),
    )
    for upper_limit, tax in bands:
        if income <= upper_limit:
            return Decimal(tax)
    return Decimal("100000")


def nssf_contributions(
    gross_monthly_wage,
    employee_rate=5,
    employer_rate=10,
) -> dict:
    gross = max(decimal_value(gross_monthly_wage), Decimal("0"))
    employee = money(
        gross * decimal_value(employee_rate) / Decimal("100")
    )
    employer = money(
        gross * decimal_value(employer_rate) / Decimal("100")
    )
    return {
        "employee": employee,
        "employer": employer,
        "total": money(employee + employer),
    }


def loan_installment(original_amount, cycles: int) -> Decimal:
    if not 1 <= int(cycles) <= 12:
        raise ValueError("Loan cycles must be between 1 and 12")
    return money(decimal_value(original_amount) / int(cycles))


def hours_from_minutes(minutes) -> Decimal:
    return (decimal_value(minutes) / Decimal("60")).quantize(
        Decimal("0.0001"),
        rounding=ROUND_HALF_UP,
    )
