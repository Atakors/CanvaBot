import unittest
from unittest.mock import patch, MagicMock
import tempfile
import os

import database as db
from config import settings
from bot import notify_user_invited, bot, handle_text_messages, handle_pay_command
from telebot import types


class TestInviteNotifications(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp.close()
        self.db_path = self.tmp.name
        db.init_db(self.db_path)
        self._orig_conn = db.get_connection
        self.patcher = patch("database.get_connection", side_effect=lambda p=None: self._orig_conn(self.db_path))
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        if os.path.exists(self.db_path):
            try:
                os.remove(self.db_path)
            except Exception:
                pass

    @patch("bot.bot.send_message")
    def test_notify_user_invited_success(self, mock_send):
        db.create_or_get_user(12345, "tester", "Test User", db_path=self.db_path)
        db.set_user_email(12345, "tester@gmail.com", db_path=self.db_path)

        result = notify_user_invited(12345, "tester@gmail.com", "ar")
        self.assertTrue(result)
        mock_send.assert_called_once()
        args, kwargs = mock_send.call_args
        self.assertEqual(args[0], 12345)
        self.assertIn("مبروك", args[1])
        self.assertIn("tester@gmail.com", args[1])
        self.assertEqual(kwargs.get("parse_mode"), "Markdown")

    @patch("bot.bot.send_message")
    def test_notify_user_invited_markdown_fallback(self, mock_send):
        db.create_or_get_user(12345, "tester", "Test User", db_path=self.db_path)
        db.set_user_email(12345, "tester@gmail.com", db_path=self.db_path)

        # Make first call raise Bad Request markdown exception, second succeed
        mock_send.side_effect = [Exception("Bad Request: can't parse entities"), MagicMock()]

        result = notify_user_invited(12345, "tester@gmail.com", "fr")
        self.assertTrue(result)
        self.assertEqual(mock_send.call_count, 2)
        second_call_kwargs = mock_send.call_args_list[1][1]
        self.assertIsNone(second_call_kwargs.get("parse_mode"))

    @patch("bot.bot.reply_to")
    @patch("bot.bot.send_message")
    def test_email_submission_in_pending_invite_updates_email(self, mock_send, mock_reply):
        user, _ = db.create_or_get_user(12345, "tester", "Test User", db_path=self.db_path)
        db.set_user_email(12345, "old@gmail.com", db_path=self.db_path)
        # Status is now PENDING_INVITE

        msg = types.Message(
            message_id=1,
            from_user=types.User(12345, False, "Test", username="tester"),
            date=1700000000,
            chat=types.Chat(12345, "private"),
            content_type="text",
            options={},
            json_string=""
        )
        msg.text = "new@gmail.com"

        handle_text_messages(msg)
        updated_user = db.get_user(12345, db_path=self.db_path)
        self.assertEqual(updated_user["email"], "new@gmail.com")
        mock_reply.assert_called_once()
        args, kwargs = mock_reply.call_args
        self.assertIn("new@gmail.com", args[1])

    @patch("bot.bot.reply_to")
    @patch("bot.bot.send_message")
    def test_pay_command_does_not_downgrade_pending_user(self, mock_send, mock_reply):
        db.create_or_get_user(12345, "tester", "Test User", db_path=self.db_path)
        db.set_user_email(12345, "test@gmail.com", db_path=self.db_path)
        # User is PENDING_INVITE

        msg = types.Message(
            message_id=2,
            from_user=types.User(12345, False, "Test", username="tester"),
            date=1700000000,
            chat=types.Chat(12345, "private"),
            content_type="text",
            options={},
            json_string=""
        )
        msg.text = "/pay"

        handle_pay_command(msg)
        user = db.get_user(12345, db_path=self.db_path)
        # Must still be PENDING_INVITE, not AWAITING_RECEIPT
        self.assertEqual(user["status"], "PENDING_INVITE")

    @patch("bot.bot.send_message")
    def test_notify_admin_success(self, mock_send):
        from bot import notify_admin, get_admin_id
        admin_id = get_admin_id()
        self.assertEqual(admin_id, 8027972947)

        res = notify_admin("Test admin alert")
        self.assertTrue(res)
        mock_send.assert_called_once()
        args, kwargs = mock_send.call_args
        self.assertEqual(args[0], 8027972947)
        self.assertIn("Test admin alert", args[1])

    @patch("bot.bot.send_message")
    def test_notify_admin_fallback(self, mock_send):
        from bot import notify_admin
        mock_send.side_effect = [Exception("Bad Request: can't parse entities"), MagicMock()]

        res = notify_admin("*Test markdown* alert with `code`")
        self.assertTrue(res)
        self.assertEqual(mock_send.call_count, 2)
        second_call = mock_send.call_args_list[1]
        self.assertIsNone(second_call[1].get("parse_mode"))
        self.assertEqual(second_call[0][1], "Test markdown alert with code")

    @patch("bot.bot.send_message")
    @patch("bot.bot.answer_callback_query")
    def test_quick_invite_callback_marks_and_notifies(self, mock_ans, mock_send):
        from bot import handle_callbacks
        db.create_or_get_user(99999, "invitee", "Invitee Name", db_path=self.db_path)
        db.set_user_email(99999, "invitee@gmail.com", db_path=self.db_path)

        call = types.CallbackQuery(
            id="c1",
            from_user=types.User(8027972947, False, "Admin", username="admin"),
            data="cb_admin_quick_invite_99999",
            chat_instance="ci1",
            json_string="",
            message=types.Message(
                message_id=55,
                from_user=types.User(123, False, "Bot"),
                date=1700000000,
                chat=types.Chat(8027972947, "private"),
                content_type="text",
                options={},
                json_string=""
            )
        )
        call.message.text = "Pending request"

        handle_callbacks(call)
        user = db.get_user(99999, db_path=self.db_path)
        self.assertEqual(user["status"], "INVITED")
        # Must have notified user 99999
        notified_ids = [call_args[0][0] for call_args in mock_send.call_args_list]
        self.assertIn(99999, notified_ids)


if __name__ == "__main__":
    unittest.main()
