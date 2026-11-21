"""Handler for recurring expense commands."""
from handlers.BaseHandler import BaseHandler
from services.ExpenseService import ExpenseService
from telebot import types
from Messages import (
    RECURRING_NAME_PROMPT, RECURRING_VALUE_PROMPT, RECURRING_DAY_PROMPT,
    RECURRING_ADD_SUCCESS, RECURRING_HEADER, RECURRING_FORMAT,
    NO_RECURRING, RECURRING_DELETED, RECURRING_SELECT_DELETE,
    ADD_PAYMENT_PROMPT, PAYMENT_PIX, PAYMENT_DINHEIRO, PAYMENT_CREDITO,
    ADD_CATEGORY_PROMPT, CATEGORY_OTHER, ADD_CATEGORY_CUSTOM_PROMPT,
    ADD_PERSON_PROMPT, ADD_PERSON_NEW, ADD_PERSON_NAME_PROMPT, PERSON_INVALID,
    VALUE_INVALID, VALUE_MUST_BE_POSITIVE, NAME_EMPTY, NAME_TOO_LONG,
)
from utils.Validators import ExpenseValidator

PAYMENT_METHODS = {
    "RPAYMENT_PIX": "pix",
    "RPAYMENT_DINHEIRO": "dinheiro",
    "RPAYMENT_CREDITO": "credito",
}


