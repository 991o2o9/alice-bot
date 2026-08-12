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
            self._message("Anya, what do you think?"),
            bot_name="Anya",
            bot_id=42,
            bot_username="anyabot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "name_mention")

    def test_question_triggers(self) -> None:
        result = evaluate_trigger(
            self._message("Does anyone know a good cafe?"),
            bot_name="Anya",
            bot_id=42,
            bot_username="anyabot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "response_expected")

    def test_no_trigger_on_plain_text(self) -> None:
        result = evaluate_trigger(
            self._message("ok cool"),
            bot_name="Anya",
            bot_id=42,
            bot_username="anyabot",
            special_user_id=None,
            random_reply_probability=0.0,
        )
        self.assertFalse(result.should_reply)


if __name__ == "__main__":
    unittest.main()
