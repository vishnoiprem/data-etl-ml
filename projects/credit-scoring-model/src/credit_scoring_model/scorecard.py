"""The scorecard.

A scorecard is a set of factors, each split into bands, each band
worth points. A borrower's facts put them in one band per factor, and
the points add up.

Points go UP for good and DOWN for bad, and the score is the sum. A
strong borrower on every factor scores high; a weak one scores low.
The score is then mapped onto a grade, and the grade onto a decision.

The bands are the model's judgement, written down so that it can be
challenged. "Leverage above 100% is 0 points" is an argument anyone
can have an opinion about; a score is not.

Numeric factors -- leverage, coverage, margin, trading history -- are
looked up by value. Category factors -- sector risk -- are looked up
by name, because a sector is not a ratio and there is no threshold to
fall either side of.
"""

from __future__ import annotations

from .model import CategoryBand, Scorecard, ScorecardBand


#: The standard SME scorecard.
#:
#: The points are calibrated so that a company with average leverage,
#: average cover, average margin, a few years trading, a low risk
#: sector and full documentation lands near the calibration score of
#: 400.
DEFAULT_SCORECARD = Scorecard(
    name="SME lending scorecard",
    bands={
        "leverage": (
            ScorecardBand(
                name="leverage",
                low=0.0,
                high=0.25,
                points=90,
                description="Debt is a quarter of the balance sheet or less",
            ),
            ScorecardBand(
                name="leverage",
                low=0.25,
                high=0.5,
                points=65,
                description="Debt is between a quarter and a half of the assets",
            ),
            ScorecardBand(
                name="leverage",
                low=0.5,
                high=0.75,
                points=35,
                description="Debt is between a half and three quarters of the assets",
            ),
            ScorecardBand(
                name="leverage",
                low=0.75,
                high=1.0,
                points=10,
                description="Debt is over three quarters of the assets",
            ),
            ScorecardBand(
                name="leverage",
                low=1.0,
                high=float("inf"),
                points=0,
                description="The assets do not cover the debt",
            ),
        ),
        "coverage": (
            ScorecardBand(
                name="coverage",
                low=6.0,
                high=float("inf"),
                points=90,
                description="Earnings cover the interest more than six times",
            ),
            ScorecardBand(
                name="coverage",
                low=3.0,
                high=6.0,
                points=70,
                description="Earnings cover the interest three to six times",
            ),
            ScorecardBand(
                name="coverage",
                low=1.5,
                high=3.0,
                points=45,
                description="Earnings cover the interest one and a half to three times",
            ),
            ScorecardBand(
                name="coverage",
                low=1.0,
                high=1.5,
                points=20,
                description="Earnings barely cover the interest",
            ),
            ScorecardBand(
                name="coverage",
                low=0.0,
                high=1.0,
                points=0,
                description="Earnings do not cover the interest",
            ),
        ),
        "margin": (
            ScorecardBand(
                name="margin",
                low=0.15,
                high=float("inf"),
                points=80,
                description="Profit margin of 15% or better",
            ),
            ScorecardBand(
                name="margin",
                low=0.08,
                high=0.15,
                points=60,
                description="Profit margin between 8% and 15%",
            ),
            ScorecardBand(
                name="margin",
                low=0.03,
                high=0.08,
                points=35,
                description="Profit margin between 3% and 8%",
            ),
            ScorecardBand(
                name="margin",
                low=0.0,
                high=0.03,
                points=10,
                description="Profit margin under 3%",
            ),
            ScorecardBand(
                name="margin",
                low=float("-inf"),
                high=0.0,
                points=0,
                description="The business is not making a profit",
            ),
        ),
        "trading_history": (
            ScorecardBand(
                name="trading_history",
                low=10.0,
                high=float("inf"),
                points=90,
                description="Trading for ten years or more",
            ),
            ScorecardBand(
                name="trading_history",
                low=5.0,
                high=10.0,
                points=75,
                description="Trading for five to ten years",
            ),
            ScorecardBand(
                name="trading_history",
                low=3.0,
                high=5.0,
                points=55,
                description="Trading for three to five years",
            ),
            ScorecardBand(
                name="trading_history",
                low=1.0,
                high=3.0,
                points=30,
                description="Trading for one to three years",
            ),
            ScorecardBand(
                name="trading_history",
                low=0.0,
                high=1.0,
                points=0,
                description="Trading for less than a year",
            ),
        ),
        "documentation": (
            ScorecardBand(
                name="documentation",
                low=4.0,
                high=5.0,
                points=70,
                description=(
                    "Audited accounts, cash flow statements, management "
                    "accounts and trade references"
                ),
            ),
            ScorecardBand(
                name="documentation",
                low=3.0,
                high=4.0,
                points=50,
                description="Most of the documentation is in place",
            ),
            ScorecardBand(
                name="documentation",
                low=2.0,
                high=3.0,
                points=30,
                description="Only two pieces of documentation are in place",
            ),
            ScorecardBand(
                name="documentation",
                low=1.0,
                high=2.0,
                points=10,
                description="Only one piece of documentation is in place",
            ),
            ScorecardBand(
                name="documentation",
                low=0.0,
                high=1.0,
                points=0,
                description="No supporting documentation",
            ),
        ),
    },
    categories={
        "sector": (
            CategoryBand(
                key="low",
                points=80,
                description="Low risk sector",
            ),
            CategoryBand(
                key="medium",
                points=45,
                description="Medium risk sector",
            ),
            CategoryBand(
                key="high",
                points=10,
                description="High risk sector",
            ),
        ),
    },
)