class RecurringHandler(BaseHandler):

    def __init__(self, bot, state_manager, expense_service: ExpenseService):
        super().__init__(bot, state_manager)
        self.expense_service = expense_service
        self.validator = ExpenseValidator()

    def handleAddRecurring(self, message) -> None:
        self.sendInfo(message.chat.id, RECURRING_NAME_PROMPT)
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

        self.state.updateUserState(message.from_user.id, "rec_name", name)
        self.sendInfo(message.chat.id, RECURRING_VALUE_PROMPT)
        self.registerNextHandler(message, self.process_value)

    def processValue(self, message) -> None:
        val_str = message.text.strip()
        if self.isCancelCommand(val_str):
            return self.handleCancel(message.chat.id)

        is_valid, value, err = self.validator.validateValue(val_str)
        if not is_valid:
            self.sendError(message.chat.id, VALUE_INVALID)
            self.registerNextHandler(message, self.process_value)
            return

        self.state.updateUserState(message.from_user.id, "rec_amount", str(value))

        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton(PAYMENT_PIX, callback_data="RPAYMENT_PIX"),
            types.InlineKeyboardButton(PAYMENT_DINHEIRO, callback_data="RPAYMENT_DINHEIRO"),
            types.InlineKeyboardButton(PAYMENT_CREDITO, callback_data="RPAYMENT_CREDITO"),
        )
        self.bot.send_message(message.chat.id, ADD_PAYMENT_PROMPT, reply_markup=keyboard)

    def handlePaymentCallback(self, call) -> None:
        payment = PAYMENT_METHODS.get(call.data)
        if not payment:
            return
        self.state.updateUserState(call.from_user.id, "rec_payment", payment)
        self.bot.edit_message_reply_markup(
            call.message.chat.id, call.message.message_id, reply_markup=None
        )
        self._askPerson(call.message.chat.id, call.from_user.id)
        self.bot.answer_callback_query(call.id)

    def _askPerson(self, chat_id: int, user_id: int) -> None:
        """Ask who owns the recurring expense."""
        people = self.expense_service.getPeople()
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for person_id, person_name in people:
            keyboard.add(
                types.InlineKeyboardButton(person_name, callback_data=f"RPERSON_SEL_{person_id}")
            )
        keyboard.add(types.InlineKeyboardButton(ADD_PERSON_NEW, callback_data="RPERSON_NEW"))
        self.state.updateUserState(user_id, "rec_person", None)
        self.bot.clear_step_handler_by_chat_id(chat_id)
        msg = self.bot.send_message(chat_id, ADD_PERSON_PROMPT, reply_markup=keyboard)
        self.registerNextHandler(msg, self._handle_unexpected_rec_person_text, chat_id, user_id)

    def _handleUnexpectedRecPersonText(self, message, chat_id, user_id):
        text = self._getText(message)
        if self.isCancelCommand(text):
            self.state.clearUserState(user_id)
            return self.handleCancel(chat_id)
        self.sendError(message.chat.id, "❌ Use os botões para selecionar a pessoa.")
        self._askPerson(chat_id, user_id)

    def handlePersonCallback(self, call) -> None:
        """Handle recurring expense person selection."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id

        if call.data == "RPERSON_NEW":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            msg = self.bot.send_message(chat_id, ADD_PERSON_NAME_PROMPT)
            self.registerNextHandler(msg, self.process_new_person)
            self.bot.answer_callback_query(call.id)
            return

        try:
            person_id = int(call.data.replace("RPERSON_SEL_", ""))
        except ValueError:
            self.bot.answer_callback_query(call.id)
            return

        person_name = dict(self.expense_service.getPeople()).get(person_id)
        if person_name:
            self.state.updateUserState(user_id, "rec_person", person_name)
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            self._askCategory(chat_id, user_id)
        self.bot.answer_callback_query(call.id)

    def processNewPerson(self, message) -> None:
        """Create a person and continue the recurring expense flow."""
        name = self._getText(message)
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(name):
            self.state.clearUserState(user_id)
            return self.handleCancel(chat_id)

        try:
            self.expense_service.addPerson(name)
        except ValueError:
            self.sendError(chat_id, PERSON_INVALID)
            self.registerNextHandler(message, self.process_new_person)
            return

        self.state.updateUserState(user_id, "rec_person", name.strip())
        self._askCategory(chat_id, user_id)

    def _askCategory(self, chat_id: int, user_id: int) -> None:
        categories = self.expense_service.getCategories(user_id)
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for cat_id, cat_name in categories:
            keyboard.add(
                types.InlineKeyboardButton(cat_name, callback_data=f"RCAT_{cat_id}")
            )
        keyboard.add(types.InlineKeyboardButton(CATEGORY_OTHER, callback_data="RCAT_OTHER"))
        self.state.updateUserState(user_id, "rec_cat_data", categories)
        self.bot.clear_step_handler_by_chat_id(chat_id)
        msg = self.bot.send_message(chat_id, ADD_CATEGORY_PROMPT, reply_markup=keyboard)
        self.registerNextHandler(msg, self._handle_unexpected_rec_category_text, chat_id, user_id)

    def _handleUnexpectedRecCategoryText(self, message, chat_id, user_id):
        text = self._getText(message)
        if self.isCancelCommand(text):
            self.state.clearUserState(user_id)
            return self.handleCancel(chat_id)
        self.sendError(message.chat.id, "❌ Use os botões para selecionar uma categoria.")
        self._askCategory(chat_id, user_id)

    def handleCategoryCallback(self, call) -> None:
        user_id = call.from_user.id
        chat_id = call.message.chat.id

        if call.data == "RCAT_OTHER":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            msg = self.bot.send_message(chat_id, ADD_CATEGORY_CUSTOM_PROMPT)
            self.registerNextHandler(msg, self.process_custom_category)
            self.bot.answer_callback_query(call.id)
            return

        cat_id = int(call.data.replace("RCAT_", ""))
        self.state.updateUserState(user_id, "rec_category_id", cat_id)
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        self.bot.answer_callback_query(call.id)
        self._askDay(chat_id, user_id)

    def processCustomCategory(self, message) -> None:
        name = message.text.strip()
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(name):
            return self.handleCancel(chat_id)
        if not name:
            self.sendError(chat_id, NAME_EMPTY)
            self.registerNextHandler(message, self.process_custom_category)
            return
        if len(name) > 50:
            self.sendError(chat_id, NAME_TOO_LONG)
            self.registerNextHandler(message, self.process_custom_category)
            return

        cat_id = self.expense_service.createCategory(name, user_id)
        self.state.updateUserState(user_id, "rec_category_id", cat_id)
        self._askDay(chat_id, user_id)

    def _askDay(self, chat_id: int, user_id: int) -> None:
        msg = self.bot.send_message(chat_id, RECURRING_DAY_PROMPT)
        self.registerNextHandler(msg, self.process_day)

    def processDay(self, message) -> None:
        day_str = message.text.strip()
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(day_str):
            return self.handleCancel(chat_id)

        try:
            day = int(day_str)
            if day < 1 or day > 31:
                raise ValueError
        except ValueError:
            self.sendError(chat_id, "❌ Dia inválido! Digite um número entre 1 e 31.")
            self.registerNextHandler(message, self.process_day)
            return

        user_state = self.state.getUserState(user_id)
        name = user_state.get("rec_name", "")
        amount = float(user_state.get("rec_amount", 0))
        payment = user_state.get("rec_payment")
        cat_id = user_state.get("rec_category_id")
        person = user_state.get("rec_person")

        if not person:
            self.sendError(chat_id, "❌ Selecione quem é responsável pela despesa recorrente.")
            self._askPerson(chat_id, user_id)
            return

        self.expense_service.addRecurringExpense(user_id, name, amount, cat_id, payment, day, person)
        self.state.clearUserState(user_id)
        self.sendSuccess(chat_id, RECURRING_ADD_SUCCESS.format(name=name, day=day))

    def handleListRecurring(self, message) -> None:
        items = self.expense_service.getRecurringExpenses(message.from_user.id)
        if not items:
            self.sendInfo(message.chat.id, NO_RECURRING)
            return

        text = RECURRING_HEADER
        for r in items:
            pm = r["payment_method"] or "-"
            text += RECURRING_FORMAT.format(
                name=r["name"],
                amount=r["amount"],
                day=r["day_of_month"],
                payment=pm,
                person=r.get("person") or "Não informado",
            )
        self.sendInfo(message.chat.id, text)

    def handleDeleteRecurring(self, message) -> None:
        items = self.expense_service.getRecurringExpenses(message.from_user.id)
        if not items:
            self.sendInfo(message.chat.id, NO_RECURRING)
            return

        keyboard = types.InlineKeyboardMarkup(row_width=1)
        for r in items:
            keyboard.add(
                types.InlineKeyboardButton(
                    f"{r['name']} — R$ {r['amount']:.2f} (dia {r['day_of_month']})",
                    callback_data=f"RDEL_{r['id']}",
                )
            )
        self.bot.send_message(message.chat.id, RECURRING_SELECT_DELETE, reply_markup=keyboard)
        self.state.updateUserState(message.from_user.id, "rec_delete_items", items)

    def handleDeleteCallback(self, call) -> None:
        rec_id = int(call.data.replace("RDEL_", ""))
        self.expense_service.deleteRecurringExpense(rec_id)
        self.bot.edit_message_reply_markup(
            call.message.chat.id, call.message.message_id, reply_markup=None
        )
        self.bot.send_message(call.message.chat.id, RECURRING_DELETED)
        self.bot.answer_callback_query(call.id)
        self.state.clearUserState(call.from_user.id)
