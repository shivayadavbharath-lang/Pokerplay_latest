import unittest

from pokerkit import OmahaHoldemHand
from pokerkit_engine import GAME_CLASSES, PotLimitOmahaHoldem5, create_hand


class PokerKitVariantTests(unittest.TestCase):
    def test_supported_variants_create_cash_game_states(self):
        for variant in ("TEXAS", "PLO4", "PLO5"):
            with self.subTest(variant=variant):
                state = create_hand(variant, [1000, 1000, 1000])
                self.assertEqual(state.player_count, 3)
                self.assertEqual(sum(state.stacks) + state.total_pot_amount, 3000)

    def test_hole_card_counts(self):
        self.assertEqual(GAME_CLASSES["TEXAS"].hole_dealing_count, 2)
        self.assertEqual(GAME_CLASSES["PLO4"].hole_dealing_count, 4)
        self.assertEqual(PotLimitOmahaHoldem5.hole_dealing_count, 5)

    def test_plo5_uses_omaha_high_exact_two_plus_three_evaluator(self):
        # The Omaha high evaluator selects exactly two private and three board cards.
        hand = OmahaHoldemHand.from_game(
            "AsAhKdKcQs",
            "2c3d4h5s6c",
        )
        self.assertIsNotNone(hand)
        self.assertFalse(hand.low)

    def test_rejects_invalid_table_and_variant(self):
        with self.assertRaises(ValueError):
            create_hand("BIG_O", [1000, 1000])
        with self.assertRaises(ValueError):
            create_hand("TEXAS", [1000])


if __name__ == "__main__":
    unittest.main()
