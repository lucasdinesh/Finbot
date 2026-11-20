"""Handler for savings goal commands."""
import re
from handlers.BaseHandler import BaseHandler
from services.ExpenseService import ExpenseService
from telebot import types
from Messages import (
    GOAL_NAME_PROMPT, GOAL_TARGET_PROMPT, GOAL_DEADLINE_PROMPT,
    GOAL_ADD_SUCCESS, GOAL_HEADER, GOAL_FORMAT, GOAL_NO_DEADLINE,
    NO_GOALS, GOAL_CONTRIBUTE_PROMPT, GOAL_CONTRIBUTE_SUCCESS,
    GOAL_SELECT_PROMPT, VALUE_INVALID, VALUE_MUST_BE_POSITIVE,
    NAME_EMPTY, NAME_TOO_LONG,
)
from utils.Validators import ExpenseValidator


class GoalHandler(BaseHandler):

    def __init__(self, bot, state_manager, expense_service: ExpenseService):
        super().__init__(bot, state_manager)
        self.expense_service = expense_service
        self.validator = ExpenseValidator()

    def handleAddGoal(self, message) -> None:
        self.sendInfo(message.chat.id, GOAL_NAME_PROMPT)
        self.registerNextHandler(message, self.process_name)

    def processName(self, message) -> None:
        name = message.text.strip()
        if self.isCancelCommand(name):
            return self.handleCancel(message.chat.id)
        if not name:
            self.sendError(message.chat.id, NAME_EMPTY)
            self.registerNextHandler(message, self.process_name)
            return
        if len(name) > 50:
            self.sendError(message.chat.id, NAME_TOO_LONG)
            self.registerNextHandler(message, self.process_name)
            return

        self.state.updateUserState(message.from_user.id, "goal_name", name)
        self.sendInfo(message.chat.id, GOAL_TARGET_PROMPT)
        self.registerNextHandler(message, self.process_target)

    def processTarget(self, message) -> None:
        val_str = message.text.strip()
        if self.isCancelCommand(val_str):
            return self.handleCancel(message.chat.id)

        is_valid, value, err = self.validator.validateValue(val_str)
        if not is_valid:
            self.sendError(message.chat.id, VALUE_INVALID)
            self.registerNextHandler(message, self.process_target)
            return

        self.state.updateUserState(message.from_user.id, "goal_target", str(value))
        self.sendInfo(message.chat.id, GOAL_DEADLINE_PROMPT)
        self.registerNextHandler(message, self.process_deadline)

    def processDeadline(self, message) -> None:
        deadline_str = message.text.strip()
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(deadline_str):
            return self.handleCancel(chat_id)

        deadline = None
        if deadline_str != "0":
            date_pattern = re.compile(r'^\d{2}-\d{2}-\d{4}$')
            if not date_pattern.match(deadline_str):
                self.sendError(chat_id, "❌ Data inválida! Use DD-MM-YYYY ou digite 0 para não ter prazo.")
                self.registerNextHandler(message, self.process_deadline)
                return
            deadline = deadline_str

        user_state = self.state.getUserState(user_id)
        name = user_state.get("goal_name", "")
        target = float(user_state.get("goal_target", 0))

        self.expense_service.addSavingsGoal(user_id, name, target, deadline)
        self.state.clearUserState(user_id)
        self.sendSuccess(chat_id, GOAL_ADD_SUCCESS.format(name=name))

    def handleListGoals(self, message) -> None:
        goals = self.expense_service.getSavingsGoals(message.from_user.id)
        if not goals:
            self.sendInfo(message.chat.id, NO_GOALS)
            return

        text = GOAL_HEADER
        for g in goals:
            target = g["target_amount"]
            current = g["current_amount"]
            percent = (current / target) * 100 if target > 0 else 0
            deadline = g["deadline"] or GOAL_NO_DEADLINE

            text += GOAL_FORMAT.format(
                name=g["name"],
                current=current,
                target=target,
                percent=percent,
                deadline=deadline,
            )
        self.sendInfo(message.chat.id, text)

    def handleContributeStart(self, message) -> None:
        goals = self.expense_service.getSavingsGoals(message.from_user.id)
        if not goals:
            self.sendInfo(message.chat.id, NO_GOALS)
            return

        keyboard = types.InlineKeyboardMarkup(row_width=1)
        for g in goals:
            keyboard.add(
                types.InlineKeyboardButton(
                    f"{g['name']} — R$ {g['current_amount']:.2f} / R$ {g['target_amount']:.2f}",
                    callback_data=f"GOAL_CONT_{g['id']}",
                )
            )
        self.bot.send_message(message.chat.id, GOAL_SELECT_PROMPT, reply_markup=keyboard)

    def handleContributeSelect(self, call) -> None:
        goal_id = int(call.data.replace("GOAL_CONT_", ""))
        goals = self.expense_service.getSavingsGoals(call.from_user.id)
        goal_name = next((g["name"] for g in goals if g["id"] == goal_id), "Meta")

        self.state.updateUserState(call.from_user.id, "contribute_goal_id", goal_id)
        self.state.updateUserState(call.from_user.id, "contribute_goal_name", goal_name)
        self.bot.edit_message_reply_markup(
            call.message.chat.id, call.message.message_id, reply_markup=None
        )
        msg = self.bot.send_message(
            call.message.chat.id,
            GOAL_CONTRIBUTE_PROMPT.format(name=goal_name),
            parse_mode="Markdown",
        )
        self.registerNextHandler(msg, self.process_contribute_value)
        self.bot.answer_callback_query(call.id)

    def processContributeValue(self, message) -> None:
        val_str = message.text.strip()
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(val_str):
            return self.handleCancel(chat_id)

        is_valid, value, err = self.validator.validateValue(val_str)
        if not is_valid:
            self.sendError(chat_id, VALUE_INVALID)
            self.registerNextHandler(message, self.process_contribute_value)
            return

        user_state = self.state.getUserState(user_id)
        goal_id = user_state.get("contribute_goal_id")
        goal_name = user_state.get("contribute_goal_name", "Meta")

        self.expense_service.contributeToGoal(goal_id, value)
        self.state.clearUserState(user_id)
        self.sendSuccess(chat_id, GOAL_CONTRIBUTE_SUCCESS.format(amount=value, name=goal_name))
