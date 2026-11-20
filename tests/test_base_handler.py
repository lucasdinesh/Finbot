from unittest.mock import MagicMock
import pytest
from handlers.BaseHandler import BaseHandler
from state.ConversationManager import ConversationManager


@pytest.fixture
def mock_bot():
    bot = MagicMock()
    bot.send_message.return_value = MagicMock()
    return bot


@pytest.fixture
def state_manager():
    return ConversationManager()


@pytest.fixture
def handler(mock_bot, state_manager):
    return BaseHandler(mock_bot, state_manager)


class TestIsCancelCommand:
    def test_cancel_exact(self, handler):
        assert handler.isCancelCommand("cancelar") is True

    def test_cancel_upper(self, handler):
        assert handler.isCancelCommand("CANCELAR") is True

    def test_cancel_mixed_case(self, handler):
        assert handler.isCancelCommand("Cancelar") is True

    def test_cancel_not(self, handler):
        assert handler.isCancelCommand("continuar") is False

    def test_cancel_empty(self, handler):
        assert handler.isCancelCommand("") is False

    def test_cancel_partial(self, handler):
        assert handler.isCancelCommand("cancelar isso") is False


class TestIsAcceptCommand:
    def test_ok(self, handler):
        assert handler.isAcceptCommand("ok") is True

    def test_ok_upper(self, handler):
        assert handler.isAcceptCommand("OK") is True

    def test_okay(self, handler):
        assert handler.isAcceptCommand("okay") is True

    def test_sim(self, handler):
        assert handler.isAcceptCommand("sim") is True

    def test_s(self, handler):
        assert handler.isAcceptCommand("s") is True

    def test_keep(self, handler):
        assert handler.isAcceptCommand("keep") is True

    def test_accept_not(self, handler):
        assert handler.isAcceptCommand("nao") is False

    def test_accept_empty(self, handler):
        assert handler.isAcceptCommand("") is False

    def test_accept_with_whitespace(self, handler):
        assert handler.isAcceptCommand("  ok  ") is True


class TestSendMethods:
    def test_sendError(self, handler, mock_bot):
        handler.sendError(100, "Error message")
        mock_bot.send_message.assert_called_once_with(100, "Error message", parse_mode="Markdown")

    def test_sendSuccess(self, handler, mock_bot):
        handler.sendSuccess(200, "Success message")
        mock_bot.send_message.assert_called_once_with(200, "Success message", parse_mode="Markdown")

    def test_sendInfo(self, handler, mock_bot):
        handler.sendInfo(300, "Info message")
        mock_bot.send_message.assert_called_once_with(300, "Info message", parse_mode="Markdown")

    def test_sendWarning(self, handler, mock_bot):
        handler.sendWarning(400, "Warning message")
        mock_bot.send_message.assert_called_once_with(400, "Warning message", parse_mode="Markdown")

    def test_sendMessageWithRetry_success(self, handler, mock_bot):
        mock_bot.send_message.return_value = "sent"
        result = handler._sendMessageWithRetry(100, "Hello")
        assert result is True
        mock_bot.send_message.assert_called_once_with(100, "Hello", parse_mode="Markdown")

    def test_sendMessageWithRetry_failure(self, handler, mock_bot):
        mock_bot.send_message.side_effect = Exception("API Error")
        result = handler._sendMessageWithRetry(100, "Hello")
        assert result is False

    def test_sendMessageWithRetry_plain_text(self, handler, mock_bot):
        mock_bot.send_message.return_value = "sent"
        result = handler._sendMessageWithRetry(100, "Hello", parse_mode=None)
        assert result is True
        mock_bot.send_message.assert_called_once_with(100, "Hello", parse_mode=None)


