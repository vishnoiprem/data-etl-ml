"""The reports the credit officer and the model owner read."""

from __future__ import annotations

from credit_scoring_model import (
    Borrower,
    Financials,
    Industry,
    monitor_population,
    render_monitoring,
    render_queue,
    render_result,
    score_borrower,
)


def a_borrower(**kwargs) -> Borrower:
    defaults = dict(company_id="SME-001", trading_name="Test Company")
    defaults.update(kwargs)
    return Borrower(**defaults)


def a_strong_borrower(**kwargs) -> Borrower:
    defaults = dict(
        company_id="SME-001",
        trading_name="Strong Company",
        industry=Industry.TECHNOLOGY,
        years_trading_numeric=15.0,
        is_related_to_existing_lender=True,
        financials=Financials(
            revenue=1_000_000,
            profit=200_000,
            total_assets=800_000,
            total_debt=100_000,
            cash=100_000,
            interest_charged=20_000,
            depreciation=40_000,
        ),
        requested_amount=100_000,
    )
    defaults.update(kwargs)
    return Borrower(**defaults)


class TestRenderResult:
    def test_the_report_names_the_borrower_and_the_score(self):
        report = render_result(score_borrower(a_strong_borrower()))
        assert "SME-001" in report
        assert "Score" in report
        assert "CREDIT SCORING RESULT" in report

    def test_the_report_shows_the_probability_of_default(self):
        report = render_result(score_borrower(a_strong_borrower()))
        assert "Probability of default" in report

    def test_the_report_shows_the_requested_amount(self):
        report = render_result(score_borrower(a_strong_borrower()))
        assert "Requested" in report

    def test_a_shortfall_is_reported(self):
        report = render_result(score_borrower(a_strong_borrower(requested_amount=5_000_000)))
        assert "Shortfall" in report
        assert "SHORTER THAN THE REQUEST" in report

    def test_no_shortfall_section_when_the_request_fits(self):
        report = render_result(score_borrower(a_strong_borrower(requested_amount=10_000)))
        assert "SHORTER THAN THE REQUEST" not in report

    def test_a_decline_is_headed_differently(self):
        borrower = a_borrower(
            financials=Financials(
                revenue=100_000,
                total_assets=100_000,
                total_debt=99_000,
                profit=1_000,
                interest_charged=50_000,
            )
        )
        report = render_result(score_borrower(borrower))
        assert "WHAT WOULD HAVE TO CHANGE" in report
        assert "WHAT HAS TO BE TRUE OF THE FACILITY" not in report

    def test_every_factor_is_shown(self):
        report = render_result(score_borrower(a_strong_borrower()))
        for factor in ("leverage", "coverage", "margin", "trading_history"):
            assert factor in report

    def test_a_clean_borrower_says_so(self):
        report = render_result(score_borrower(a_strong_borrower()))
        assert "No weak factors" in report


class TestRenderQueue:
    def test_the_book_is_ordered_by_seriousness(self):
        weak = a_borrower(
            company_id="WEAK",
            financials=Financials(
                revenue=100_000, total_assets=100_000, total_debt=99_000
            ),
        )
        strong = a_strong_borrower(company_id="STRONG")
        report = render_queue([score_borrower(strong), score_borrower(weak)])
        assert report.index("WEAK") < report.index("STRONG")

    def test_a_higher_score_in_a_worse_band_still_goes_first(self):
        # The order is by how much the file needs attention, not by the
        # score. A referral is a bigger job for the officer than an
        # acceptance, whatever the two scored.
        #
        # The two borrowers here are chosen so that the score sort and
        # the band sort disagree: the referred borrower scores higher
        # than the one that is merely accepted with conditions.
        referred = a_borrower(
            company_id="REFERRED",
            industry=Industry.TECHNOLOGY,
            years_trading_numeric=4.0,
            financials=Financials(
                revenue=1_000_000,
                profit=70_000,
                total_assets=1_000_000,
                total_debt=500_000,
                interest_charged=25_000,
                depreciation=20_000,
            ),
        )
        conditional = a_borrower(
            company_id="CONDITIONAL",
            industry=Industry.CONSTRUCTION,
            years_trading_numeric=4.0,
            financials=Financials(
                revenue=1_000_000,
                profit=80_000,
                total_assets=1_000_000,
                total_debt=700_000,
                interest_charged=60_000,
                depreciation=40_000,
            ),
        )
        referred_result = score_borrower(referred)
        conditional_result = score_borrower(conditional)
        assert referred_result.score > conditional_result.score

        report = render_queue([conditional_result, referred_result])
        assert report.index("REFERRED") < report.index("CONDITIONAL")

    def test_every_borrower_appears(self):
        results = [
            score_borrower(a_strong_borrower(company_id="SME-001")),
            score_borrower(a_strong_borrower(company_id="SME-002")),
        ]
        report = render_queue(results)
        assert "SME-001" in report
        assert "SME-002" in report


class TestRenderMonitoring:
    def test_the_report_names_the_run_date(self):
        population = {"leverage": [float(i) for i in range(20)]}
        report = monitor_population(population, population, run_date="2026-11-30")
        rendered = render_monitoring(report)
        assert "2026-11-30" in rendered

    def test_the_report_says_the_model_is_still_calibrated(self):
        population = {"leverage": [float(i) for i in range(20)]}
        report = monitor_population(population, population)
        rendered = render_monitoring(report)
        assert "STILL CALIBRATED" in rendered

    def test_the_report_flags_a_model_that_needs_attention(self):
        baseline = {"leverage": [float(i) for i in range(20)]}
        current = {"leverage": [float(i) + 10 for i in range(20)]}
        report = monitor_population(baseline, current)
        rendered = render_monitoring(report)
        assert "NEEDS ATTENTION" in rendered
