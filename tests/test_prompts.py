"""Tests for prompt and relationship logic."""

import asyncio
import tempfile
import unittest
from pathlib import Path

from bot.config import Settings
from bot.database.db import Database
from bot.services.prompts import PromptService
from bot.services.relationship import RelationshipService


class PromptRelationshipTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.db = Database(self.db_path)
        await self.db.connect()

        prompts_dir = Path(__file__).resolve().parent.parent / "bot" / "prompts"
        self.prompts = PromptService(prompts_dir)
        self.settings = Settings(BOT_TOKEN="test_token_12345")
        self.relationship = RelationshipService(self.db, self.settings, self.prompts)

    async def asyncTearDown(self) -> None:
        await self.db.close()
        self.tmp.cleanup()

    async def test_friendly_prompt_for_regular_user(self) -> None:
        await self.relationship.set_special_user(999)
        selection = await self.relationship.get_prompt_for_user(111)

        self.assertFalse(selection.is_special_user)
        self.assertEqual(selection.prompt.mode, "friendly")
        self.assertIn("Friendly", selection.prompt.system_prompt)

    async def test_stage_prompt_for_special_user(self) -> None:
        await self.relationship.set_special_user(111)
        await self.relationship.set_stage(2)
        selection = await self.relationship.get_prompt_for_user(111)

        self.assertTrue(selection.is_special_user)
        self.assertEqual(selection.prompt.mode, "stage")
        self.assertEqual(selection.stage, 2)
        self.assertIn("Light flirting", selection.prompt.system_prompt)

    async def test_auto_stage_up(self) -> None:
        await self.relationship.set_special_user(111)
        for _ in range(12):
            await self.relationship.record_interaction(111)

        state = await self.relationship.get_state()
        self.assertEqual(state.stage, 1)
        self.assertEqual(state.interaction_count, 0)

    async def test_language_directive_russian(self) -> None:
        selection = await self.relationship.get_prompt_for_user(111, language="ru")
        self.assertIn("always respond in Russian", selection.prompt.system_prompt)

    async def test_language_directive_auto_matches_writer(self) -> None:
        selection = await self.relationship.get_prompt_for_user(111, language="auto")
        self.assertIn("match the language the user writes in", selection.prompt.system_prompt)

    async def test_interests_included_when_set(self) -> None:
        await self.relationship.set_bot_interests("покемоны, аниме")
        selection = await self.relationship.get_prompt_for_user(111)
        self.assertIn("покемоны, аниме", selection.prompt.system_prompt)

    async def test_interests_omitted_when_unset(self) -> None:
        selection = await self.relationship.get_prompt_for_user(111)
        self.assertNotIn("genuinely into", selection.prompt.system_prompt)

    async def test_persona_notes_included_when_set(self) -> None:
        await self.relationship.set_bot_persona_notes("не любит когда пишут капсом")
        selection = await self.relationship.get_prompt_for_user(111)
        self.assertIn("Personal quirks", selection.prompt.system_prompt)
        self.assertIn("не любит когда пишут капсом", selection.prompt.system_prompt)

    async def test_set_bot_interests_persists(self) -> None:
        await self.relationship.set_bot_interests("музыка")
        self.assertEqual(await self.relationship.get_bot_interests(), "музыка")


if __name__ == "__main__":
    unittest.main()
