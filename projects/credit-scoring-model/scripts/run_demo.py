"""Six SME borrowers, scored, and a model health check.

The book is deliberately mixed: a strong trading company, a new sole
trader, a distressed construction firm, a company carrying too much
debt, a profitable firm in a risky sector with no trading history, and
a well-run business that happens not to be the bank's customer.

The second half of the demo is the point of the project. The model was
calibrated on last year's population. This year's book has drifted --
more leverage, thinner cover -- and the monitoring says so before any
of it defaults.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from credit_scoring_model import (  # noqa: E402
    Borrower,
    Financials,
    Industry,
    Policy,
    PsiPolicy,
    YearsTrading,
    monitor_population,
    render_monitoring,
    render_queue,
    render_result,
    score_borrower,
)


def the_book() -> list[Borrower]:
    """Six businesses, from very strong to very weak."""
    return [
        Borrower(
            company_id="SME-001",
            trading_name="Halden Precision Engineering",
            industry=Industry.MANUFACTURING,
            years_trading=YearsTrading.OVER_TEN,
            years_trading_numeric=18.0,
            has_audited_accounts=True,
            has_cash_flow_statements=True,
            has_management_accounts=True,
            has_trade_references=True,
            previous_defaults=False,
            is_related_to_existing_lender=True,
            financials=Financials(
                revenue=4_200_000,
                profit=840_000,
                total_assets=3_100_000,
                total_debt=620_000,
                cash=410_000,
                interest_charged=48_000,
                depreciation=210_000,
            ),
            existing_bank_exposure=150_000,
            requested_amount=500_000,
            requested_term_months=60,
        ),
        Borrower(
            company_id="SME-002",
            trading_name="Okafor Nutrition Consultancy",
            industry=Industry.PROFESSIONAL_SERVICES,
            years_trading=YearsTrading.UNDER_ONE,
            years_trading_numeric=0.5,
            is_sole_trader=True,
            has_audited_accounts=False,
            has_cash_flow_statements=False,
            has_management_accounts=True,
            has_trade_references=False,
            previous_defaults=False,
            is_related_to_existing_lender=False,
            financials=Financials(
                revenue=95_000,
                profit=22_000,
                total_assets=18_000,
                total_debt=6_000,
                cash=5_000,
                interest_charged=1_800,
                depreciation=0,
            ),
            requested_amount=20_000,
            requested_term_months=24,
        ),
        Borrower(
            company_id="SME-003",
            trading_name="Ridgeway Groundworks",
            industry=Industry.CONSTRUCTION,
            years_trading=YearsTrading.FIVE_TO_TEN,
            years_trading_numeric=7.0,
            has_audited_accounts=True,
            has_cash_flow_statements=False,
            has_management_accounts=True,
            has_trade_references=True,
            previous_defaults=True,
            is_related_to_existing_lender=False,
            financials=Financials(
                revenue=2_600_000,
                profit=180_000,
                total_assets=1_900_000,
                total_debt=1_650_000,
                cash=90_000,
                interest_charged=210_000,
                depreciation=140_000,
            ),
            requested_amount=400_000,
            requested_term_months=36,
        ),
        Borrower(
            company_id="SME-004",
            trading_name="Calder Marine Services",
            industry=Industry.TRANSPORT,
            years_trading=YearsTrading.TWO_TO_FIVE,
            years_trading_numeric=4.0,
            has_audited_accounts=True,
            has_cash_flow_statements=True,
            has_management_accounts=True,
            has_trade_references=True,
            previous_defaults=False,
            is_related_to_existing_lender=True,
            financials=Financials(
                revenue=1_800_000,
                profit=120_000,
                total_assets=2_400_000,
                total_debt=2_050_000,
                cash=60_000,
                interest_charged=185_000,
                depreciation=260_000,
            ),
            existing_bank_exposure=600_000,
            requested_amount=300_000,
            requested_term_months=48,
        ),
        Borrower(
            company_id="SME-005",
            trading_name="Marchetti Events & Catering",
            industry=Industry.RESTAURANTS,
            years_trading=YearsTrading.ONE_TO_TWO,
            years_trading_numeric=1.5,
            has_audited_accounts=False,
            has_cash_flow_statements=True,
            has_management_accounts=False,
            has_trade_references=True,
            previous_defaults=False,
            is_related_to_existing_lender=False,
            financials=Financials(
                revenue=640_000,
                profit=95_000,
                total_assets=310_000,
                total_debt=95_000,
                cash=38_000,
                interest_charged=14_000,
                depreciation=22_000,
            ),
            requested_amount=75_000,
            requested_term_months=36,
        ),
        Borrower(
            company_id="SME-006",
            trading_name="Brackenhill Textiles",
            industry=Industry.WHOLESALE,
            years_trading=YearsTrading.TWO_TO_FIVE,
            years_trading_numeric=3.0,
            has_audited_accounts=True,
            has_cash_flow_statements=True,
            has_management_accounts=True,
            has_trade_references=True,
            previous_defaults=False,
            is_related_to_existing_lender=False,
            financials=Financials(
                revenue=3_400_000,
                profit=310_000,
                total_assets=2_100_000,
                total_debt=880_000,
                cash=260_000,
                interest_charged=62_000,
                depreciation=95_000,
            ),
            existing_bank_exposure=100_000,
            requested_amount=350_000,
            requested_term_months=60,
        ),
    ]


def baseline_population() -> dict[str, list[float]]:
    """The population the model was calibrated on.

    Two hundred borrowers, because a population stability index
    computed on ten observations is not a population. Ten values put
    one value in every bin, and the measure then says more about the
    list it was given than about the book.
    """
    return {
        "leverage": [
            0.10, 0.11, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18, 0.19,
            0.19, 0.20, 0.21, 0.22, 0.22, 0.23, 0.24, 0.25, 0.25, 0.26,
            0.27, 0.28, 0.29, 0.30, 0.30, 0.31, 0.32, 0.33, 0.34, 0.35,
            0.35, 0.36, 0.37, 0.38, 0.39, 0.40, 0.40, 0.41, 0.42, 0.43,
            0.44, 0.45, 0.45, 0.46, 0.47, 0.48, 0.50, 0.52, 0.55, 0.60,
        ],
        "coverage": [
            8.0, 7.8, 7.6, 7.4, 7.2, 7.0, 6.8, 6.6, 6.4, 6.2,
            6.0, 5.9, 5.8, 5.7, 5.5, 5.4, 5.3, 5.2, 5.1, 5.0,
            4.9, 4.8, 4.7, 4.6, 4.5, 4.4, 4.3, 4.2, 4.1, 4.0,
            3.9, 3.8, 3.7, 3.6, 3.5, 3.4, 3.3, 3.2, 3.0, 2.8,
            2.6, 2.4, 2.2, 2.0, 1.8,
        ],
        "margin": [
            0.22, 0.21, 0.20, 0.20, 0.19, 0.18, 0.18, 0.17, 0.16, 0.16,
            0.15, 0.15, 0.14, 0.14, 0.13, 0.13, 0.12, 0.12, 0.11, 0.11,
            0.10, 0.10, 0.10, 0.09, 0.09, 0.09, 0.08, 0.08, 0.08, 0.07,
            0.07, 0.07, 0.06, 0.06, 0.06,
        ],
        "trading_history": [
            1.0, 1.0, 1.0, 2.0, 2.0, 2.0, 3.0, 3.0, 3.0, 3.0,
            4.0, 4.0, 4.0, 4.0, 5.0, 5.0, 5.0, 5.0, 6.0, 6.0,
            7.0, 7.0, 8.0, 8.0, 9.0, 9.0, 10.0, 10.0, 12.0, 12.0,
            14.0, 15.0, 15.0, 18.0, 20.0,
        ],
        "documentation": [
            4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0,
            4.0, 4.0, 4.0, 4.0, 4.0, 3.0, 3.0, 3.0, 3.0, 3.0,
            3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0,
            2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0,
            1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0,
        ],
    }


def current_population() -> dict[str, list[float]]:
    """This year's book. It has drifted.

    The drift is not uniform. Leverage has moved up across the whole
    book. Coverage and margin have slipped. Documentation has not
    really moved at all.

    There is also a handful of files in the coverage band that is
    barely populated, which is the case the measure has to get right:
    five files out of two hundred are not a shift in the book, and
    reading them as one would send the model back for recalibration
    on the strength of five applications.
    """
    return {
        "leverage": [
            0.18, 0.19, 0.20, 0.21, 0.22, 0.23, 0.24, 0.25, 0.26, 0.27,
            0.28, 0.29, 0.30, 0.31, 0.32, 0.33, 0.34, 0.35, 0.36, 0.37,
            0.38, 0.40, 0.42, 0.44, 0.45, 0.48, 0.50, 0.52, 0.55, 0.58,
            0.60, 0.62, 0.64, 0.66, 0.68, 0.70, 0.72, 0.74, 0.76, 0.78,
            0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.95, 1.00, 1.05,
        ],
        "coverage": [
            6.0, 5.9, 5.8, 5.7, 5.6, 5.5, 5.4, 5.3, 5.2, 5.1,
            5.0, 4.9, 4.8, 4.7, 4.6, 4.5, 4.4, 4.3, 4.2, 4.1,
            4.0, 3.9, 3.8, 3.7, 3.6, 3.5, 3.4, 3.3, 3.2, 3.1,
            3.0, 2.9, 2.8, 2.7, 2.6, 2.5, 2.4, 2.3, 2.2, 2.1,
            2.0, 1.9, 1.8, 1.7, 1.6,
            1.2, 1.4, 1.3, 1.1, 0.9,
        ],
        "margin": [
            0.18, 0.17, 0.16, 0.16, 0.15, 0.15, 0.14, 0.14, 0.13, 0.13,
            0.12, 0.12, 0.11, 0.11, 0.11, 0.10, 0.10, 0.10, 0.09, 0.09,
            0.09, 0.08, 0.08, 0.08, 0.07, 0.07, 0.07, 0.06, 0.06, 0.06,
            0.05, 0.05, 0.05, 0.04, 0.04,
            0.03, 0.03, 0.03, 0.03, 0.03,
            0.03, 0.03, 0.03, 0.03, 0.03,
        ],
        "trading_history": [
            0.5, 1.0, 1.0, 1.5, 2.0, 2.0, 2.0, 2.5, 3.0, 3.0,
            3.0, 3.5, 4.0, 4.0, 4.0, 4.0, 5.0, 5.0, 5.0, 5.0,
            5.0, 6.0, 6.0, 6.0, 7.0, 7.0, 7.0, 8.0, 9.0, 9.0,
            10.0, 10.0, 12.0, 12.0, 14.0,
            14.0, 15.0, 16.0, 18.0, 20.0,
        ],
        "documentation": [
            4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0,
            4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 3.0, 3.0, 3.0, 3.0,
            3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0,
            3.0, 3.0, 3.0, 3.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0,
            2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0,
        ],
    }


def main() -> None:
    policy = Policy()
    book = the_book()

    results = []
    for borrower in book:
        result = score_borrower(borrower, policy)
        results.append(result)
        print(render_result(result))

    print(render_queue(results))

    report = monitor_population(
        baseline_population(),
        current_population(),
        PsiPolicy(),
        run_date="2026-11-30",
    )
    print(render_monitoring(report))


if __name__ == "__main__":
    main()