class TestRegisterNextHandler:
    def test_register(self, handler, mock_bot):
        message = MagicMock()
        message.chat.id = 100
        fake_handler = MagicMock()
        handler.registerNextHandler(message, fake_handler)
        mock_bot.register_next_step_handler.assert_called_once()
        args, _ = mock_bot.register_next_step_handler.call_args
        assert args[0] == message
        assert callable(args[1])

    def test_register_with_args(self, handler, mock_bot):
        message = MagicMock()
        message.chat.id = 100
        fake_handler = MagicMock()
        handler.registerNextHandler(message, fake_handler, "arg1", "arg2")
        mock_bot.register_next_step_handler.assert_called_once()
        args, _ = mock_bot.register_next_step_handler.call_args
        assert args[0] == message
        assert callable(args[1])


class TestCommandDetection:
    @pytest.fixture(autouse=True)
    def setup_commands(self):
        BaseHandler._command_map.clear()
        self.fake_cmd_handler = MagicMock()
        BaseHandler.registerCommand("testcmd", self.fake_cmd_handler)
        yield
        BaseHandler._command_map.clear()

    def test_normal_text_calls_original_handler(self, handler, mock_bot):
        msg = MagicMock()
        msg.from_user.id = 42
        msg.text = "hello world"
        fake_handler = MagicMock()
        handler.registerNextHandler(msg, fake_handler)
        guarded = mock_bot.register_next_step_handler.call_args[0][1]
        guarded(msg)
        fake_handler.assert_called_once_with(msg)

    def test_known_command_clears_state_and_dispatches(self, handler, mock_bot, state_manager):
        state_manager.updateUserState(42, "current_step", "waiting_value")
        msg = MagicMock()
        msg.from_user.id = 42
        msg.text = "/testcmd"
        fake_handler = MagicMock()
        handler.registerNextHandler(msg, fake_handler)
        guarded = mock_bot.register_next_step_handler.call_args[0][1]
        guarded(msg)
        fake_handler.assert_not_called()
        self.fake_cmd_handler.assert_called_once_with(msg)
        assert state_manager.getUserState(42) == {}

    def test_known_command_with_args_still_dispatches(self, handler, mock_bot, state_manager):
        state_manager.updateUserState(42, "current_step", "waiting_value")
        msg = MagicMock()
        msg.from_user.id = 42
        msg.text = "/testcmd some extra text"
        fake_handler = MagicMock()
        handler.registerNextHandler(msg, fake_handler)
        guarded = mock_bot.register_next_step_handler.call_args[0][1]
        guarded(msg)
        fake_handler.assert_not_called()
        self.fake_cmd_handler.assert_called_once_with(msg)

    def test_unknown_command_falls_through(self, handler, mock_bot):
        msg = MagicMock()
        msg.from_user.id = 42
        msg.text = "/unknown"
        fake_handler = MagicMock()
        handler.registerNextHandler(msg, fake_handler)
        guarded = mock_bot.register_next_step_handler.call_args[0][1]
        guarded(msg)
        fake_handler.assert_called_once_with(msg)

    def test_empty_text_falls_through(self, handler, mock_bot):
        msg = MagicMock()
        msg.from_user.id = 42
        msg.text = ""
        fake_handler = MagicMock()
        handler.registerNextHandler(msg, fake_handler)
        guarded = mock_bot.register_next_step_handler.call_args[0][1]
        guarded(msg)
        fake_handler.assert_called_once_with(msg)

    def test_none_text_falls_through(self, handler, mock_bot):
        msg = MagicMock()
        msg.from_user.id = 42
        msg.text = None
        fake_handler = MagicMock()
        handler.registerNextHandler(msg, fake_handler)
        guarded = mock_bot.register_next_step_handler.call_args[0][1]
        guarded(msg)
        fake_handler.assert_called_once_with(msg)

    def test_registerCommands_bulk(self, handler):
        handler2 = MagicMock()
        BaseHandler.registerCommands({"cmd2": handler2})
        assert "cmd2" in BaseHandler._command_map
        assert BaseHandler._command_map["cmd2"] is handler2


class TestHandleCancel:
    def test_cancel_sends_message(self, handler, mock_bot):
        result = handler.handleCancel(100)
        assert result is True
        mock_bot.send_message.assert_called_once()
