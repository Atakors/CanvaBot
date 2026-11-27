"""
Unit tests for mandatory channel membership verification logic.
"""

import unittest
from unittest.mock import MagicMock, patch
import types

from config import settings
from bot import check_channel_membership, get_channel_link


class TestChannelGate(unittest.TestCase):

    @patch("bot.bot.get_chat_member")
    def test_member_status_joined(self, mock_get_chat_member):
        # User is an active member
        mock_member = MagicMock()
        mock_member.status = "member"
        mock_get_chat_member.return_value = mock_member

        with patch.object(settings, "REQUIRED_CHANNEL", "@aitadz"):
            self.assertTrue(check_channel_membership(12345678))

    @patch("bot.bot.get_chat_member")
    def test_member_status_creator_or_admin(self, mock_get_chat_member):
        mock_member = MagicMock()
        mock_member.status = "creator"
        mock_get_chat_member.return_value = mock_member

        with patch.object(settings, "REQUIRED_CHANNEL", "@aitadz"):
            self.assertTrue(check_channel_membership(12345678))

    @patch("bot.bot.get_chat_member")
    def test_member_status_left(self, mock_get_chat_member):
        mock_member = MagicMock()
        mock_member.status = "left"
        mock_get_chat_member.return_value = mock_member

        with patch.object(settings, "REQUIRED_CHANNEL", "@aitadz"):
            self.assertFalse(check_channel_membership(12345678))

    @patch("bot.bot.get_chat_member")
    def test_user_not_found_exception(self, mock_get_chat_member):
        # Telegram API throws user not found when user has not joined
        mock_get_chat_member.side_effect = Exception("Bad Request: user not found")

        with patch.object(settings, "REQUIRED_CHANNEL", "@aitadz"):
            self.assertFalse(check_channel_membership(12345678))

    def test_no_required_channel_bypasses(self):
        with patch.object(settings, "REQUIRED_CHANNEL", ""):
            self.assertTrue(check_channel_membership(12345678))

    def test_admin_exempt_from_gate(self):
        with patch.object(settings, "ADMIN_ID", 8027972947):
            # Admin should always be exempt without calling Telegram API
            self.assertTrue(check_channel_membership(8027972947))

    @patch("bot.bot.get_chat_member")
    def test_transient_connection_reset_retries(self, mock_get_chat_member):
        # First call fails with Connection reset by peer, second succeeds
        mock_member = MagicMock()
        mock_member.status = "member"
        mock_get_chat_member.side_effect = [
            ConnectionResetError(104, "Connection reset by peer"),
            mock_member
        ]

        with patch.object(settings, "REQUIRED_CHANNEL", "@aitadz"):
            with patch.object(settings, "ADMIN_ID", 99999999):
                with patch("time.sleep", return_value=None):
                    self.assertTrue(check_channel_membership(12345678))

    @patch("bot.bot.get_chat_member")
    def test_chat_not_found_fails_open(self, mock_get_chat_member):
        # Bot lacks admin rights or channel not found -> fails open
        mock_get_chat_member.side_effect = Exception("Bad Request: chat not found")

        with patch.object(settings, "REQUIRED_CHANNEL", "@aitadz"):
            with patch.object(settings, "ADMIN_ID", 99999999):
                self.assertTrue(check_channel_membership(12345678))

    def test_channel_link_generation(self):
        with patch.object(settings, "CHANNEL_INVITE_LINK", "https://t.me/aitadz"):
            self.assertEqual(get_channel_link(), "https://t.me/aitadz")

        with patch.object(settings, "CHANNEL_INVITE_LINK", ""):
            with patch.object(settings, "REQUIRED_CHANNEL", "@aitadz"):
                self.assertEqual(get_channel_link(), "https://t.me/aitadz")


if __name__ == "__main__":
    unittest.main()
