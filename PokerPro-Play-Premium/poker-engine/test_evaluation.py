"""Deterministic PokerKit hand-evaluation and payout-snapshot regression tests.

Run from this directory with:
    python -m unittest discover -s poker-engine -p 'test_*.py' -v

These tests exercise PokerKit's own hand comparators. The payout tests verify
that the engine snapshot preserves PokerKit ChipsPushing awards by seat index;
they do not replace PokerKit's settlement logic with an app-side evaluator.
"""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from pokerkit import StandardHighHand

from main import OmahaFiveCardHand, _snapshot


class ChipsPushing:
    """Small stand-in for PokerKit's operation, to isolate snapshot mapping."""

    def __init__(self, pot_index: int, amounts: list[int]):
        self.pot_index = pot_index
        self.amounts = amounts


def standard_hand(cards: str) -> StandardHighHand:
    return StandardHighHand(cards)


class HandRankingTests(unittest.TestCase):
    def test_all_standard_categories_rank_in_correct_order(self):
        # One representative five-card hand from each category, weakest first.
        hands = [
            standard_hand("AcKd9h7s4c"),       # high card
            standard_hand("2c2dAhKs9c"),       # one pair
            standard_hand("3c3d4h4sAc"),      # two pair
            standard_hand("5c5d5hKs9c"),      # three of a kind
            standard_hand("5c6d7h8s9c"),      # straight
            standard_hand("AcJc8c4c2c"),      # flush
            standard_hand("6c6d6hQsQd"),      # full house
            standard_hand("7c7d7h7sAc"),      # four of a kind
            standard_hand("9hThJhQhKh"),      # straight flush
        ]
        self.assertTrue(all(left < right for left, right in zip(hands, hands[1:])))

    def test_kicker_breaks_pair_tie(self):
        weaker = standard_hand("AsAdKcQd9h")
        stronger = standard_hand("AhAcKsQhJh")
        self.assertLess(weaker, stronger)

    def test_same_best_five_cards_are_a_tie(self):
        first = StandardHighHand.from_game("AsKd", "AhAcKcQdJs")
        second = StandardHighHand.from_game("AdKh", "AhAcKcQdJs")
        self.assertEqual(first, second)


class OmahaRuleTests(unittest.TestCase):
    def test_plo4_uses_exactly_two_hole_and_three_board_cards(self):
        from pokerkit import OmahaHoldemHand

        hand = OmahaHoldemHand.from_game("AsAdJhTh", "2c3d4hKsQc")
        self.assertEqual(len(hand.cards), 5)
        # OmahaHoldemHand's documented rule is two private + three board cards.
        self.assertEqual(hand, OmahaHoldemHand("AsAdKsQc4h"))

    def test_plo5_uses_exactly_two_of_five_hole_cards(self):
        hand = OmahaFiveCardHand.from_game(
            "AsAdJhTh9s",
            "2c3d4hKsQc",
        )
        self.assertEqual(len(hand.cards), 5)
        self.assertEqual(hand, OmahaFiveCardHand("AsAdKsQc4h"))

    def test_plo5_rejects_duplicate_cards(self):
        with self.assertRaises(ValueError):
            OmahaFiveCardHand.from_game("AsAdJhTh9s", "As3d4hKsQc")


class PayoutSnapshotTests(unittest.TestCase):
    @staticmethod
    def game_with_awards(awards: list[ChipsPushing], stacks: list[int]):
        state = SimpleNamespace(
            street_index=None,
            board_indices=[],
            hole_cards=[[], []],
            board_count=0,
            total_pot_amount=0,
            bets=[0, 0],
            actor_index=None,
            statuses=[False, False],
            status=False,
            operations=awards,
            stacks=stacks,
            pot_amounts=[],
            payoffs=[stacks[0] - 100, stacks[1] - 100],
        )
        return {
            "id": "test-game",
            "table_id": "test-table",
            "variant": "TEXAS",
            "player_ids": ["player-a", "player-b"],
            "starting_stacks": [100, 100],
            "state": state,
        }

    def test_single_winner_award_maps_to_correct_player_index(self):
        game = self.game_with_awards(
            [ChipsPushing(pot_index=0, amounts=[0, 100])],
            stacks=[100, 100],
        )
        snapshot = _snapshot(game)
        awards = snapshot["pot_distributions"][0]["awards"]
        self.assertEqual(awards, [0, 100])
        self.assertEqual(game["player_ids"][awards.index(100)], "player-b")

    def test_tied_pot_is_reported_as_split_awards(self):
        game = self.game_with_awards(
            [ChipsPushing(pot_index=0, amounts=[50, 50])],
            stacks=[100, 100],
        )
        snapshot = _snapshot(game)
        self.assertEqual(snapshot["pot_distributions"][0]["awards"], [50, 50])

    def test_side_pots_keep_separate_award_rows(self):
        game = self.game_with_awards(
            [
                ChipsPushing(pot_index=0, amounts=[0, 60]),
                ChipsPushing(pot_index=1, amounts=[40, 0]),
            ],
            stacks=[100, 100],
        )
        snapshot = _snapshot(game)
        self.assertEqual(
            snapshot["pot_distributions"],
            [
                {"pot_index": 0, "awards": [0, 60], "net_amount": 60},
                {"pot_index": 1, "awards": [40, 0], "net_amount": 40},
            ],
        )


if __name__ == "__main__":
    unittest.main()
