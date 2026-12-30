import os
import pickle
import unittest

from fastapi import HTTPException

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

    def play_checkdown(self, table_id):
        game = main._games[table_id]
        state = game["state"]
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
        self.assertFalse(result["status"], "hand should reach terminal state without manual street dealing")
        self.assertEqual(len(result["board"]), 5, msg=f"final snapshot={result}")
        self.assertEqual(result["gross_pot"], 100)
        self.assertEqual(result["rake_total"], 5)
        self.assertEqual(sum(result["stacks"]), 1995)
        return result

    def test_supported_variants_create_real_pokerkit_states(self):
        for variant, expected_hole_cards in (("TEXAS", 2), ("PLO4", 4), ("PLO5", 5)):
            with self.subTest(variant=variant):
                result = self.create(variant, f"test-{variant}")
                self.assertEqual(result["variant"], variant)
                self.assertEqual(len(result["stacks"]), 2)
                self.assertEqual(len(result["holes"]), 2)
                self.assertTrue(all(len(cards) == expected_hole_cards for cards in result["holes"]))
                self.assertTrue(all(stack >= 0 for stack in result["stacks"]))
                self.assertEqual(main._game_class(variant).hole_dealing_count, expected_hole_cards)

    def test_players_can_vote_to_run_it_twice(self):
        table_id = "run-it-twice"
        self.create("TEXAS", table_id)
        game = main._games[table_id]
        state = game["state"]
        first = game["player_ids"][state.actor_index]
        main.player_action(
            table_id,
            main.PlayerAction(player_id=first, action="allin"),
            x_engine_key="test-engine-key",
        )
        state = game["state"]
        second = game["player_ids"][state.actor_index]
        main.player_action(
            table_id,
            main.PlayerAction(player_id=second, action="allin"),
            x_engine_key="test-engine-key",
        )
        pending = main._snapshot(game)
        self.assertTrue(pending["runout_count_selection_pending"])
        selectors = list(pending["runout_selector_ids"])
        self.assertEqual(set(selectors), set(game["player_ids"]))
        first_vote = main.runout_vote(
            table_id,
            main.RunoutVote(player_id=selectors[0], runout_count=2),
            x_engine_key="test-engine-key",
        )
        self.assertTrue(first_vote["runout_count_selection_pending"])
        final = main.runout_vote(
            table_id,
            main.RunoutVote(player_id=selectors[1], runout_count=2),
            x_engine_key="test-engine-key",
        )
        self.assertFalse(final["status"])
        self.assertFalse(final["runout_count_selection_pending"])
        self.assertEqual(final["board_count"], 2)
        self.assertEqual([len(board) for board in final["boards"]], [5, 5])
        self.assertEqual(final["pot"], 0)
        self.assertEqual(final["gross_pot"], 2000)
        self.assertEqual(final["rake_total"], 100)
        self.assertEqual(sum(final["stacks"]), 1900)

    def _put_two_players_all_in(self, table_id):
        self.create("TEXAS", table_id)
        game = main._games[table_id]
        for _ in range(2):
            actor = game["state"].actor_index
            self.assertIsNotNone(actor)
            main.player_action(
                table_id,
                main.PlayerAction(player_id=game["player_ids"][actor], action="allin"),
                x_engine_key="test-engine-key",
            )
        pending = main._snapshot(game)
        self.assertTrue(pending["runout_count_selection_pending"])
        self.assertEqual(set(pending["runout_selector_ids"]), set(game["player_ids"]))
        return game, pending["runout_selector_ids"]

    def test_players_can_vote_to_run_it_once(self):
        table_id = "run-it-once"
        game, selectors = self._put_two_players_all_in(table_id)
        first = main.runout_vote(
            table_id, main.RunoutVote(player_id=selectors[0], runout_count=1),
            x_engine_key="test-engine-key",
        )
        self.assertTrue(first["runout_count_selection_pending"])
        final = main.runout_vote(
            table_id, main.RunoutVote(player_id=selectors[1], runout_count=1),
            x_engine_key="test-engine-key",
        )
        self.assertFalse(final["status"])
        self.assertFalse(final["runout_count_selection_pending"])
        self.assertEqual(final["board_count"], 1)
        self.assertEqual(len(final["boards"]), 1)
        self.assertEqual(len(final["boards"][0]), 5)
        self.assertEqual(sum(final["stacks"]), 1995)

    def test_disagreeing_runout_votes_fall_back_to_once(self):
        table_id = "runout-disagreement"
        game, selectors = self._put_two_players_all_in(table_id)
        main.runout_vote(
            table_id, main.RunoutVote(player_id=selectors[0], runout_count=2),
            x_engine_key="test-engine-key",
        )
        final = main.runout_vote(
            table_id, main.RunoutVote(player_id=selectors[1], runout_count=1),
            x_engine_key="test-engine-key",
        )
        self.assertFalse(final["status"])
        self.assertEqual(final["board_count"], 1)
        self.assertEqual(len(final["boards"]), 1)
        self.assertEqual(len(final["boards"][0]), 5)
        self.assertEqual(sum(final["stacks"]), 1995)

    def test_pokerkit_state_is_pickle_serializable_for_postgres_storage(self):
        self.create("PLO5", "pickle-test")
        original = main._games["pickle-test"]
        restored = pickle.loads(pickle.dumps(original, protocol=pickle.HIGHEST_PROTOCOL))
        self.assertEqual(main._snapshot(restored)["variant"], "PLO5")
        self.assertEqual(main._snapshot(restored)["stacks"], main._snapshot(original)["stacks"])

    def test_texas_completes_all_streets_and_applies_rake(self):
        self.create()
        result = self.play_checkdown("test-table")
        self.assertEqual(result["board_count"], 1)

    def test_plo4_and_plo5_complete_full_board_hands(self):
        for variant in ("PLO4", "PLO5"):
            with self.subTest(variant=variant):
                table_id = f"full-{variant}"
                self.create(variant, table_id)
                result = self.play_checkdown(table_id)
                expected_hole_cards = 4 if variant == "PLO4" else 5
                self.assertTrue(all(len(cards) in (0, expected_hole_cards) for cards in result["holes"]))

    def test_fold_is_resolved_by_pokerkit_and_rakes_completed_pot(self):
        self.create()
        game = main._games["test-table"]
        actor = game["state"].actor_index
        player_id = game["player_ids"][actor]
        result = main.player_action(
            "test-table",
            main.PlayerAction(player_id=player_id, action="fold"),
            x_engine_key="test-engine-key",
        )
        self.assertFalse(result["status"])
        self.assertEqual(result["pot"], 0)
        self.assertEqual(result["gross_pot"], 25)
        self.assertEqual(result["rake_total"], 1)
        self.assertEqual(sum(result["stacks"]), 1999)

    def test_plo4_and_plo5_reject_all_in_above_pot_limit(self):
        for variant in ("PLO4", "PLO5"):
            with self.subTest(variant=variant):
                table_id = f"over-pot-{variant}"
                self.create(variant, table_id)
                game = main._games[table_id]
                actor = game["state"].actor_index
                player_id = game["player_ids"][actor]
                with self.assertRaises(HTTPException) as raised:
                    main.player_action(
                        table_id,
                        main.PlayerAction(player_id=player_id, action="allin"),
                        x_engine_key="test-engine-key",
                    )
                self.assertEqual(raised.exception.status_code, 422)
                self.assertEqual(game["state"].actor_index, actor)

    def test_side_pots_are_split_and_raked_independently(self):
        table_id = "side-pot-table"
        main.create_game(
            main.CreateGame(
                table_id=table_id,
                variant="TEXAS",
                player_ids=["short", "medium", "deep"],
                stacks=[100, 200, 300],
                small_blind=25,
                big_blind=50,
            ),
            x_engine_key="test-engine-key",
        )
        game = main._games[table_id]
        state = game["state"]
        operations = 0
        while state.status and operations < 3:
            actor = state.actor_index
            self.assertIsNotNone(actor)
            main.player_action(
                table_id,
                main.PlayerAction(player_id=game["player_ids"][actor], action="allin"),
                x_engine_key="test-engine-key",
            )
            operations += 1
        pending = main._snapshot(game)
        self.assertTrue(pending["runout_count_selection_pending"], msg=f"expected runout vote before settlement: {pending}")
        for player_id in pending["runout_selector_ids"]:
            result = main.runout_vote(
                table_id,
                main.RunoutVote(player_id=player_id, runout_count=1),
                x_engine_key="test-engine-key",
            )
        self.assertFalse(result["status"], msg=f"side-pot hand did not finish: {result}")
        self.assertEqual(result["gross_pot"], 500)
        self.assertEqual(result["rake_total"], 25)
        self.assertEqual(sum(result["stacks"]), 575)
        self.assertEqual(sorted(pot["net_amount"] for pot in result["pot_distributions"]), [190, 285])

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

    def test_plo5_evaluator_accepts_five_hole_cards_with_omaha_hand_rules(self):
        hand = main.OmahaFiveCardHand.from_game(
            "AsKsQhJh2d",
            "Ts9s8s7c6c",
        )
        self.assertEqual(len(hand.cards), 5)


if __name__ == "__main__":
    unittest.main()
