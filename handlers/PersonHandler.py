"""Handler for per-person reports and the shared people list."""
import os
import re
import tempfile
from datetime import datetime

from handlers.BaseHandler import BaseHandler
from services.ExpenseService import ExpenseService
from services.ReportService import ReportService
from telebot import types
from Messages import (
    PERSON_REPORT_SELECT, PERSON_REPORT_PROMPT, PERSON_EXPORT_CSV,
    PERSON_EXPORT_XLSX, PERSON_EXPORT_ERROR, PERSON_UNKNOWN,
    PEOPLE_HEADER, NO_PEOPLE, PERSON_ADDED, PERSON_REMOVED,
    PERSON_SELECT_DELETE, ADD_PERSON_NAME_PROMPT, PERSON_INVALID,
)


class PersonHandler(BaseHandler):
    """Handles /pessoa reports and the DB-managed people list."""

    def __init__(self, bot, state_manager, report_service: ReportService,
                 expense_service: ExpenseService):
        super().__init__(bot, state_manager)
        self.report_service = report_service
        self.expense_service = expense_service

    # ------------------------------------------------------------------
    # /pessoa
    # ------------------------------------------------------------------

    def handlePersonReport(self, message) -> None:
        """Ask which person to report on."""
        people = self.expense_service.getPeople()

        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for person_id, person_name in people:
            keyboard.add(
                types.InlineKeyboardButton(person_name, callback_data=f"RPT_SEL_{person_id}")
            )
        keyboard.add(
            types.InlineKeyboardButton(PERSON_UNKNOWN, callback_data="RPT_SEL_NONE")
        )

        self.bot.send_message(message.chat.id, PERSON_REPORT_SELECT, reply_markup=keyboard)

    def handlePersonSelect(self, call) -> None:
        """Show the selected person's current-month report."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id

        suffix = call.data.replace("RPT_SEL_", "")
        if suffix == "NONE":
            person = PERSON_UNKNOWN
        else:
            try:
                person_id = int(suffix)
            except ValueError:
                self.bot.answer_callback_query(call.id)
                return
            people = dict(self.expense_service.getPeople())
            person = people.get(person_id)
            if not person:
                self.sendError(chat_id, "❌ Pessoa não encontrada. Atualize a lista com /pessoas.")
                self.bot.answer_callback_query(call.id)
                return

        now = datetime.now()
        summary = self.report_service.getPersonMonthlySummary(person, now.year, now.month)
        previous = self.report_service.getPreviousPersonMonthlySummary(person)
        text = self.report_service.formatPersonSummary(summary, person, previous)

        self.state.updateUserState(user_id, "report_person", person)
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)

        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton(PERSON_EXPORT_CSV, callback_data="RPT_EXPORT_CSV"),
            types.InlineKeyboardButton(PERSON_EXPORT_XLSX, callback_data="RPT_EXPORT_XLSX"),
        )
        chunks = self._splitText(text, 3800)
        for index, chunk in enumerate(chunks):
            markup = keyboard if index == len(chunks) - 1 else None
            self.bot.send_message(chat_id, chunk, parse_mode="Markdown", reply_markup=markup)

        self.bot.answer_callback_query(call.id)

    def handleExport(self, call) -> None:
        """Export the selected person's current-month report as CSV or XLSX."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        person = self.state.getUserState(user_id).get("report_person")

        if not person:
            self.sendError(chat_id, "❌ Selecione uma pessoa primeiro com /pessoa.")
            self.bot.answer_callback_query(call.id)
            return

        now = datetime.now()
        summary = self.report_service.getPersonMonthlySummary(person, now.year, now.month)
        is_xlsx = call.data == "RPT_EXPORT_XLSX"

        path = None
        try:
            if is_xlsx:
                data = self.report_service.buildPersonXlsx(summary, person)
                extension = "xlsx"
            else:
                data = self.report_service.buildPersonCsv(summary, person)
                extension = "csv"

            safe_person = re.sub(r"[^A-Za-z0-9_-]+", "_", person) or "pessoa"
            filename = f"gastos_{safe_person}_{now.year}_{now.month:02d}.{extension}"
            path = os.path.join(tempfile.gettempdir(), filename)
            with open(path, "wb") as handle:
                handle.write(data)

            with open(path, "rb") as document:
                self.bot.send_document(
                    chat_id,
                    document,
                    visible_file_name=filename,
                    caption=f"📤 Gastos de {person} — {now.month:02d}/{now.year}",
                )
        except Exception as e:
            self.sendError(chat_id, PERSON_EXPORT_ERROR.format(error=str(e)[:100]))
        finally:
            if path:
                try:
                    os.remove(path)
                except OSError:
                    pass

        self.bot.answer_callback_query(call.id)

    @staticmethod
    def _splitText(text: str, size: int) -> list[str]:
        """Split long Telegram messages without cutting Markdown entities mid-way."""
        if len(text) <= size:
            return [text]
        chunks = []
        remaining = text
        while len(remaining) > size:
            cut = remaining.rfind("\n", 0, size)
            if cut <= 0:
                cut = size
            chunks.append(remaining[:cut])
            remaining = remaining[cut:].lstrip("\n")
        if remaining:
            chunks.append(remaining)
        return chunks

    # ------------------------------------------------------------------
    # /pessoas, /adicionar_pessoa, /remover_pessoa
    # ------------------------------------------------------------------

    def handleListPeople(self, message) -> None:
        people = self.expense_service.getPeople()
        if not people:
            self.sendInfo(message.chat.id, NO_PEOPLE)
            return

        text = PEOPLE_HEADER
        for _, name in people:
            text += f"• {name}\n"
        self.sendInfo(message.chat.id, text)

    def handleAddPerson(self, message) -> None:
        self.sendInfo(message.chat.id, ADD_PERSON_NAME_PROMPT)
        self.registerNextHandler(message, self.processAddPerson)

    def processAddPerson(self, message) -> None:
        name = self._getText(message)
        chat_id = message.chat.id

        if self.isCancelCommand(name):
            return self.handleCancel(chat_id)

        try:
            self.expense_service.addPerson(name)
        except ValueError:
            self.sendError(chat_id, PERSON_INVALID)
            self.registerNextHandler(message, self.processAddPerson)
            return

        self.sendSuccess(chat_id, PERSON_ADDED.format(name=name.strip()))

    def handleRemovePerson(self, message) -> None:
        people = self.expense_service.getPeople()
        if not people:
            self.sendInfo(message.chat.id, NO_PEOPLE)
            return

        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for person_id, name in people:
            keyboard.add(
                types.InlineKeyboardButton(name, callback_data=f"DELPERSON_{person_id}")
            )
        self.bot.send_message(message.chat.id, PERSON_SELECT_DELETE, reply_markup=keyboard)

    def handleRemovePersonCallback(self, call) -> None:
        try:
            person_id = int(call.data.replace("DELPERSON_", ""))
        except ValueError:
            self.bot.answer_callback_query(call.id)
            return

        people = dict(self.expense_service.getPeople())
        name = people.get(person_id, "")
        self.expense_service.deletePerson(person_id)
        self.bot.edit_message_reply_markup(
            call.message.chat.id, call.message.message_id, reply_markup=None
        )
        self.bot.send_message(
            call.message.chat.id, PERSON_REMOVED.format(name=name)
        )
        self.bot.answer_callback_query(call.id)
