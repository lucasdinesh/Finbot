"""Handler for budget commands."""
from datetime import datetime
from handlers.BaseHandler import BaseHandler
from services.ExpenseService import ExpenseService
from telebot import types
from Messages import (
    BUDGET_SET_PROMPT, BUDGET_SET_SUCCESS, BUDGET_HEADER, BUDGET_FORMAT,
    NO_BUDGETS, BUDGET_SELECT_CATEGORY, ADD_CATEGORY_CUSTOM_PROMPT,
    BUDGET_OVER, VALUE_INVALID, VALUE_MUST_BE_POSITIVE,
)

ERROR_MESSAGES = {
    "VALUE_INVALID": VALUE_INVALID,
    "VALUE_MUST_BE_POSITIVE": VALUE_MUST_BE_POSITIVE,
}
from utils.Validators import ExpenseValidator


class BudgetHandler(BaseHandler):

    def __init__(self, bot, state_manager, expense_service: ExpenseService):
        super().__init__(bot, state_manager)
        self.expense_service = expense_service
        self.validator = ExpenseValidator()

    def handleSetBudget(self, message) -> None:
        categories = self.expense_service.getCategories(message.from_user.id)
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for cat_id, cat_name in categories:
            keyboard.add(
                types.InlineKeyboardButton(cat_name, callback_data=f"BUDGET_CAT_{cat_id}")
            )
        self.bot.send_message(message.chat.id, BUDGET_SELECT_CATEGORY, reply_markup=keyboard)

    def handleBudgetCategoryCallback(self, call) -> None:
        category_id = int(call.data.replace("BUDGET_CAT_", ""))
        categories = dict(self.expense_service.getCategories(call.from_user.id))
        cat_name = categories.get(category_id, "Desconhecida")

        self.state.updateUserState(call.from_user.id, "budget_category_id", category_id)
        self.state.updateUserState(call.from_user.id, "budget_category_name", cat_name)
        self.bot.edit_message_reply_markup(
            call.message.chat.id, call.message.message_id, reply_markup=None
        )
        msg = self.bot.send_message(
            call.message.chat.id,
            BUDGET_SET_PROMPT.format(category=cat_name),
            parse_mode="Markdown",
        )
        self.registerNextHandler(msg, self.process_budget_value)
        self.bot.answer_callback_query(call.id)

    def processBudgetValue(self, message) -> None:
        chat_id = message.chat.id
        user_id = message.from_user.id
        value_str = self._getText(message)

        if self.isCancelCommand(value_str):
            return self.handleCancel(chat_id)

        is_valid, value, error_key = self.validator.validateValue(value_str)
        if not is_valid:
            self.sendError(chat_id, ERROR_MESSAGES.get(error_key, VALUE_INVALID))
            self.registerNextHandler(message, self.process_budget_value)
            return

        user_state = self.state.getUserState(user_id)
        category_id = user_state.get("budget_category_id")
        category_name = user_state.get("budget_category_name", "Desconhecida")

        now = datetime.now()
        self.expense_service.setBudget(user_id, category_id, now.month, now.year, value)
        self.state.clearUserState(user_id)

        self.sendSuccess(
            chat_id,
            BUDGET_SET_SUCCESS.format(amount=value, category=category_name),
        )

    def handleListBudgets(self, message) -> None:
        now = datetime.now()
        user_id = message.from_user.id
        budgets = self.expense_service.getBudgetsForMonth(user_id, now.month, now.year)

        if not budgets:
            self.sendInfo(message.chat.id, NO_BUDGETS)
            return

        text = BUDGET_HEADER
        for b in budgets:
            spent = self.expense_service.getCategoryTotalForMonth(
                user_id, b["category_id"], now.month, now.year
            )
            percent = (spent / b["amount"]) * 100 if b["amount"] > 0 else 0
            text += BUDGET_FORMAT.format(
                category=b["category_name"],
                spent=spent,
                budget=b["amount"],
                percent=percent,
            ) + "\n"
        self.sendInfo(message.chat.id, text)
