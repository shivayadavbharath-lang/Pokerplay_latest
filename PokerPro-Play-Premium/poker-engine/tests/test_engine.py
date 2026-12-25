import os
import unittest

os.environ["POKERKIT_API_KEY"] = "test-engine-key"

import main


class PokerKitEngineTests(unittest.TestCase):
    def setUp(self):
        main._games.clear()

    def test_supported_variants_create_real_pokerkit_states(self):
        for variant, expected_hole_cards in (("TEXAS", 2), ("PLO4", 4), ("PLO5", 5)):
            with self.subTest(variant=variant):
                result = main.create_game(
                    main.CreateGame(
                        table_id=f"test-{variant}",
                        variant=variant,
                        player_ids=["player-a", "player-b"],
                        stacks=[1000, 1000],
                        small_blind=25,
                        big_blind=50,
                    ),
                    x_engine_key="test-engine-key",
                )
                self.assertEqual(result["variant"], variant)
                self.assertEqual(len(result["stacks"]), 2)\n                self.assertTrue(all(stack >= 0 for stack in result["stacks"]))
                state = main._games[f"test-{variant}"]["state"]
                self.assertEqual(state.hole_dealing_count, expected_hole_cards)

    def test_game_creation_rejects_missing_engine_key(self):
        with self.assertRaises(Exception):
            main.create_game(
                main.CreateGame(
                    table_id="unauthorized",
                    variant="TEXAS",
                    player_ids=["player-a", "player-b"],
                    stacks=[1000, 1000],
                ),
                x_engine_key=None,
            )


if __name__ == "__main__":
    unittest.main()
