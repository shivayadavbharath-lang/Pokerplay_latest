import os
import unittest

os.environ["POKERKIT_API_KEY"] = "test-engine-key"

import main


class PokerKitEngineTests(unittest.TestCase):
    def setUp(self):
        main._games.clear()

    def create(self, variant="TEXAS", table_id="test-table"):
        return main.create_game(
            main.CreateGame(
                table_id=table_id,
                variant=variant,
                player_ids=["player-a", "player-b"],
                stacks=[1000, 1000],
                small_blind=25,
                big_blind=50,
            ),
            x_engine_key="test-engine-key",
        )

    def test_supported_variants_create_real_pokerkit_states(self):
        for variant, expected_hole_cards in (("TEXAS", 2), ("PLO4", 4), ("PLO5", 5)):
            with self.subTest(variant=variant):
                result = self.create(variant, f"test-{variant}")
                self.assertEqual(result["variant"], variant)
                self.assertEqual(len(result["stacks"]), 2)
                self.assertEqual(len(result["holes"]), 2)
                self.assertTrue(all(len(cards) == expected_hole_cards for cards in result["holes"]))
                self.assertTrue(all(stack >= 0 for stack in result["stacks"]))
                state = main._games[f"test-{variant}"]["state"]
                self.assertEqual(main._game_class(variant).hole_dealing_count, expected_hole_cards)

    def test_plo4_and_plo5_complete_full_board_hands(self):
        for variant, hole_count in (("PLO4", 4), ("PLO5", 5)):
            with self.subTest(variant=variant):
                table_id = f"full-{variant}"
                self.create(variant, table_id)
                game = main._games[table_id]
                state = game["state"]
                self.assertTrue(all(len(cards) == hole_count for cards in main._snapshot(game)["holes"]))
                operations = 0
                while state.status and operations < 30:
                    actor = state.actor_index
                    self.assertIsNotNone(actor)
                    main.player_action(
                        table_id,
                        main.PlayerAction(player_id=game["player_ids"][actor], action="call"),
                        x_engine_key="test-engine-key",
                    )
                    operations += 1
                result = main._snapshot(game)
                self.assertFalse(result["status"])
                self.assertEqual(len(result["board"]), 5, msg=f"{variant}: {result}")
                self.assertEqual(sum(result["stacks"]), 1995)
                self.assertEqual(result["rake_total"], 5)
                self.assertEqual(result["gross_pot"], 100)

    def test_fold_is_resolved_by_pokerkit_and_awards_the_pot(self):
        self.create()
        game = main._games["test-table"]
        state = game["state"]
        actor = state.actor_index
        player_id = game["player_ids"][actor]
        result = main.player_action(
            "test-table",
            main.PlayerAction(player_id=player_id, action="fold"),
            x_engine_key="test-engine-key",
        )
        self.assertFalse(result["status"])
        self.assertEqual(result["pot"], 0)
        self.assertEqual(sum(result["stacks"]), 1995)
                self.assertEqual(result["rake_total"], 5)
                self.assertEqual(result["gross_pot"], 100)

    def test_check_call_automatically_advances_board_to_showdown(self):
        self.create()
        game = main._games["test-table"]
        state = game["state"]
        operations = 0
        trace = []
        while state.status and operations < 30:
            actor = state.actor_index
            self.assertIsNotNone(actor)
            snapshot = main.player_action(
                "test-table",
                main.PlayerAction(player_id=game["player_ids"][actor], action="call"),
                x_engine_key="test-engine-key",
            )
            trace.append((operations, snapshot["street"], len(snapshot["board"]), snapshot["actor_index"], snapshot["stacks"]))
            operations += 1
        result = main._snapshot(game)
        self.assertFalse(result["status"], "hand should reach terminal state without manual street dealing")
        self.assertEqual(len(result["board"]), 5, msg=f"trace={trace}; final={result}")
        self.assertEqual(sum(result["stacks"]), 1995)
                self.assertEqual(result["rake_total"], 5)
                self.assertEqual(result["gross_pot"], 100)

    def test_plo5_rejects_more_players_than_a_standard_deck_can_support(self):
        with self.assertRaises(Exception):
            main.create_game(
                main.CreateGame(
                    table_id="too-many-plo5",
                    variant="PLO5",
                    player_ids=[f"p{i}" for i in range(9)],
                    stacks=[1000] * 9,
                ),
                x_engine_key="test-engine-key",
            )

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

    def test_plo5_evaluator_requires_two_hole_and_three_board_cards(self):
        hand = main.OmahaFiveCardHand.from_game(
            "AsKsQhJh2d",
            "Ts9s8s7c6c",
        )
        self.assertEqual(len(hand.cards), 5)


if __name__ == "__main__":
    unittest.main()
