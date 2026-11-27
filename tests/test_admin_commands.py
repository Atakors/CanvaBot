import unittest
from unittest.mock import MagicMock, patch
import os
import tempfile

from config import settings
import database as db
import bot as telegram_bot


class TestAdminCommands(unittest.TestCase):
    def setUp(self):
        self.temp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.db_path = self.temp_db.name
        self.temp_db.close()
        self.orig_db_path = settings.DATABASE_PATH
        settings.DATABASE_PATH = self.db_path
        db.init_db(self.db_path)
        self.admin_id = 8027972947
        settings.ADMIN_ID = self.admin_id

    def tearDown(self):
        settings.DATABASE_PATH = self.orig_db_path
        if os.path.exists(self.db_path):
            try:
                os.remove(self.db_path)
            except OSError:
                pass

    def test_handle_set_link_with_url(self):
        msg = MagicMock()
        msg.from_user.id = self.admin_id
        msg.chat.id = 123456
        test_url = "https://www.canva.com/brand/join?token=test_token_123"
        msg.text = f"/set_link {test_url}"

        with patch.object(telegram_bot.bot, "reply_to") as mock_reply:
            telegram_bot.handle_set_link_command(msg)
            mock_reply.assert_called_once()
            self.assertIn("Canva Edu Team Invite Link Updated", mock_reply.call_args[0][1])

        # Verify persisted in database and settings
        self.assertEqual(telegram_bot.get_canva_invite_link(), test_url)

    def test_handle_link_command(self):
        msg = MagicMock()
        msg.from_user.id = self.admin_id
        msg.chat.id = 123456
        msg.text = "/link"

        # Initially no link
        with patch.object(telegram_bot.bot, "reply_to") as mock_reply:
            telegram_bot.handle_link_command(msg)
            mock_reply.assert_called_once()
            self.assertIn("No Canva Edu invite link is currently configured", mock_reply.call_args[0][1])

        # After setting link
        test_url = "https://www.canva.com/brand/join?token=active_link"
        db.set_config_value("canva_invite_link", test_url)
        settings.CANVA_INVITE_LINK = test_url

        with patch.object(telegram_bot.bot, "reply_to") as mock_reply:
            telegram_bot.handle_link_command(msg)
            mock_reply.assert_called_once()
            self.assertIn("Active Canva Edu Invite Link", mock_reply.call_args[0][1])
            self.assertIn(test_url, mock_reply.call_args[0][1])

    def test_non_admin_blocked_from_admin_commands(self):
        msg = MagicMock()
        msg.from_user.id = 999999999  # Not admin
        msg.chat.id = 123456
        msg.text = "/link"

        with patch.object(telegram_bot.bot, "reply_to") as mock_reply:
            telegram_bot.handle_link_command(msg)
            mock_reply.assert_called_once()
            self.assertIn("Admin only", mock_reply.call_args[0][1])

    def test_set_link_interactive_prompt_when_no_arg(self):
        msg = MagicMock()
        msg.from_user.id = self.admin_id
        msg.chat.id = 123456
        msg.text = "/set_link"

        with patch.object(telegram_bot.bot, "reply_to") as mock_reply, \
             patch.object(telegram_bot.bot, "register_next_step_handler") as mock_next_step:
            telegram_bot.handle_set_link_command(msg)
            mock_reply.assert_called_once()
            self.assertIn("Please paste your Canva Edu invite link now", mock_reply.call_args[0][1])
            mock_next_step.assert_called_once()


    def test_set_link_clear_deactivates_link_and_activates_strategy_2(self):
        # Set link first
        db.set_config_value("canva_invite_link", "https://www.canva.com/brand/join?token=temp")
        settings.CANVA_INVITE_LINK = "https://www.canva.com/brand/join?token=temp"

        msg = MagicMock()
        msg.from_user.id = self.admin_id
        msg.chat.id = 123456
        msg.text = "/set_link clear"

        with patch.object(telegram_bot.bot, "reply_to") as mock_reply:
            telegram_bot.handle_set_link_command(msg)
            mock_reply.assert_called_once()
            self.assertIn("Strategy 2 (Direct Email Invites) is now ACTIVE", mock_reply.call_args[0][1])

        self.assertIsNone(telegram_bot.get_canva_invite_link())
        self.assertEqual(settings.CANVA_INVITE_LINK, "")


if __name__ == "__main__":
    unittest.main()
