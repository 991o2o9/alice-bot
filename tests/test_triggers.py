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

    def test_russian_question_word_triggers(self) -> None:
        for text in [
            "где ты была",
            "почему так вышло",
            "какой аниме посоветуешь",
            "когда пойдем гулять",
            "зачем это нужно",
            "сколько это стоит",
            "можно спросить",
            "подскажи что нибудь",
            "а тебе что нравится",
        ]:
            with self.subTest(text=text):
                result = evaluate_trigger(
                    self._message(text),
                    bot_name="Alice,Алиса",
                    bot_id=42,
                    bot_username="alicebot",
                    special_user_id=None,
                    random_reply_probability=0.0,
                )
                self.assertTrue(result.should_reply, text)
                self.assertEqual(result.reason, "response_expected", text)

    def test_compound_word_is_not_a_question(self) -> None:
        result = evaluate_trigger(
            self._message("что-то случилось"),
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

    def test_reply_to_bot_triggers(self) -> None:
        result = evaluate_trigger(
            self._message("ой, точно"),
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
            is_reply_to_bot=True,
            prev_was_bot=False,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "reply_to_bot")

    def test_continuation_after_bot_triggers(self) -> None:
        result = evaluate_trigger(
            self._message("понятненько, расскажи еще"),
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
            is_reply_to_bot=False,
            prev_was_bot=True,
        )
        self.assertTrue(result.should_reply)
        self.assertEqual(result.reason, "continuation")

    def test_no_reply_to_other_user_message(self) -> None:
        message = self._message("понятно")
        reply_source = MagicMock()
        reply_source.from_user = MagicMock(id=7)
        message.reply_to_message = reply_source
        result = evaluate_trigger(
            message,
            bot_name="Alice,Алиса",
            bot_id=42,
            bot_username="alicebot",
            special_user_id=None,
            random_reply_probability=0.0,
            prev_was_bot=False,
        )
        self.assertFalse(result.should_reply)


if __name__ == "__main__":
    unittest.main()
