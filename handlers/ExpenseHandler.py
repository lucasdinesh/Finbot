"""Handler for expense-related commands."""
from handlers.BaseHandler import BaseHandler
from services.ExpenseService import ExpenseService
from utils.Validators import ExpenseValidator
from telebot import types
import re

from Messages import (
    ADD_VALUE_PROMPT, ADD_NAME_PROMPT, ADD_DATE_INVALID,
    ADD_INSTALLMENTS_PROMPT, ADD_SUCCESS,
    ADD_PAYMENT_PROMPT, PAYMENT_PIX, PAYMENT_DINHEIRO, PAYMENT_CREDITO,
    ADD_CATEGORY_PROMPT, ADD_CATEGORY_CUSTOM_PROMPT, CATEGORY_OTHER,
    VALUE_INVALID, VALUE_MUST_BE_POSITIVE, NAME_EMPTY, NAME_TOO_LONG,
    NAME_NOT_ALPHANUMERIC,
    INSTALLMENTS_INVALID, INSTALLMENTS_TOO_LARGE, INSTALLMENTS_PROMPT_MORE,
    DELETE_PROMPT, DELETE_ID_INVALID, DELETE_NOT_FOUND,
    DELETE_CONFIRM_PROMPT, DELETE_SUCCESS, DELETE_CANCELLED,
    SEARCH_PROMPT, SEARCH_NO_RESULTS, SEARCH_RESULT_FORMAT,
    EDIT_PROMPT, EDIT_NOT_FOUND, EDIT_FIELD_PROMPT,
    EDIT_FIELD_VALUE, EDIT_FIELD_NAME, EDIT_FIELD_DATE,
    EDIT_FIELD_INSTALLMENTS, EDIT_FIELD_CATEGORY, EDIT_FIELD_PAYMENT,
    EDIT_FIELD_MEMBER, EDIT_NEW_VALUE, EDIT_SUCCESS, EDIT_CANCELLED,
    MEMBER_SELECT_PROMPT, MEMBER_NEW_PROMPT, MEMBER_NEW_BUTTON,
    MEMBER_NOT_INFORMED, MEMBER_SELECT_UNEXPECTED,
    MEMBER_NAME_EMPTY, MEMBER_NAME_TOO_LONG, MEMBER_NOT_FOUND,
)

ERROR_MESSAGES = {
    "VALUE_INVALID": VALUE_INVALID,
    "VALUE_MUST_BE_POSITIVE": VALUE_MUST_BE_POSITIVE,
    "NAME_EMPTY": NAME_EMPTY,
    "NAME_TOO_LONG": NAME_TOO_LONG,
    "NAME_NOT_ALPHANUMERIC": NAME_NOT_ALPHANUMERIC,
    "INSTALLMENTS_INVALID": INSTALLMENTS_INVALID,
    "INSTALLMENTS_TOO_LARGE": INSTALLMENTS_TOO_LARGE,
}

PAYMENT_METHODS = {
    "PAYMENT_PIX": "pix",
    "PAYMENT_DINHEIRO": "dinheiro",
    "PAYMENT_CREDITO": "credito",
}


