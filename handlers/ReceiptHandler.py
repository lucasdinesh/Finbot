"""Handler for receipt scanning via photo messages."""
import concurrent.futures
import logging

from handlers.BaseHandler import BaseHandler

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
from services.ExpenseService import ExpenseService
from services.OcrService import OcrService
from Messages import (
    SCAN_PROMPT, SCAN_PROCESSING, SCAN_ERROR, SCAN_NO_TEXT,
    SCAN_CONFIRM, SCAN_CONFIRM_LOW_CONFIDENCE, ADD_CANCELLED,
    SCAN_EDIT_VALUE, SCAN_EDIT_NAME, SCAN_EDIT_DATE, SCAN_EDIT_INSTALLMENTS,
    SCAN_NO_AMOUNT, ADD_SUCCESS, VALUE_INVALID, VALUE_MUST_BE_POSITIVE,
    NAME_EMPTY, NAME_TOO_LONG, NAME_NOT_ALPHANUMERIC,
    DATE_NOT_SPECIFIED,
    INSTALLMENTS_INVALID, INSTALLMENTS_TOO_LARGE, INSTALLMENTS_PROMPT_MORE, ADD_INSTALLMENTS_PROMPT,
    ADD_PAYMENT_PROMPT, PAYMENT_PIX, PAYMENT_DINHEIRO, PAYMENT_CREDITO,
    ADD_CATEGORY_PROMPT, ADD_CATEGORY_CUSTOM_PROMPT, CATEGORY_OTHER,
)
from utils.Validators import ExpenseValidator
from telebot import types


