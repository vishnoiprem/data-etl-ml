"""Watching the population the model is scoring.

A credit model is calibrated on a population. Score the same business
a year later and it is a different population -- the economy moved,
the bank's book grew, the sector mix shifted -- and the score the model
produces no longer means what it meant.

The check is the Population Stability Index. It compares the
distribution of a feature across two populations and says how much it
moved. The standard reading is:

- below 0.10, stable;
- 0.10 to 0.25, moderate shift, worth a look;
- above 0.25, significant, the model needs revisiting.

The important thing about PSI is that it is a *leading* indicator. It
does not wait for the losses. A model can be perfectly accurate this
month and completely wrong next year because the population it is
scoring has moved underneath it, and the only way to see that is to
compare the distribution of the inputs against the baseline.

This module takes two sets of feature values -- the baseline the model
was built on and the current population -- and reports the shift.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Sequence

from .model import MonitoringReport, PsiResult, StabilityBand


#: The feature values the model reads.
#:
#: The mapping is from a feature name to the function that pulls the
#: value out of a borrower. The monitoring works on whatever the
#: caller hands it, so a bank's existing extraction can be used instead
#: by passing numbers in directly.
FEATURE_EXTRACTORS = {
    "leverage": lambda b: b.financials.debt_to_assets,
    "coverage": lambda b: b.financials.interest_cover,
    "margin": lambda b: b.financials.gross_margin,
    "trading_history": lambda b: b.years_trading_numeric,
    "documentation": lambda b: float(
        sum(
            [
                b.has_audited_accounts,
                b.has_cash_flow_statements,
                b.has_management_accounts,
                b.has_trade_references,
            ]
        )
    ),
}


@dataclass(frozen=True)
class PsiPolicy:
    """When a shift is worth worrying about."""

    #: Below this, the population has not moved enough to matter.
    stable_below: float = 0.10

    #: Above this, the model needs revisiting.
    significant_above: float = 0.25

    #: The number of buckets the distribution is cut into.
    bins: int = 10

    #: The smallest share of the population a bin may hold.
    #:
    #: A bin with almost nothing in it produces an infinite PSI when
    #: the current population fills it, which is a false alarm dressed
    #: up as a finding. Empty bins in the baseline are merged into
    #: their neighbour.
    min_bin_share: float = 0.01

    def band_for(self, psi: float) -> str:
        """The band a PSI falls into."""
        if psi < self.stable_below:
            return StabilityBand.STABLE
        if psi < self.significant_above:
            return StabilityBand.MODERATE
        return StabilityBand.SIGNIFICANT


def _quantile_edges(values: Sequence[float], bins: int) -> list[float]:
    """The bin edges, cut at the baseline's own quantiles.

    The edges come from the baseline population rather than from a
    fixed scale. A leverage ratio between 0 and 1 is a different thing
    from a trading history measured in years, and the model should not
    have to be told which is which.
    """
    ordered = sorted(values)
    edges: list[float] = []
    for index in range(1, bins):
        position = (len(ordered) - 1) * index / bins
        lower = math.floor(position)
        upper = math.ceil(position)
        if lower == upper:
            edge = ordered[lower]
        else:
            weight = position - lower
            edge = ordered[lower] * (1 - weight) + ordered[upper] * weight
        if not edges or edge > edges[-1]:
            edges.append(edge)
    return edges


def _bin_index(value: float, edges: Sequence[float]) -> int:
    """Which bin a value falls into."""
    for index, edge in enumerate(edges):
        if value < edge:
            return index
    return len(edges)


def _shares(
    values: Sequence[float], edges: Sequence[float]
) -> list[tuple[float, float, float]]:
    """The share of the population in each bin.

    Each bin is (low, high, share). The last bin runs to infinity
    because the top of the distribution has no natural end.

    Both populations are binned against the same edges, so the two
    lists line up position for position. Any folding of empty bins
    happens afterwards, once, in one place, so that the two
    populations cannot end up with different shapes.
    """
    count = len(edges) + 1
    totals = [0] * count
    for value in values:
        totals[_bin_index(value, edges)] += 1

    total = len(values)
    if total == 0:
        return []

    bins: list[tuple[float, float, float]] = []
    for index in range(count):
        low = edges[index - 1] if index > 0 else float("-inf")
        high = edges[index] if index < len(edges) else float("inf")
        bins.append((low, high, totals[index] / total))
    return bins


def _merge_empty(
    baseline: list[tuple[float, float, float]],
    current: list[tuple[float, float, float]],
) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]]]:
    """Merge bins that are empty in either population.

    A bin with nothing in the baseline and a lot in the current
    population gives an infinite PSI. The bin is real -- the population
    has moved into it -- but the measure cannot be computed against a
    baseline share of zero. The standard treatment is to merge it with
    its neighbour and report the shift on the merged bin.

    The merge has to be symmetric. If a bin is empty in one population
    and not in the other, both populations have to be merged over the
    same pair of bins, otherwise the shares get compared across
    different ranges and the measure is wrong rather than merely
    imprecise.
    """
    merged_baseline: list[tuple[float, float, float]] = []
    merged_current: list[tuple[float, float, float]] = []

    index = 0
    while index < len(baseline):
        low, high, baseline_share = baseline[index]
        _, current_high, current_share = current[index]

        if baseline_share <= 0.0 or current_share <= 0.0:
            # This bin is empty on one side. Pull the next one in as
            # well, so the merged bin covers the same range of values
            # in both populations.
            if index + 1 < len(baseline):
                next_low, next_high, next_baseline_share = baseline[index + 1]
                _, _, next_current_share = current[index + 1]
                high = next_high
                baseline_share += next_baseline_share
                current_share += next_current_share
                current_high = next_high
                index += 2
            else:
                index += 1

            if merged_baseline:
                previous_low, previous_high, previous_share = merged_baseline[-1]
                merged_baseline[-1] = (
                    previous_low,
                    high,
                    previous_share + baseline_share,
                )
                previous_current_low, _, previous_current_share = merged_current[-1]
                merged_current[-1] = (
                    previous_current_low,
                    current_high,
                    previous_current_share + current_share,
                )
                continue

        merged_baseline.append((low, high, baseline_share))
        merged_current.append((low, current_high, current_share))
        index += 1

    return merged_baseline, merged_current


def population_stability_index(
    baseline: Sequence[float],
    current: Sequence[float],
    policy: PsiPolicy | None = None,
    feature: str = "population",
) -> PsiResult:
    """How far the current population has moved from the baseline.

    The PSI is the sum, over the bins, of the difference in shares
    multiplied by the logarithm of the ratio of the shares. A bin that
    holds the same share in both populations contributes nothing. A bin
    that holds ten times the share contributes a lot.
    """
    if policy is None:
        policy = PsiPolicy()

    if not baseline or not current:
        return PsiResult(
            feature=feature,
            psi=0.0,
            band=StabilityBand.STABLE,
            detail="No population to compare.",
        )

    edges = _quantile_edges(baseline, policy.bins)
    baseline_bins = _shares(baseline, edges)
    current_bins = _shares(current, edges)

    if not baseline_bins or not current_bins:
        return PsiResult(
            feature=feature,
            psi=0.0,
            band=StabilityBand.STABLE,
            detail="No population to compare.",
        )

    baseline_bins, current_bins = _merge_empty(baseline_bins, current_bins)

    psi = 0.0
    for (_, _, baseline_share), (_, _, current_share) in zip(
        baseline_bins, current_bins
    ):
        if baseline_share <= 0.0 or current_share <= 0.0:
            continue
        psi += (current_share - baseline_share) * math.log(
            current_share / baseline_share
        )

    psi = round(abs(psi), 6)
    band = policy.band_for(psi)

    if band == StabilityBand.STABLE:
        detail = (
            f"The population has not moved: PSI {psi:.3f}, below the "
            f"{policy.stable_below:.2f} threshold."
        )
    elif band == StabilityBand.MODERATE:
        detail = (
            f"The population has shifted moderately: PSI {psi:.3f}, above the "
            f"{policy.stable_below:.2f} threshold. The score still means what it "
            f"meant, but the reason to look is now recorded."
        )
    else:
        detail = (
            f"The population has shifted significantly: PSI {psi:.3f}, above the "
            f"{policy.significant_above:.2f} threshold. The model has to be "
            f"recalibrated before its scores are used again."
        )

    return PsiResult(
        feature=feature,
        psi=psi,
        band=band,
        detail=detail,
        baseline_bins=tuple(baseline_bins),
        current_bins=tuple(current_bins),
    )


def monitor_population(
    baseline: dict[str, Sequence[float]],
    current: dict[str, Sequence[float]],
    policy: PsiPolicy | None = None,
    features: Iterable[str] | None = None,
    run_date: str = "",
) -> MonitoringReport:
    """Watch every feature and report the ones that have moved.

    The baseline and the current population are given as mappings from
    feature name to the values observed. A feature in the baseline but
    not in the current population has vanished, which is itself a
    shift worth reporting -- but only if the population is empty, so
    it is noted rather than measured.
    """
    if policy is None:
        policy = PsiPolicy()

    names = list(features) if features is not None else list(baseline.keys())

    results: list[PsiResult] = []
    notes: list[str] = []

    for name in names:
        if name not in current:
            notes.append(f"{name}: the feature is no longer being collected.")
            continue
        results.append(
            population_stability_index(
                baseline[name], current[name], policy, feature=name
            )
        )

    breached = [r for r in results if not r.is_stable]
    significant = [r for r in results if r.is_significant]

    if significant:
        notes.append(
            f"{len(significant)} feature(s) have shifted enough that the model "
            f"needs recalibrating: "
            f"{', '.join(r.feature for r in significant)}."
        )
    elif breached:
        notes.append(
            f"{len(breached)} feature(s) have shifted moderately and should be "
            f"watched: {', '.join(r.feature for r in breached)}."
        )
    else:
        notes.append("Every feature is stable. The model is still calibrated.")

    return MonitoringReport(
        run_date=run_date,
        features_checked=len(results),
        results=results,
        breached=breached,
        notes=notes,
    )
