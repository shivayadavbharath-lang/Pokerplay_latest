"""PokerKit game definitions used by PokerPro Play.

PLO5 is a high-only five-card Omaha variant: it inherits PokerKit's
pot-limit Omaha betting and exact-two-hole/exact-three-board evaluator,
while increasing the private-card deal count to five. It is not Big O.
"""
from pokerkit import (
    Automation,
    Mode,
    NoLimitTexasHoldem,
    PotLimitOmahaHoldem,
)


class PotLimitOmahaHoldem5(PotLimitOmahaHoldem):
    """Five-card PLO high-only, using exactly 2 hole + 3 board cards."""

    hole_dealing_count = 5


AUTOMATIONS = (
    Automation.ANTE_POSTING,
    Automation.BET_COLLECTION,
    Automation.BLIND_OR_STRADDLE_POSTING,
    Automation.CARD_BURNING,
    Automation.HOLE_CARDS_SHOWING_OR_MUCKING,
    Automation.HAND_KILLING,
    Automation.CHIPS_PUSHING,
    Automation.CHIPS_PULLING,
)

GAME_CLASSES = {
    "TEXAS": NoLimitTexasHoldem,
    "PLO4": PotLimitOmahaHoldem,
    "PLO5": PotLimitOmahaHoldem5,
}


def create_hand(variant, stacks, small_blind=25, big_blind=50):
    """Create a PokerKit state; callers must deal hole cards and drive actions."""
    variant = str(variant).upper()
    try:
        game_class = GAME_CLASSES[variant]
    except KeyError as exc:
        raise ValueError(f"Unsupported poker variant: {variant}") from exc

    if len(stacks) < 2 or len(stacks) > 10:
        raise ValueError("A table must have between 2 and 10 players.")
    if any(not isinstance(stack, int) or stack < 0 for stack in stacks):
        raise ValueError("Stacks must be non-negative whole-chip integers.")
    if small_blind <= 0 or big_blind < small_blind:
        raise ValueError("Invalid blind structure.")

    return game_class.create_state(
        AUTOMATIONS,
        True,
        0,
        (small_blind, big_blind),
        big_blind,
        tuple(stacks),
        len(stacks),
        mode=Mode.CASH_GAME,
    )