class ReceiptHandler(BaseHandler):
    """Handles receipt scanning OCR flow."""

    def __init__(self, bot, state_manager,
                 expense_service: ExpenseService,
                 ocr_service: OcrService):
        super().__init__(bot, state_manager)
        self.expense_service = expense_service
        self.ocr = ocr_service
        self.validator = ExpenseValidator()

    _ERROR_MAP = {
        "VALUE_INVALID": VALUE_INVALID,
        "VALUE_MUST_BE_POSITIVE": VALUE_MUST_BE_POSITIVE,
        "NAME_EMPTY": NAME_EMPTY,
        "NAME_TOO_LONG": NAME_TOO_LONG,
        "NAME_NOT_ALPHANUMERIC": NAME_NOT_ALPHANUMERIC,
        "DATE_NOT_SPECIFIED": DATE_NOT_SPECIFIED,
        "INSTALLMENTS_INVALID": INSTALLMENTS_INVALID,
        "INSTALLMENTS_TOO_LARGE": INSTALLMENTS_TOO_LARGE,
    }

    PAYMENT_METHODS = {
        "RCPAYMENT_PIX": "pix",
        "RCPAYMENT_DINHEIRO": "dinheiro",
        "RCPAYMENT_CREDITO": "credito",
    }

    # ------------------------------------------------------------------
    # Entry points
    # ------------------------------------------------------------------

    def handleScanCommand(self, message) -> None:
        """Handle /foto command."""
        logger.info("User %d sent /foto command", message.from_user.id)
        if message.photo:
            self._processPhoto(message)
        else:
            logger.info("No photo in /foto command, sending prompt")
            self.sendInfo(message.chat.id, SCAN_PROMPT)

    def handlePhotoMessage(self, message) -> None:
        """Handle any unsolicited photo message."""
        logger.info("User %d sent a photo", message.from_user.id)
        self._processPhoto(message)

    # ------------------------------------------------------------------
    # Core OCR processing
    # ------------------------------------------------------------------

    def _ocrAndParse(self, image_bytes: bytes) -> dict:
        """Run OCR extraction and receipt parsing (may include LLM inference)."""
        logger.info("=== OCR + PARSE START ===")
        ocr_results = self.ocr.extractText(image_bytes)
        if not ocr_results:
            logger.warning("OCR returned no results")
            return {"empty": True}
        logger.info("OCR returned %d lines — sending to parser", len(ocr_results))
        result = self.ocr.parseReceipt(ocr_results)
        logger.info("=== OCR + PARSE END ===")
        return result

    def _processPhoto(self, message) -> None:
        """Download photo, run OCR + AI parsing, show result with confirmation."""
        chat_id = message.chat.id
        user_id = message.from_user.id
        logger.info("=== RECEIPT FLOW START (user=%d) ===", user_id)

        status_msg = self.bot.send_message(chat_id, SCAN_PROCESSING)

        try:
            file_id = message.photo[-1].file_id
            file_info = self.bot.get_file(file_id)
            logger.info("Downloading photo file_id=%s", file_id)
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                image_bytes = pool.submit(
                    self.bot.download_file, file_info.file_path
                ).result(timeout=60)
            logger.info("Photo downloaded (%d bytes)", len(image_bytes))
        except concurrent.futures.TimeoutError:
            logger.error("Photo download timed out")
            self.bot.edit_message_text(SCAN_ERROR, chat_id, status_msg.message_id)
            return
        except Exception as e:
            logger.error("Photo download failed: %s", e)
            self.bot.edit_message_text(SCAN_ERROR, chat_id, status_msg.message_id)
            import traceback
            traceback.print_exc()
            return

        try:
            logger.info("Starting OCR + parse")
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(self._ocr_and_parse, image_bytes)
                try:
                    parsed = future.result(timeout=180)
                except concurrent.futures.TimeoutError:
                    if future.done():
                        parsed = future.result()
                    else:
                        raise
            logger.info("OCR + parse completed")
        except concurrent.futures.TimeoutError:
            logger.error("OCR + parse timed out after 180s")
            self.bot.edit_message_text(SCAN_ERROR, chat_id, status_msg.message_id)
            return
        except Exception as e:
            logger.error("OCR + parse failed: %s", e)
            self.bot.edit_message_text(SCAN_ERROR, chat_id, status_msg.message_id)
            import traceback
            traceback.print_exc()
            return

        if parsed.get("empty"):
            logger.warning("No text detected in image")
            self.bot.edit_message_text(SCAN_NO_TEXT, chat_id, status_msg.message_id)
            return

        self.state.setReceiptState(user_id, {
            "step": "confirming",
            "parsed_data": parsed,
        })

        self.bot.delete_message(chat_id, status_msg.message_id)
        logger.info("Parsed data — amount=%s, store_name=%s, date=%s, conf=%.4f",
                     parsed.get("amount"), parsed.get("store_name"),
                     parsed.get("date"), parsed.get("confidence", 0))

        if parsed["amount"] is None or parsed["amount"] <= 0:
            logger.info("No amount detected — starting manual input")
            self._startManualValue(chat_id, user_id)
            return

        text = SCAN_CONFIRM.format(
            store_name=parsed["store_name"] or "Não identificado",
            amount=parsed["amount"],
            date=parsed["date"] or "Não identificada",
        )

        keyboard = types.InlineKeyboardMarkup(row_width=3)
        keyboard.add(
            types.InlineKeyboardButton("Sim ✅", callback_data="RECEIPT_CONFIRM"),
            types.InlineKeyboardButton("Editar ✏️", callback_data="RECEIPT_EDIT"),
            types.InlineKeyboardButton("Cancelar ❌", callback_data="RECEIPT_CANCEL"),
        )
        self.bot.send_message(chat_id, text, parse_mode="Markdown",
                              reply_markup=keyboard)

    # ------------------------------------------------------------------
    # Callback handlers
    # ------------------------------------------------------------------

    def handleConfirm(self, call) -> None:
        """User confirmed the parsed data."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        logger.info("User %d confirmed receipt data", user_id)

        receipt_state = self.state.getReceiptState(user_id)
        if not receipt_state:
            logger.warning("User %d has no pending receipt state", user_id)
            self.bot.answer_callback_query(call.id, "Nenhum dado pendente.")
            return

        parsed = receipt_state.get("parsed_data", {})
        amount = parsed.get("amount")
        name = parsed.get("store_name", "Despesa")

        if amount is None or amount <= 0:
            logger.warning("User %d confirmed but amount is invalid: %s", user_id, amount)
            self.bot.answer_callback_query(call.id, "Valor não identificado.")
            return

        self.state.updateReceiptState(user_id, "message_id", call.message.message_id)
        self._askReceiptPayment(chat_id, user_id, call)

    def handleEdit(self, call) -> None:
        """User wants to edit the parsed data -> show field selection."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        logger.info("User %d started editing receipt data", user_id)

        receipt_state = self.state.getReceiptState(user_id)
        if not receipt_state:
            self.bot.answer_callback_query(call.id, "Nenhum dado pendente.")
            return

        self.state.updateReceiptState(user_id, "step", "field_selection")
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id,
                                           reply_markup=None)
        self._showEditFieldSelection(chat_id, user_id)
        self.bot.answer_callback_query(call.id)

    def handleEditField(self, call) -> None:
        """Handle field selection callback from edit flow."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        logger.info("User %d selected field: %s", user_id, call.data)

        receipt_state = self.state.getReceiptState(user_id)
        if not receipt_state:
            self.bot.answer_callback_query(call.id, "Nenhum dado pendente.")
            return

        parsed = receipt_state.get("parsed_data", {})

        if call.data == "RECEIPT_EDIT_FIELD_VALUE":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id,
                                               reply_markup=None)
            self.state.updateReceiptState(user_id, "step", "editing_value")
            current_amount = parsed.get("amount")
            if current_amount:
                msg = self.bot.send_message(
                    chat_id, SCAN_EDIT_VALUE.format(current=current_amount),
                    parse_mode="Markdown",
                )
            else:
                msg = self.bot.send_message(chat_id, "✏️ Digite o valor da despesa:")
            self.registerNextHandler(msg, self._handle_edit_value)

        elif call.data == "RECEIPT_EDIT_FIELD_NAME":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id,
                                               reply_markup=None)
            self.state.updateReceiptState(user_id, "step", "editing_name")
            current_name = str(parsed.get("store_name") or "Despesa")
            msg = self.bot.send_message(
                chat_id, SCAN_EDIT_NAME.format(current=current_name),
                parse_mode="Markdown",
            )
            self.registerNextHandler(msg, self._handle_edit_name)

        elif call.data == "RECEIPT_EDIT_FIELD_DATE":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id,
                                               reply_markup=None)
            self.state.updateReceiptState(user_id, "step", "editing_date")
            current_date = parsed.get("date") or "não identificada"
            msg = self.bot.send_message(
                chat_id, SCAN_EDIT_DATE.format(current=current_date),
                parse_mode="Markdown",
            )
            self.registerNextHandler(msg, self._handle_edit_date)

        elif call.data == "RECEIPT_EDIT_FIELD_INSTALLMENTS":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id,
                                               reply_markup=None)
            self.state.updateReceiptState(user_id, "step", "editing_installments")
            current_inst = parsed.get("installments", 1)
            msg = self.bot.send_message(
                chat_id, SCAN_EDIT_INSTALLMENTS.format(current=current_inst),
                parse_mode="Markdown",
            )
            self.registerNextHandler(msg, self._handle_edit_installments)

        elif call.data == "RECEIPT_EDIT_DONE":
            self.state.updateReceiptState(user_id, "step", "awaiting_payment")
            self._askReceiptPayment(chat_id, user_id, call)

        self.bot.answer_callback_query(call.id)

    def _showEditFieldSelection(self, chat_id: int, user_id: int) -> None:
        """Show inline buttons for which field to edit."""
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton("Valor 💵", callback_data="RECEIPT_EDIT_FIELD_VALUE"),
            types.InlineKeyboardButton("Estabelecimento 🏪", callback_data="RECEIPT_EDIT_FIELD_NAME"),
            types.InlineKeyboardButton("Data 📅", callback_data="RECEIPT_EDIT_FIELD_DATE"),
            types.InlineKeyboardButton("Parcelas 📦", callback_data="RECEIPT_EDIT_FIELD_INSTALLMENTS"),
            types.InlineKeyboardButton("Pronto ✅", callback_data="RECEIPT_EDIT_DONE"),
        )
        self.bot.send_message(chat_id, "✏️ Escolha o campo que deseja corrigir:",
                              reply_markup=keyboard)

    def handleCancelAction(self, call) -> None:
        """User cancelled the receipt operation."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        logger.info("User %d cancelled receipt operation", user_id)

        self.state.clearReceiptState(user_id)
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id,
                                           reply_markup=None)
        self.bot.send_message(chat_id, ADD_CANCELLED)
        self.bot.answer_callback_query(call.id, "Operação cancelada.")

    # ------------------------------------------------------------------
    # Payment & category selection for receipt flow
    # ------------------------------------------------------------------

    def _askReceiptPayment(self, chat_id: int, user_id: int, call=None) -> None:
        """Ask payment method before saving."""
        if call:
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            self.bot.answer_callback_query(call.id)
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton(PAYMENT_PIX, callback_data="RCPAYMENT_PIX"),
            types.InlineKeyboardButton(PAYMENT_DINHEIRO, callback_data="RCPAYMENT_DINHEIRO"),
            types.InlineKeyboardButton(PAYMENT_CREDITO, callback_data="RCPAYMENT_CREDITO"),
        )
        self.state.updateReceiptState(user_id, "step", "awaiting_payment")
        self.bot.send_message(chat_id, ADD_PAYMENT_PROMPT, reply_markup=keyboard)

    def handleReceiptPaymentCallback(self, call) -> None:
        """Handle payment method selection in receipt flow."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        payment_method = self.PAYMENT_METHODS.get(call.data)
        if not payment_method:
            return

        logger.info("User %d selected payment: %s", user_id, payment_method)
        self.state.updateReceiptState(user_id, "payment_method", payment_method)
        self.state.updateReceiptState(user_id, "step", "awaiting_category")
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)

        if payment_method == "credito":
            self.state.updateReceiptState(user_id, "step", "awaiting_installments")
            self._askReceiptInstallments(chat_id, user_id)
            self.bot.answer_callback_query(call.id)
            return
        else:
            self.state.updateReceiptState(user_id, "parsed_data", {
                **self.state.getReceiptState(user_id).get("parsed_data", {}),
                "installments": 1,
            })

        self._askReceiptCategory(chat_id, user_id)
        self.bot.answer_callback_query(call.id)

    def _askReceiptInstallments(self, chat_id: int, user_id: int) -> None:
        """Show installment inline buttons (1-12) + text fallback in receipt flow."""
        keyboard = types.InlineKeyboardMarkup(row_width=6)
        keyboard.add(*[
            types.InlineKeyboardButton(str(i), callback_data=f"RCINST_{i}")
            for i in range(1, 13)
        ])
        self.bot.send_message(chat_id, ADD_INSTALLMENTS_PROMPT, reply_markup=keyboard)
        msg = self.bot.send_message(chat_id, INSTALLMENTS_PROMPT_MORE)
        self.registerNextHandler(msg, self._handle_receipt_installments)

    def handleReceiptInstallmentCallback(self, call) -> None:
        """Handle installment button selection in receipt flow."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        receipt_state = self.state.getReceiptState(user_id)
        parsed = receipt_state.get("parsed_data", {}) if receipt_state else {}
        installment = int(call.data.split("_")[1])
        self.state.updateReceiptState(user_id, "parsed_data", {
            **parsed,
            "installments": installment,
        })
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        self._askReceiptCategory(chat_id, user_id)
        self.bot.answer_callback_query(call.id)

    def _handleReceiptInstallments(self, message) -> None:
        """Handle installment input when credit is selected in receipt flow."""
        user_id = message.from_user.id
        chat_id = message.chat.id

        if self.isCancelCommand(message.text):
            self.state.clearReceiptState(user_id)
            self.handleCancel(chat_id)
            return

        is_valid, installments, error_key = self.validator.validateInstallments(self._getText(message))
        if not is_valid:
            self.sendError(chat_id, self._ERROR_MAP.get(error_key, "Número de parcelas inválido"))
            self._askReceiptInstallments(chat_id, user_id)
            return

        self.state.updateReceiptState(user_id, "parsed_data", {
            **self.state.getReceiptState(user_id).get("parsed_data", {}),
            "installments": installments,
        })
        self._askReceiptCategory(chat_id, user_id)

    def _askReceiptCategory(self, chat_id: int, user_id: int) -> None:
        """Show category inline buttons."""
        categories = self.expense_service.getCategories(user_id)
        self.state.updateReceiptState(user_id, "categories_data", categories)
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for cat_id, cat_name in categories:
            keyboard.add(
                types.InlineKeyboardButton(cat_name, callback_data=f"RCCAT_{cat_id}")
            )
        keyboard.add(
            types.InlineKeyboardButton(CATEGORY_OTHER, callback_data="RCCAT_OTHER")
        )
        self.bot.clear_step_handler_by_chat_id(chat_id)
        msg = self.bot.send_message(chat_id, ADD_CATEGORY_PROMPT, reply_markup=keyboard)
        self.registerNextHandler(msg, self._handle_unexpected_receipt_category_text, chat_id, user_id)

    def _handleUnexpectedReceiptCategoryText(self, message, chat_id, user_id):
        text = self._getText(message)
        if self.isCancelCommand(text):
            self.state.clearReceiptState(user_id)
            return self.handleCancel(chat_id)
        self.sendError(message.chat.id, "❌ Use os botões para selecionar uma categoria.")
        self._askReceiptCategory(chat_id, user_id)

    def handleReceiptCategoryCallback(self, call) -> None:
        """Handle category selection in receipt flow."""
        user_id = call.from_user.id
        chat_id = call.message.chat.id
        receipt_state = self.state.getReceiptState(user_id)
        if not receipt_state:
            self.bot.answer_callback_query(call.id, "Nenhum dado pendente.")
            return

        if call.data == "RCCAT_OTHER":
            self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
            msg = self.bot.send_message(chat_id, ADD_CATEGORY_CUSTOM_PROMPT)
            self.registerNextHandler(msg, self._handle_custom_category)
            self.bot.answer_callback_query(call.id)
            return

        category_id = int(call.data.replace("RCCAT_", ""))
        self.state.updateReceiptState(user_id, "category_id", category_id)
        self.bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        self.bot.answer_callback_query(call.id)

        self._finalizeReceiptExpense(chat_id, user_id, call)

    def _handleCustomCategory(self, message) -> None:
        """Handle custom category name from receipt flow."""
        name = self._getText(message)
        chat_id = message.chat.id
        user_id = message.from_user.id

        if self.isCancelCommand(name):
            self.state.clearReceiptState(user_id)
            self.handleCancel(chat_id)
            return

        if not name:
            self.sendError(chat_id, NAME_EMPTY)
            msg = self.bot.send_message(chat_id, ADD_CATEGORY_CUSTOM_PROMPT)
            self.registerNextHandler(msg, self._handle_custom_category)
            return

        if len(name) > 50:
            self.sendError(chat_id, NAME_TOO_LONG)
            msg = self.bot.send_message(chat_id, ADD_CATEGORY_CUSTOM_PROMPT)
            self.registerNextHandler(msg, self._handle_custom_category)
            return

        category_id = self.expense_service.createCategory(name, user_id)
        self.state.updateReceiptState(user_id, "category_id", category_id)
        self._finalizeReceiptExpense(chat_id, user_id)

    def _finalizeReceiptExpense(self, chat_id: int, user_id: int, call=None) -> None:
        """Save expense after payment + category are selected."""
        receipt_state = self.state.getReceiptState(user_id)
        parsed = receipt_state.get("parsed_data", {})
        payment_method = receipt_state.get("payment_method")
        category_id = receipt_state.get("category_id")
        message_id = receipt_state.get("message_id")

        self._saveAndFinish(
            user_id=user_id,
            chat_id=chat_id,
            message_id=message_id,
            name=parsed.get("store_name", "Despesa"),
            amount=parsed.get("amount", 0.0),
            call=call,
            installments=parsed.get("installments", 1),
            date=parsed.get("date"),
            category_id=category_id,
            payment_method=payment_method,
        )

    # ------------------------------------------------------------------
    # Edit step handlers (called via register_next_step_handler)
    # ------------------------------------------------------------------

    def _startManualValue(self, chat_id: int, user_id: int) -> None:
        """Fallback when no amount was detected."""
        self.state.updateReceiptState(user_id, "step", "editing_value")
        msg = self.bot.send_message(chat_id, SCAN_NO_AMOUNT)
        self.registerNextHandler(msg, self._handle_edit_value)

    @staticmethod
    def _isAccept(text: str) -> bool:
        return bool(text) and text.strip().lower() in ("ok", "okay", "sim", "s", "keep")

    def _handleEditValue(self, message) -> None:
        user_id = message.from_user.id
        chat_id = message.chat.id
        logger.info("User %d editing value: %s", user_id, message.text)
        receipt_state = self.state.getReceiptState(user_id)
        parsed = receipt_state.get("parsed_data", {}) if receipt_state else {}

        if self.isCancelCommand(message.text):
            self.state.clearReceiptState(user_id)
            self.handleCancel(chat_id)
            return

        is_valid, value, error_key = self.validator.validateValue(self._getText(message))
        if not is_valid:
            logger.warning("Invalid value input: %s (error=%s)", message.text, error_key)
            self.sendError(chat_id, self._ERROR_MAP.get(error_key, "Valor inválido"))
            current_amount = parsed.get("amount")
            if current_amount:
                msg = self.bot.send_message(
                    chat_id, SCAN_EDIT_VALUE.format(current=current_amount),
                    parse_mode="Markdown",
                )
            else:
                msg = self.bot.send_message(chat_id, "✏️ Digite o valor da despesa:")
            self.registerNextHandler(msg, self._handle_edit_value)
            return
        logger.info("Value accepted: %.2f", value)

        self.state.updateReceiptState(user_id, "parsed_data", {
            **parsed,
            "amount": value,
        })
        self._showEditFieldSelection(chat_id, user_id)

    def _handleEditName(self, message) -> None:
        user_id = message.from_user.id
        chat_id = message.chat.id
        logger.info("User %d editing name: %s", user_id, message.text)
        receipt_state = self.state.getReceiptState(user_id)
        parsed = receipt_state.get("parsed_data", {}) if receipt_state else {}

        if self.isCancelCommand(message.text):
            self.state.clearReceiptState(user_id)
            self.handleCancel(chat_id)
            return

        name = self._getText(message)
        is_valid, error_key = self.validator.validateName(name)
        if not is_valid:
            logger.warning("Invalid name submitted: %s (error=%s)", name, error_key)
            self.sendError(chat_id, self._ERROR_MAP.get(error_key, NAME_EMPTY))
            current_name = str(parsed.get("store_name") or "Despesa")
            msg = self.bot.send_message(
                chat_id, SCAN_EDIT_NAME.format(current=current_name),
                parse_mode="Markdown",
            )
            self.registerNextHandler(msg, self._handle_edit_name)
            return
        logger.info("Name accepted: %s", name)

        self.state.updateReceiptState(user_id, "parsed_data", {
            **parsed,
            "store_name": name,
        })
        self._showEditFieldSelection(chat_id, user_id)

    def _handleEditDate(self, message) -> None:
        user_id = message.from_user.id
        chat_id = message.chat.id
        logger.info("User %d editing date: %s", user_id, message.text)
        receipt_state = self.state.getReceiptState(user_id)
        parsed = receipt_state.get("parsed_data", {}) if receipt_state else {}

        if self.isCancelCommand(message.text):
            self.state.clearReceiptState(user_id)
            self.handleCancel(chat_id)
            return

        from datetime import datetime
        date_str = self._getText(message).lower()

        try:
            datetime.strptime(date_str.strip(), "%d-%m-%Y")
        except ValueError:
            logger.warning("Invalid date format: %s", date_str)
            self.sendError(chat_id, DATE_NOT_SPECIFIED)
            current_date = parsed.get("date") or "não identificada"
            msg = self.bot.send_message(
                chat_id, SCAN_EDIT_DATE.format(current=current_date),
                parse_mode="Markdown",
            )
            self.registerNextHandler(msg, self._handle_edit_date)
            return

        if date_str == "hoje":
            date_str = datetime.now().strftime("%d-%m-%Y")
        else:
            date_pattern = re.compile(r'^\d{2}-\d{2}-\d{4}$')
            if not date_pattern.match(date_str):
                logger.warning("Invalid date format: %s", message.text)
                self.sendError(chat_id, "❌ Data inválida! Use o formato DD-MM-YYYY ou 'hoje'.")
                current_date = parsed.get("date") or "não identificada"
                msg = self.bot.send_message(
                    chat_id, SCAN_EDIT_DATE.format(current=current_date),
                    parse_mode="Markdown",
                )
                self.registerNextHandler(msg, self._handle_edit_date)
                return

        selected = datetime.strptime(date_str, "%d-%m-%Y")
        if selected.date() > datetime.now().date():
            self.sendError(chat_id, "❌ Data no futuro não permitida! Escolha uma data até hoje.")
            current_date = parsed.get("date") or "não identificada"
            msg = self.bot.send_message(
                chat_id, SCAN_EDIT_DATE.format(current=current_date),
                parse_mode="Markdown",
            )
            self.registerNextHandler(msg, self._handle_edit_date)
            return

        logger.info("Date accepted: %s", date_str)
        self.state.updateReceiptState(user_id, "parsed_data", {
            **parsed,
            "date": date_str,
        })
        self._showEditFieldSelection(chat_id, user_id)

    def _handleEditInstallments(self, message) -> None:
        user_id = message.from_user.id
        chat_id = message.chat.id
        logger.info("User %d editing installments: %s", user_id, message.text)
        receipt_state = self.state.getReceiptState(user_id)
        parsed = receipt_state.get("parsed_data", {}) if receipt_state else {}

        if self.isCancelCommand(message.text):
            self.state.clearReceiptState(user_id)
            self.handleCancel(chat_id)
            return

        if self._isAccept(message.text):
            installments = parsed.get("installments", 1)
            logger.info("Installments kept: %d", installments)
        else:
            is_valid, installments, error_key = self.validator.validateInstallments(
                self._getText(message)
            )
            if not is_valid:
                logger.warning("Invalid installments: %s (error=%s)", message.text, error_key)
                self.sendError(chat_id, self._ERROR_MAP.get(error_key,
                                "Número de parcelas inválido"))
                current_inst = parsed.get("installments", 1)
                msg = self.bot.send_message(
                    chat_id, SCAN_EDIT_INSTALLMENTS.format(current=current_inst),
                    parse_mode="Markdown",
                )
                self.registerNextHandler(msg,
                                                     self._handle_edit_installments)
                return

        logger.info("Installments accepted: %d", installments)
        self.state.updateReceiptState(user_id, "parsed_data", {
            **parsed,
            "installments": installments,
        })

        self._askReceiptPayment(chat_id, user_id)

    # ------------------------------------------------------------------
    # Save helper
    # ------------------------------------------------------------------

    def _saveAndFinish(self, user_id: int, chat_id: int,
                         message_id: int = None, name: str = "Despesa",
                         amount: float = 0.0, call=None,
                         installments: int = 1, date: str = None,
                         category_id: int = None,
                         payment_method: str = None) -> None:
        """Save expense and clean up state."""
        logger.info("=== SAVING EXPENSE ===")
        logger.info("user=%d, name=%s, amount=%.2f, installments=%d, date=%s, category=%s, payment=%s",
                     user_id, name, amount, installments, date or "today", category_id, payment_method)
        try:
            alert = self.expense_service.createExpense(
                user_id=user_id,
                name=name,
                amount=amount,
                installments=installments,
                date=date,
                category_id=category_id,
                payment_method=payment_method,
            )
            logger.info("Expense saved successfully")
        except Exception as e:
            logger.error("Failed to save expense: %s", e)
            error_key = str(e)
            user_msg = self._ERROR_MAP.get(error_key,
                                           f"❌ Erro ao salvar despesa: {error_key[:100]}")
            self.sendError(chat_id, user_msg)
            self.state.clearReceiptState(user_id)
            return

        self.state.clearReceiptState(user_id)

        if message_id:
            try:
                self.bot.edit_message_reply_markup(
                    chat_id, message_id, reply_markup=None)
            except Exception:
                pass

        if payment_method == "credito" and installments > 1:
            inst_line = f"Parcelas: {installments}"
        else:
            inst_line = ""

        success_msg = ADD_SUCCESS.format(
            name=name,
            value=float(amount),
            date=date or "hoje",
            installments_line=inst_line,
        )
        self.bot.send_message(chat_id, success_msg)

        if alert:
            self.sendWarning(chat_id, alert)

        if call:
            self.bot.answer_callback_query(call.id, "Despesa registrada!")
        logger.info("=== RECEIPT FLOW END ===")
