"""
pipeline.py -- run the whole review.
"""

from __future__ import annotations

from .analyse import analyse
from .model import ContractReview, Playbook, Position
from .playbook import supplier_playbook, supplier_positions


def run(
    text: str,
    playbook: Playbook | None = None,
    positions: dict | None = None,
) -> ContractReview:
    """Review a contract.

    Args:
        text: The contract text.
        playbook: The rules to check it against. Defaults to the
            standard supplier playbook.
        positions: Your standard position on each clause type.
            Defaults to the standard supplier positions.

    Returns:
        The review.
    """
    if playbook is None:
        playbook = supplier_playbook()
    if positions is None:
        positions = supplier_positions() if playbook.party.value == "supplier" else {}

    review = analyse(text, playbook, positions)

    if not text.strip():
        review.issues.append("the contract text is empty")
    elif len(text.strip()) < 500:
        review.issues.append(
            "the contract text is very short -- this may be an extract "
            "rather than the whole contract"
        )

    return review
