"""Tests for trigger detection."""

import unittest
from unittest.mock import MagicMock

from bot.services.triggers import evaluate_trigger


class TriggerTests(unittest.TestCase):
    def _message(self, text: str, **kwargs: object) -> MagicMock:
        message = MagicMock()
        message.text = text
        message.caption = None
        message.entities = kwargs.get("entities")
        message.from_user = MagicMock(id=kwargs.get("user_id", 1))
        return message

    def test_name_mention_triggers(self) -> None:
        result = evaluate_trigger(
            self._message("Alice, what do you think?"),
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "name_mention")

    def test_russian_name_mention_triggers(self) -> None:
        result = evaluate_trigger(
            self._message("Алиса, как у тебя дела?"),
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "name_mention")

    def test_question_triggers(self) -> None:
        result = evaluate_trigger(
            self._message("Does anyone know a good cafe?"),
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "response_expected")

    def test_no_trigger_on_plain_text(self) -> None:
        result = evaluate_trigger(
            self._message("ok cool"),
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertFalse(result.should_reply)

    def test_fuzzy_name_typo_triggers(self) -> None:
        result = evaluate_trigger(
            self._message("Alise, где ты?"),
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "name_mention")

    def test_russian_name_typo_triggers(self) -> None:
        result = evaluate_trigger(
            self._message("Алис, ты тут?"),
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "name_mention")


if __name__ == "__main__":
    unittest.main()
