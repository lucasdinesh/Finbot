"""Handler for category commands."""
from handlers.BaseHandler import BaseHandler
from services.ExpenseService import ExpenseService
from telebot import types
from Messages import CATEGORIES_HEADER, NO_CATEGORIES, ADD_CATEGORY_CUSTOM_PROMPT, NAME_EMPTY, NAME_TOO_LONG


class CategoryHandler(BaseHandler):

    def __init__(self, bot, state_manager, expense_service: ExpenseService):
        super().__init__(bot, state_manager)
        self.expense_service = expense_service

    def handleListCategories(self, message) -> None:
        user_id = message.from_user.id
        categories = self.expense_service.getCategories(user_id)
        if not categories:
            self.sendInfo(message.chat.id, NO_CATEGORIES)
            return

        text = CATEGORIES_HEADER
        for cat_id, cat_name in categories:
            text += f"📂 {cat_name}\n"

        keyboard = types.InlineKeyboardMarkup()
        keyboard.add(types.InlineKeyboardButton("➕ Nova Categoria", callback_data="CATEGORY_CREATE"))
        self.bot.send_message(message.chat.id, text, reply_markup=keyboard)

    def handleCreateCategoryStart(self, call) -> None:
        self.bot.edit_message_reply_markup(
            call.message.chat.id, call.message.message_id, reply_markup=None
        )
        msg = self.bot.send_message(call.message.chat.id, ADD_CATEGORY_CUSTOM_PROMPT)
        self.registerNextHandler(msg, self.handle_create_category_name)
        self.bot.answer_callback_query(call.id)

    def handleCreateCategoryName(self, message) -> None:
        name = message.text.strip()
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(name):
            return self.handleCancel(chat_id)

        if not name:
            self.sendError(chat_id, NAME_EMPTY)
            self.registerNextHandler(message, self.handle_create_category_name)
            return

        if len(name) > 50:
            self.sendError(chat_id, NAME_TOO_LONG)
            self.registerNextHandler(message, self.handle_create_category_name)
            return

        self.expense_service.createCategory(name, user_id)
        self.sendSuccess(chat_id, f"✅ Categoria *{name}* criada!")