class ExpenseHandler(BaseHandler):
    """Handles expense-related commands and conversations."""

    def __init__(self, bot, state_manager, expense_service: ExpenseService):
        super().__init__(bot, state_manager)
        self.expense_service = expense_service
        self.validator = ExpenseValidator()

    # ------------------------------------------------------------------
    # /add flow
    # ------------------------------------------------------------------

    def handleAddCommand(self, message) -> None:
        """Handle /add command - start of expense creation flow."""
        self.sendInfo(message.chat.id, ADD_VALUE_PROMPT)
        self.registerNextHandler(message, self.processValue)

    def processValue(self, message) -> None:
        """Step 2: Validate and process expense value."""
        valor_str = self._getText(message)

        if self.isCancelCommand(valor_str):
            return self.handleCancel(message.chat.id)

        is_valid, value, error_key = self.validator.validateValue(valor_str)
        if not is_valid:
            self.sendError(message.chat.id, ERROR_MESSAGES.get(error_key, "Invalid input"))
            self.registerNextHandler(message, self.processValue)
            return

        self.state.updateUserState(message.from_user.id, "valor_despesa", str(value))
        self.sendInfo(message.chat.id, ADD_NAME_PROMPT)
        self.registerNextHandler(message, self.processName)

    def processName(self, message) -> None:
        """Step 3: Validate and process expense name."""
        name = self._getText(message)

        if self.isCancelCommand(name):
            return self.handleCancel(message.chat.id)

        is_valid, error_key = self.validator.validateName(name)
        if not is_valid:
            self.sendError(message.chat.id, ERROR_MESSAGES.get(error_key, "Invalid input"))
            self.registerNextHandler(message, self.processName)
            return

        self.state.updateUserState(message.from_user.id, "name_despesa", name)
        from datetime import datetime
        hoje = datetime.now().strftime("%d-%m-%Y")
        self.sendInfo(message.chat.id, f"Qual a data da despesa? (DD-MM-YYYY) - hoje ({hoje})")
        self.registerNextHandler(message, self.processDate)

    def processDate(self, message) -> None:
        """Step 4: Validate date, then ask payment method."""
        from datetime import datetime
        date_str = self._getText(message)

        if self.isCancelCommand(date_str):
            return self.handleCancel(message.chat.id)

        if date_str.lower() == "hoje":
            date_str = datetime.now().strftime("%d-%m-%Y")
        else:
            date_pattern = re.compile(r'^\d{2}-\d{2}-\d{4}$')
            if not date_pattern.match(date_str):
                self.sendError(message.chat.id, ADD_DATE_INVALID)
                self.registerNextHandler(message, self.processDate)
                return

        selected = datetime.strptime(date_str, "%d-%m-%Y")
        if selected.date() > datetime.now().date():
            self.sendError(message.chat.id, "❌ Data no futuro não permitida! Escolha uma data até hoje.")
            self.registerNextHandler(message, self.processDate)
            return

        self.state.updateUserState(message.from_user.id, "date_despesa", date_str)
        self._askPaymentMethod(message.chat.id)

    def _askPaymentMethod(self, chat_id: int) -> None:
        """Show payment method inline buttons."""
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton(PAYMENT_PIX, callback_data="PAYMENT_PIX"),
            types.InlineKeyboardButton(PAYMENT_DINHEIRO, callback_data="PAYMENT_DINHEIRO"),
            types.InlineKeyboardButton(PAYMENT_CREDITO, callback_data="PAYMENT_CREDITO"),
        )
        self.bot.send_message(chat_id, ADD_PAYMENT_PROMPT, reply_markup=keyboard)

    def handlePaymentCallback(self, call) -> None:
        """Handle payment method selection via inline button."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id

        payment_key = call.data  # e.g. "PAYMENT_PIX"
        payment_method = PAYMENT_METHODS.get(payment_key)
        if not payment_method:
            return

        self.state.updateUserState(user_id, "payment_method", payment_method)
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)

        if payment_method == "credito":
            self.state.updateUserState(user_id, "installment", None)
            self._askInstallments(chat_id, user_id)
        else:
            self.state.updateUserState(user_id, "installment", "1")
            self._askMember(chat_id, user_id)

        self.bot.answer_callback_query(call.id)

    def _askInstallments(self, chat_id: int, user_id: int) -> None:
        """Show installment inline buttons (1-12) + text fallback."""
        keyboard = types.InlineKeyboardMarkup(row_width=6)
        keyboard.add(*[
            types.InlineKeyboardButton(str(i), callback_data=f"INST_{i}")
            for i in range(1, 13)
        ])
        self.bot.send_message(chat_id, ADD_INSTALLMENTS_PROMPT, reply_markup=keyboard)
        msg = self.bot.send_message(chat_id, INSTALLMENTS_PROMPT_MORE)
        self.registerNextHandler(msg, self.processInstallments)

    def handleInstallmentCallback(self, call) -> None:
        """Handle installment button selection in expense flow."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        installment = int(call.data.split("_")[1])
        self.state.updateUserState(user_id, "installment", str(installment))
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        self.bot.clear_step_handler_by_chat_id(chat_id)
        self._askMember(chat_id, user_id)
        self.bot.answer_callback_query(call.id)

    def processInstallments(self, message) -> None:
        """Validate installments, then go to category selection."""
        parcelas_str = self._getText(message)

        if self.isCancelCommand(parcelas_str):
            return self.handleCancel(message.chat.id)

        is_valid, parcelas, error_key = self.validator.validateInstallments(parcelas_str)
        if not is_valid:
            self.sendError(message.chat.id, ERROR_MESSAGES.get(error_key, "Invalid input"))
            self._askInstallments(message.chat.id, message.from_user.id)
            return

        self.state.updateUserState(message.from_user.id, "installment", str(parcelas))
        self._askMember(message.chat.id, message.from_user.id)

    # ------------------------------------------------------------------
    # Member (person) selection
    # ------------------------------------------------------------------

    def _askMember(self, chat_id: int, user_id: int) -> None:
        """Ask who made the expense, with inline member buttons."""
        members = self.expense_service.getMembers(user_id)
        self.state.updateUserState(user_id, "member_id", None)

        if not members:
            self.bot.clear_step_handler_by_chat_id(chat_id)
            msg = self.bot.send_message(chat_id, MEMBER_NEW_PROMPT)
            self.registerNextHandler(msg, self.processMemberName)
            return

        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for member_id, name in members:
            keyboard.add(
                types.InlineKeyboardButton(name, callback_data=f"EXP_MEMBER_{member_id}")
            )
        keyboard.add(
            types.InlineKeyboardButton(MEMBER_NEW_BUTTON, callback_data="EXP_MEMBER_NEW")
        )

        self.state.updateUserState(user_id, "member_options", members)
        self.bot.clear_step_handler_by_chat_id(chat_id)
        msg = self.bot.send_message(chat_id, MEMBER_SELECT_PROMPT, reply_markup=keyboard)
        self.registerNextHandler(msg, self._handleUnexpectedMemberText, chat_id, user_id)

    def _handleUnexpectedMemberText(self, message, chat_id: int, user_id: int) -> None:
        text = self._getText(message)
        if self.isCancelCommand(text):
            self.state.clearUserState(user_id)
            return self.handleCancel(chat_id)
        self.sendError(message.chat.id, MEMBER_SELECT_UNEXPECTED)
        self._askMember(chat_id, user_id)

    def handleMemberCallback(self, call) -> None:
        """Handle member selection (or creation) via inline button."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id

        if call.data == "EXP_MEMBER_NEW":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            self.bot.clear_step_handler_by_chat_id(chat_id)
            msg = self.bot.send_message(chat_id, MEMBER_NEW_PROMPT)
            self.registerNextHandler(msg, self.processMemberName)
            self.bot.answer_callback_query(call.id)
            return

        member_id = int(call.data.replace("EXP_MEMBER_", ""))
        members = dict(self.expense_service.getMembers(user_id))
        member_name = members.get(member_id)
        if member_name is None:
            self.sendError(chat_id, MEMBER_NOT_FOUND)
            self.bot.answer_callback_query(call.id)
            self._askMember(chat_id, user_id)
            return

        self.state.updateUserState(user_id, "member_id", member_id)
        self.state.updateUserState(user_id, "member_name", member_name)
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        self._askCategory(chat_id, user_id)
        self.bot.answer_callback_query(call.id)

    def processMemberName(self, message) -> None:
        """Create a new member from the add-expense flow and continue."""
        name = self._getText(message)
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(name):
            self.state.clearUserState(user_id)
            return self.handleCancel(chat_id)

        try:
            member_id = self.expense_service.createMember(user_id, name)
        except ValueError as e:
            error_key = str(e)
            if error_key == "MEMBER_NAME_EMPTY":
                self.sendError(chat_id, MEMBER_NAME_EMPTY)
            elif error_key == "MEMBER_NAME_TOO_LONG":
                self.sendError(chat_id, MEMBER_NAME_TOO_LONG)
            else:
                self.sendError(chat_id, MEMBER_NAME_EMPTY)
            msg = self.bot.send_message(chat_id, MEMBER_NEW_PROMPT)
            self.registerNextHandler(msg, self.processMemberName)
            return

        self.state.updateUserState(user_id, "member_id", member_id)
        self.state.updateUserState(user_id, "member_name", name.strip())
        self._askCategory(chat_id, user_id)

    # ------------------------------------------------------------------
    # Category selection
    # ------------------------------------------------------------------

    def _askCategory(self, chat_id: int, user_id: int) -> None:
        """Show category inline buttons."""
        categories = self.expense_service.getCategories(user_id)

        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for cat_id, cat_name in categories:
            keyboard.add(
                types.InlineKeyboardButton(cat_name, callback_data=f"CATEGORY_{cat_id}")
            )
        keyboard.add(
            types.InlineKeyboardButton(CATEGORY_OTHER, callback_data="CATEGORY_OTHER")
        )

        self.state.updateUserState(user_id, "category_id", None)
        self.state.updateUserState(user_id, "categories_data", categories)
        self.bot.clear_step_handler_by_chat_id(chat_id)
        msg = self.bot.send_message(chat_id, ADD_CATEGORY_PROMPT, reply_markup=keyboard)
        self.registerNextHandler(msg, self._handleUnexpectedCategoryText, chat_id, user_id)

    def _handleUnexpectedCategoryText(self, message, chat_id, user_id):
        text = self._getText(message)
        if self.isCancelCommand(text):
            return self.handleCancel(chat_id)
        self.sendError(message.chat.id, "❌ Use os botões para selecionar uma categoria.")
        self._askCategory(chat_id, user_id)

    def handleCategoryCallback(self, call) -> None:
        """Handle category selection via inline button."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        self.bot.clear_step_handler_by_chat_id(chat_id)

        if call.data == "CATEGORY_OTHER":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            msg = self.bot.send_message(chat_id, ADD_CATEGORY_CUSTOM_PROMPT)
            self.registerNextHandler(msg, self.processCustomCategory)
            self.bot.answer_callback_query(call.id)
            return

        category_id = int(call.data.replace("CATEGORY_", ""))
        self.state.updateUserState(user_id, "category_id", category_id)
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        self.bot.answer_callback_query(call.id)

        self._saveExpense(chat_id, user_id)

    def processCustomCategory(self, message) -> None:
        """Handle custom category name typed by user."""
        name = self._getText(message)
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(name):
            return self.handleCancel(chat_id)

        if not name:
            self.sendError(chat_id, NAME_EMPTY)
            self.registerNextHandler(message, self.processCustomCategory)
            return

        if len(name) > 50:
            self.sendError(chat_id, NAME_TOO_LONG)
            self.registerNextHandler(message, self.processCustomCategory)
            return

        category_id = self.expense_service.createCategory(name, user_id)
        self.state.updateUserState(user_id, "category_id", category_id)
        self._saveExpense(chat_id, user_id)

    # ------------------------------------------------------------------
    # Save helper
    # ------------------------------------------------------------------

    def _saveExpense(self, chat_id: int, user_id: int) -> None:
        """Save expense and clean up state."""
        self.bot.clear_step_handler_by_chat_id(chat_id)
        user_state = self.state.getUserState(user_id)
        valor_despesa = float(user_state.get("valor_despesa", 0))
        name_despesa = user_state.get("name_despesa", "")
        date_despesa = user_state.get("date_despesa")
        installment = int(user_state.get("installment", 1))
        category_id = user_state.get("category_id")
        payment_method = user_state.get("payment_method")
        member_id = user_state.get("member_id")
        member_name = user_state.get("member_name")

        if member_id is None:
            self._askMember(chat_id, user_id)
            return

        try:
            alert = self.expense_service.createExpense(
                user_id=user_id,
                name=name_despesa,
                amount=valor_despesa,
                installments=installment,
                date=date_despesa,
                category_id=category_id,
                payment_method=payment_method,
                member_id=member_id,
            )
        except ValueError as e:
            error_key = str(e)
            user_msg = ERROR_MESSAGES.get(error_key,
                                           f"❌ Erro ao salvar despesa: {error_key[:100]}")
            self.sendError(chat_id, user_msg)
            self.state.clearUserState(user_id)
            return

        self.state.clearUserState(user_id)

        if payment_method == "credito" and installment > 1:
            inst_line = f"Parcelas: {installment}"
        else:
            inst_line = ""

        person_line = f"Pessoa: {member_name}\n" if member_name else ""

        success_msg = ADD_SUCCESS.format(
            name=name_despesa,
            value=valor_despesa,
            date=date_despesa or "hoje",
            person_line=person_line,
            installments_line=inst_line,
        )
        self.sendSuccess(chat_id, success_msg)

        if alert:
            self.sendWarning(chat_id, alert)

    # ------------------------------------------------------------------
    # /delete flow
    # ------------------------------------------------------------------

    def handleDeleteCommand(self, message) -> None:
        """Handle /delete command - start of expense deletion flow."""
        self.sendInfo(message.chat.id, DELETE_PROMPT)
        self.registerNextHandler(message, self.processDeleteId)

    def processDeleteId(self, message) -> None:
        """Step 1: Get and validate expense ID for deletion."""
        expense_id_str = self._getText(message)

        if self.isCancelCommand(expense_id_str):
            return self.handleCancel(message.chat.id)

        try:
            local_id = int(expense_id_str)
            if local_id <= 0:
                self.sendError(message.chat.id, DELETE_ID_INVALID)
                self.registerNextHandler(message, self.processDeleteId)
                return
        except ValueError:
            self.sendError(message.chat.id, DELETE_ID_INVALID)
            self.registerNextHandler(message, self.processDeleteId)
            return

        try:
            expense = self.expense_service.getExpenseByUserAndLocalId(
                message.from_user.id, local_id
            )
            if not expense:
                self.sendError(message.chat.id, DELETE_NOT_FOUND.format(id=local_id))
                self.registerNextHandler(message, self.processDeleteId)
                return
        except Exception:
            self.sendError(message.chat.id, DELETE_NOT_FOUND.format(id=local_id))
            self.registerNextHandler(message, self.processDeleteId)
            return

        self.state.updateUserState(message.from_user.id, "delete_expense_id", expense.id)
        self.state.updateUserState(message.from_user.id, "delete_expense", expense)

        confirm_msg = DELETE_CONFIRM_PROMPT.format(
            name=expense.name,
            amount=expense.amount,
            installments=expense.installment
        )
        self.sendInfo(message.chat.id, confirm_msg)
        self.registerNextHandler(message, self.processDeleteConfirmation)

    def processDeleteConfirmation(self, message) -> None:
        """Step 2: Process deletion confirmation."""
        confirmation = self._getText(message).lower()

        if self.isCancelCommand(confirmation):
            return self.handleCancel(message.chat.id)

        if confirmation in ['sim', 'yes', 's', 'y']:
            user_state = self.state.getUserState(message.from_user.id)
            expense_id = user_state.get("delete_expense_id")

            if expense_id:
                try:
                    self.expense_service.deleteExpense(expense_id)
                    self.sendSuccess(message.chat.id, DELETE_SUCCESS)
                except Exception as e:
                    self.sendError(message.chat.id, f"❌ Erro ao deletar despesa: {str(e)}")

            self.state.clearUserState(message.from_user.id)
        elif confirmation in ['não', 'no', 'n']:
            self.sendInfo(message.chat.id, DELETE_CANCELLED)
            self.state.clearUserState(message.from_user.id)
        else:
            self.sendError(message.chat.id, "❌ Resposta inválida. Por favor, responda 'sim' ou 'não'.")
            self.registerNextHandler(message, self.processDeleteConfirmation)

    # ------------------------------------------------------------------
    # /search flow
    # ------------------------------------------------------------------

    def handleSearchCommand(self, message) -> None:
        """Handle /search command."""
        self.sendInfo(message.chat.id, SEARCH_PROMPT)
        self.registerNextHandler(message, self.processSearchQuery)

    def processSearchQuery(self, message) -> None:
        """Search expenses by name and show results."""
        query = self._getText(message)
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(query):
            return self.handleCancel(chat_id)

        if not query:
            self.sendError(chat_id, "❌ Digite um nome para buscar.")
            self.registerNextHandler(message, self.processSearchQuery)
            return

        results = self.expense_service.searchExpensesByName(user_id, query)

        if not results:
            self.sendInfo(chat_id, SEARCH_NO_RESULTS.format(query=query))
            return

        member_names = self.expense_service.getMemberNames(user_id)
        for exp in results:
            pm = exp.payment_method or "-"
            member = member_names.get(exp.member_id, MEMBER_NOT_INFORMED)
            text = SEARCH_RESULT_FORMAT.format(
                local_id=exp.local_id,
                name=exp.name,
                amount=exp.amount,
                date=exp.date,
                installment=exp.installment,
                payment_method=pm,
                member=member,
            )
            self.sendInfo(chat_id, text)

    # ------------------------------------------------------------------
    # /edit flow
    # ------------------------------------------------------------------

    def handleEditCommand(self, message) -> None:
        """Handle /edit command."""
        self.sendInfo(message.chat.id, EDIT_PROMPT)
        self.registerNextHandler(message, self.processEditId)

    def processEditId(self, message) -> None:
        """Get expense ID to edit."""
        expense_id_str = self._getText(message)

        if self.isCancelCommand(expense_id_str):
            return self.handleCancel(message.chat.id)

        try:
            local_id = int(expense_id_str)
            if local_id <= 0:
                self.sendError(message.chat.id, "❌ ID inválido!")
                self.registerNextHandler(message, self.processEditId)
                return
        except ValueError:
            self.sendError(message.chat.id, "❌ ID inválido!")
            self.registerNextHandler(message, self.processEditId)
            return

        try:
            expense = self.expense_service.getExpenseByUserAndLocalId(
                message.from_user.id, local_id
            )
            if not expense:
                self.sendError(message.chat.id, EDIT_NOT_FOUND.format(id=local_id))
                self.registerNextHandler(message, self.processEditId)
                return
        except Exception:
            self.sendError(message.chat.id, EDIT_NOT_FOUND.format(id=local_id))
            self.registerNextHandler(message, self.processEditId)
            return

        self.state.updateUserState(message.from_user.id, "edit_expense_id", expense.id)
        self._askEditField(message.chat.id)

    def _askEditField(self, chat_id: int) -> None:
        """Show field selection for editing."""
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton(EDIT_FIELD_VALUE, callback_data="EDIT_VALUE"),
            types.InlineKeyboardButton(EDIT_FIELD_NAME, callback_data="EDIT_NAME"),
            types.InlineKeyboardButton(EDIT_FIELD_DATE, callback_data="EDIT_DATE"),
            types.InlineKeyboardButton(EDIT_FIELD_INSTALLMENTS, callback_data="EDIT_INSTALLMENTS"),
            types.InlineKeyboardButton(EDIT_FIELD_CATEGORY, callback_data="EDIT_CATEGORY"),
            types.InlineKeyboardButton(EDIT_FIELD_PAYMENT, callback_data="EDIT_PAYMENT"),
            types.InlineKeyboardButton(EDIT_FIELD_MEMBER, callback_data="EDIT_MEMBER"),
        )
        self.bot.send_message(chat_id, EDIT_FIELD_PROMPT, reply_markup=keyboard)

    def handleEditFieldCallback(self, call) -> None:
        """Handle field selection for editing."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        field = call.data  # e.g. "EDIT_VALUE"
        self.bot.clear_step_handler_by_chat_id(chat_id)

        if field.startswith("EDIT_MEMBER_"):
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            expense_id = self.state.getUserState(user_id).get("edit_expense_id")

            if field == "EDIT_MEMBER_NEW":
                self.state.updateUserState(user_id, "edit_field", "EDIT_MEMBER")
                msg = self.bot.send_message(chat_id, MEMBER_NEW_PROMPT)
                self.registerNextHandler(msg, self.processEditMemberName)
                self.bot.answer_callback_query(call.id)
                return

            member_id = None if field == "EDIT_MEMBER_NONE" else int(field.replace("EDIT_MEMBER_", ""))
            if expense_id:
                try:
                    self.expense_service.updateExpense(expense_id, member_id=member_id)
                    self.sendSuccess(chat_id, EDIT_SUCCESS)
                except Exception as e:
                    self.sendError(chat_id, f"❌ Erro ao editar: {str(e)[:100]}")
            self.state.clearUserState(user_id)
            self.bot.answer_callback_query(call.id)
            return

        if field.startswith("EDIT_PAY_"):
            payment_map = {
                "EDIT_PAY_PIX": "pix",
                "EDIT_PAY_DINHEIRO": "dinheiro",
                "EDIT_PAY_CREDITO": "credito",
            }
            pm = payment_map.get(field)
            if pm:
                self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
                self._saveEditPayment(chat_id, user_id, pm)
            self.bot.answer_callback_query(call.id)
            return

        if field.startswith("EDIT_CAT_"):
            if field == "EDIT_CAT_OTHER":
                self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
                self.state.updateUserState(user_id, "edit_field", "EDIT_CATEGORY")
                self.bot.clear_step_handler_by_chat_id(chat_id)
                msg = self.bot.send_message(chat_id, ADD_CATEGORY_CUSTOM_PROMPT)
                self.registerNextHandler(msg, self.processEditValue)
                self.bot.answer_callback_query(call.id)
                return
            category_id = int(field.replace("EDIT_CAT_", ""))
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            expense_id = self.state.getUserState(user_id).get("edit_expense_id")
            if expense_id:
                try:
                    self.expense_service.updateExpense(expense_id, category_id=category_id)
                    self.sendSuccess(chat_id, EDIT_SUCCESS)
                except Exception as e:
                    self.sendError(chat_id, f"❌ Erro ao editar: {str(e)[:100]}")
            self.state.clearUserState(user_id)
            self.bot.answer_callback_query(call.id)
            return

        if field.startswith("EDIT_INST_"):
            if field == "EDIT_INST_OTHER":
                self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
                self.state.updateUserState(user_id, "edit_field", "EDIT_INSTALLMENTS")
                self.bot.clear_step_handler_by_chat_id(chat_id)
                msg = self.bot.send_message(chat_id, INSTALLMENTS_PROMPT_MORE)
                self.registerNextHandler(msg, self.processEditValue)
                self.bot.answer_callback_query(call.id)
                return
            installment = int(field.replace("EDIT_INST_", ""))
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            expense_id = self.state.getUserState(user_id).get("edit_expense_id")
            if expense_id:
                try:
                    self.expense_service.updateExpense(expense_id, installment=installment)
                    self.sendSuccess(chat_id, EDIT_SUCCESS)
                except Exception as e:
                    self.sendError(chat_id, f"❌ Erro ao editar: {str(e)[:100]}")
            self.state.clearUserState(user_id)
            self.bot.answer_callback_query(call.id)
            return

        field_map = {
            "EDIT_VALUE": "valor",
            "EDIT_NAME": "nome",
            "EDIT_DATE": "data",
            "EDIT_INSTALLMENTS": "parcelas",
            "EDIT_CATEGORY": "categoria",
            "EDIT_PAYMENT": "forma de pagamento",
            "EDIT_MEMBER": "pessoa",
        }
        field_name = field_map.get(field, "")
        if not field_name:
            return

        self.state.updateUserState(user_id, "edit_field", field)
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)

        if field == "EDIT_PAYMENT":
            self._askEditPayment(chat_id, user_id)
        elif field == "EDIT_CATEGORY":
            self._askEditCategory(chat_id, user_id)
        elif field == "EDIT_INSTALLMENTS":
            self._askEditInstallments(chat_id, user_id)
        elif field == "EDIT_MEMBER":
            self._askEditMember(chat_id, user_id)
        else:
            expense_id = self.state.getUserState(user_id).get("edit_expense_id")
            current_value = ""
            if expense_id:
                expense = self.expense_service.getExpenseById(expense_id)
                if expense:
                    if field == "EDIT_VALUE":
                        current_value = f"R$ {expense.amount:.2f}"
                    elif field == "EDIT_NAME":
                        current_value = expense.name
                    elif field == "EDIT_DATE":
                        current_value = expense.date
                    elif field == "EDIT_INSTALLMENTS":
                        current_value = str(expense.installment)
                    elif field == "EDIT_CATEGORY":
                        cats = self.expense_service.getCategories(user_id)
                        for cid, cname in cats:
                            if cid == expense.category_id:
                                current_value = cname
                                break
                        if not current_value:
                            current_value = str(expense.category_id)

            msg = self.bot.send_message(
                chat_id,
                f"✏️ Valor atual: *{current_value}*\nDigite o novo valor ou 'ok' para manter:",
                parse_mode="Markdown",
            )
            self.registerNextHandler(msg, self.processEditValue)
        self.bot.answer_callback_query(call.id)

    def _askEditMember(self, chat_id: int, user_id: int) -> None:
        """Show member inline buttons (or None) during edit."""
        members = self.expense_service.getMembers(user_id)
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for member_id, name in members:
            keyboard.add(
                types.InlineKeyboardButton(name, callback_data=f"EDIT_MEMBER_{member_id}")
            )
        keyboard.add(
            types.InlineKeyboardButton(MEMBER_NOT_INFORMED, callback_data="EDIT_MEMBER_NONE"),
            types.InlineKeyboardButton(MEMBER_NEW_BUTTON, callback_data="EDIT_MEMBER_NEW"),
        )
        self.state.updateUserState(user_id, "edit_field", "EDIT_MEMBER")
        self.bot.send_message(chat_id, MEMBER_SELECT_PROMPT, reply_markup=keyboard)

    def processEditMemberName(self, message) -> None:
        """Create a new member during edit and assign it to the expense."""
        name = self._getText(message)
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(name):
            self.state.clearUserState(user_id)
            return self.handleCancel(chat_id)

        try:
            member_id = self.expense_service.createMember(user_id, name)
        except ValueError as e:
            error_key = str(e)
            if error_key == "MEMBER_NAME_TOO_LONG":
                self.sendError(chat_id, MEMBER_NAME_TOO_LONG)
            else:
                self.sendError(chat_id, MEMBER_NAME_EMPTY)
            msg = self.bot.send_message(chat_id, MEMBER_NEW_PROMPT)
            self.registerNextHandler(msg, self.processEditMemberName)
            return

        expense_id = self.state.getUserState(user_id).get("edit_expense_id")
        if not expense_id:
            self.sendError(chat_id, "❌ Erro: sessão de edição expirou.")
            self.state.clearUserState(user_id)
            return

        try:
            self.expense_service.updateExpense(expense_id, member_id=member_id)
            self.sendSuccess(chat_id, EDIT_SUCCESS)
        except Exception as e:
            self.sendError(chat_id, f"❌ Erro ao editar: {str(e)[:100]}")
        self.state.clearUserState(user_id)

    def _askEditPayment(self, chat_id: int, user_id: int) -> None:
        """Show payment method inline buttons during edit."""
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton(PAYMENT_PIX, callback_data="EDIT_PAY_PIX"),
            types.InlineKeyboardButton(PAYMENT_DINHEIRO, callback_data="EDIT_PAY_DINHEIRO"),
            types.InlineKeyboardButton(PAYMENT_CREDITO, callback_data="EDIT_PAY_CREDITO"),
        )
        self.state.updateUserState(user_id, "edit_field", "EDIT_PAYMENT")
        self.bot.send_message(chat_id, ADD_PAYMENT_PROMPT, reply_markup=keyboard)

    def _askEditCategory(self, chat_id: int, user_id: int) -> None:
        """Show category inline buttons during edit."""
        categories = self.expense_service.getCategories(user_id)
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for cat_id, cat_name in categories:
            keyboard.add(
                types.InlineKeyboardButton(cat_name, callback_data=f"EDIT_CAT_{cat_id}")
            )
        keyboard.add(
            types.InlineKeyboardButton(CATEGORY_OTHER, callback_data="EDIT_CAT_OTHER")
        )
        self.bot.clear_step_handler_by_chat_id(chat_id)
        msg = self.bot.send_message(chat_id, ADD_CATEGORY_PROMPT, reply_markup=keyboard)
        self.registerNextHandler(msg, self._handleUnexpectedEditCategoryText, chat_id, user_id)

    def _handleUnexpectedEditCategoryText(self, message, chat_id, user_id):
        text = self._getText(message)
        if self.isCancelCommand(text):
            self.state.clearUserState(user_id)
            return self.handleCancel(chat_id)
        self.sendError(message.chat.id, "❌ Use os botões para selecionar uma categoria.")
        self._askEditCategory(chat_id, user_id)

    def _askEditInstallments(self, chat_id: int, user_id: int) -> None:
        """Show installment inline buttons (1-12) during edit, with text fallback."""
        self.bot.clear_step_handler_by_chat_id(chat_id)
        keyboard = types.InlineKeyboardMarkup(row_width=6)
        keyboard.add(*[
            types.InlineKeyboardButton(str(i), callback_data=f"EDIT_INST_{i}")
            for i in range(1, 13)
        ])
        self.bot.send_message(chat_id, ADD_INSTALLMENTS_PROMPT, reply_markup=keyboard)
        msg = self.bot.send_message(chat_id, INSTALLMENTS_PROMPT_MORE)
        self.registerNextHandler(msg, self.processEditValue)

    def _saveEditPayment(self, chat_id: int, user_id: int, payment_method: str) -> None:
        """Save payment method edit and finish."""
        expense_id = self.state.getUserState(user_id).get("edit_expense_id")
        if not expense_id:
            return
        self.expense_service.updateExpense(expense_id, payment_method=payment_method)
        self.sendSuccess(chat_id, EDIT_SUCCESS)
        self.state.clearUserState(user_id)

    def processEditValue(self, message) -> None:
        """Process the new value for the field being edited."""
        user_id = message.from_user.id
        chat_id = message.chat.id
        new_value = self._getText(message)

        if self.isCancelCommand(new_value):
            return self.handleCancel(chat_id)

        user_state = self.state.getUserState(user_id)
        field = user_state.get("edit_field")
        expense_id = user_state.get("edit_expense_id")

        if not field or not expense_id:
            self.sendError(chat_id, "❌ Erro: sessão de edição expirou.")
            return

        update_kwargs = {}

        if self.isAcceptCommand(new_value):
            expense = self.expense_service.getExpenseById(expense_id)
            if not expense:
                self.sendError(chat_id, "❌ Despesa não encontrada.")
                return
            if field == "EDIT_VALUE":
                update_kwargs["amount"] = expense.amount
            elif field == "EDIT_NAME":
                update_kwargs["name"] = expense.name
            elif field == "EDIT_DATE":
                update_kwargs["date"] = expense.date
            elif field == "EDIT_INSTALLMENTS":
                update_kwargs["installment"] = expense.installment
            elif field == "EDIT_CATEGORY":
                update_kwargs["category_id"] = expense.category_id
            elif field == "EDIT_PAYMENT":
                update_kwargs["payment_method"] = expense.payment_method
            elif field == "EDIT_MEMBER":
                update_kwargs["member_id"] = expense.member_id
            if update_kwargs:
                try:
                    self.expense_service.updateExpense(expense_id, **update_kwargs)
                    self.sendSuccess(chat_id, EDIT_SUCCESS)
                except Exception as e:
                    self.sendError(chat_id, f"❌ Erro ao editar: {str(e)[:100]}")
                self.state.clearUserState(user_id)
            return

        if field == "EDIT_VALUE":
            is_valid, val, err = self.validator.validateValue(new_value)
            if not is_valid:
                self.sendError(chat_id, ERROR_MESSAGES.get(err, "Valor inválido"))
                msg = self.bot.send_message(chat_id, "✏️ Digite o novo valor:")
                self.registerNextHandler(msg, self.processEditValue)
                return
            update_kwargs["amount"] = val

        elif field == "EDIT_NAME":
            is_valid, err = self.validator.validateName(new_value)
            if not is_valid:
                self.sendError(chat_id, ERROR_MESSAGES.get(err, "Nome inválido"))
                msg = self.bot.send_message(chat_id, "✏️ Digite o novo nome:")
                self.registerNextHandler(msg, self.processEditValue)
                return
            update_kwargs["name"] = new_value

        elif field == "EDIT_DATE":
            date_pattern = re.compile(r'^\d{2}-\d{2}-\d{4}$')
            if not date_pattern.match(new_value):
                self.sendError(chat_id, "❌ Data inválida! Use DD-MM-YYYY.")
                msg = self.bot.send_message(chat_id, "✏️ Digite a nova data:")
                self.registerNextHandler(msg, self.processEditValue)
                return
            update_kwargs["date"] = new_value

        elif field == "EDIT_INSTALLMENTS":
            is_valid, val, err = self.validator.validateInstallments(new_value)
            if not is_valid:
                self.sendError(chat_id, ERROR_MESSAGES.get(err, "Parcelas inválidas"))
                self._askEditInstallments(chat_id, user_id)
                return
            update_kwargs["installment"] = val

        elif field == "EDIT_CATEGORY":
            categories = self.expense_service.getCategories(user_id)
            found = None
            for cid, cname in categories:
                if cname.lower() == new_value.lower():
                    found = cid
                    break
            if found is None:
                found = self.expense_service.createCategory(new_value, user_id)
            update_kwargs["category_id"] = found

        elif field == "EDIT_PAYMENT":
            pm = new_value.lower().strip()
            if pm not in ("pix", "dinheiro", "credito"):
                self.sendError(chat_id, "❌ Forma de pagamento inválida! Use: Pix, Dinheiro ou Crédito.")
                msg = self.bot.send_message(chat_id, "✏️ Digite a forma de pagamento:")
                self.registerNextHandler(msg, self.processEditValue)
                return
            update_kwargs["payment_method"] = pm

        if update_kwargs:
            try:
                self.expense_service.updateExpense(expense_id, **update_kwargs)
                self.sendSuccess(chat_id, EDIT_SUCCESS)
            except Exception as e:
                self.sendError(chat_id, f"❌ Erro ao editar: {str(e)[:100]}")

        self.state.clearUserState(user_id)