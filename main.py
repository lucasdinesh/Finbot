"""
Main entry point for the Financial Couple Telegram Bot.
Orchestrates handlers, services, and state management.
"""
import datetime
import logging
import os
import sys
import threading
from typing import Final

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    stream=sys.stdout,
    force=True,
)
logging.info("Application started — logging ready")

import requests
import telebot
from telebot import types
from Config import TOKEN, local_mode, DATABASE_URL, LLM_ENABLED, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL
from Database import IExpenseRepository
from LocalRepository import LocalRepository
from CloudDatabase import PostgresRepository
from Messages import WELCOME_MESSAGE, COMMANDS_HEADER, SEARCH_PROMPT, EDIT_PROMPT

# Import layers
from state.ConversationManager import ConversationManager
from services.ExpenseService import ExpenseService
from services.ReportService import ReportService
from services.OcrService import OcrService
from services.LlmService import LlamaService
from handlers.ExpenseHandler import ExpenseHandler
from handlers.ReportHandler import ReportHandler
from handlers.DateHandler import DateHandler
from handlers.ReceiptHandler import ReceiptHandler
from handlers.CategoryHandler import CategoryHandler
from handlers.BudgetHandler import BudgetHandler
from handlers.InsightHandler import InsightHandler
from handlers.RecurringHandler import RecurringHandler
from handlers.GoalHandler import GoalHandler


class ExpenseRepositorySingleton:
    """Singleton for expense repository."""
    _instance: IExpenseRepository = None

    @staticmethod
    def getInstance() -> IExpenseRepository:
        if ExpenseRepositorySingleton._instance is None:
            if local_mode:
                ExpenseRepositorySingleton._instance = LocalRepository()
            else:
                ExpenseRepositorySingleton._instance = PostgresRepository(DATABASE_URL)
        return ExpenseRepositorySingleton._instance


BOT_USERNAME: Final = "ufrgs_financialbot"


class ExceptionHandler:
    """Catch all unhandled handler exceptions so the bot doesn't crash."""

    def handle(self, exception: Exception) -> bool:
        logging.error("Unhandled handler error: %s: %s", type(exception).__name__, exception, exc_info=True)
        return True


bot = telebot.TeleBot(TOKEN, exception_handler=ExceptionHandler())

# Initialize dependency injection
state_manager = ConversationManager()
expense_repo = ExpenseRepositorySingleton.getInstance()
expense_service = ExpenseService(expense_repo)
report_service = ReportService(expense_repo)

# Initialize services
ocr_service = OcrService()
llm_service = LlamaService(
    api_key=LLM_API_KEY,
    model=LLM_MODEL,
    base_url=LLM_BASE_URL,
    enabled=LLM_ENABLED,
)
ocr_service.llmService = llm_service

# Initialize handlers
expense_handler = ExpenseHandler(bot, state_manager, expense_service)
report_handler = ReportHandler(bot, state_manager, report_service)
date_handler = DateHandler(bot, state_manager, expense_service)
receipt_handler = ReceiptHandler(bot, state_manager, expense_service, ocr_service)
category_handler = CategoryHandler(bot, state_manager, expense_service)
budget_handler = BudgetHandler(bot, state_manager, expense_service)
insight_handler = InsightHandler(bot, state_manager, expense_service)
recurring_handler = RecurringHandler(bot, state_manager, expense_service)
goal_handler = GoalHandler(bot, state_manager, expense_service)

# ============================================================================
# BOT COMMAND SETUP
# ============================================================================

def setupBotCommands():
    """Set up available bot commands for Telegram."""
    commands = [
        # Geral
        types.BotCommand("inicio", "Mostra a mensagem de boas-vindas"),
        types.BotCommand("ajuda", "Mostra todos os comandos disponíveis"),

        # Despesas
        types.BotCommand("adicionar", "Adiciona uma nova despesa"),
        types.BotCommand("listar", "Lista todas as despesas"),
        types.BotCommand("buscar", "Busca despesas pelo nome"),
        types.BotCommand("buscar_por_data", "Busca despesas por intervalo de datas"),
        types.BotCommand("editar", "Edita uma despesa existente"),
        types.BotCommand("deletar", "Deleta uma despesa existente"),

        # Relatórios
        types.BotCommand("resumo_mensal", "Resumo detalhado do mês atual"),
        types.BotCommand("relatorio", "Relatório rápido comparando mês atual com anterior"),
        types.BotCommand("comparativo", "Comparativo de gastos mês a mês"),

        # Categorias e Orçamentos
        types.BotCommand("categorias", "Lista todas as categorias"),
        types.BotCommand("definir_orcamento", "Define orçamento mensal para uma categoria"),
        types.BotCommand("orcamentos", "Mostra orçamentos do mês"),

        # Despesas Recorrentes
        types.BotCommand("adicionar_recorrente", "Adiciona despesa recorrente"),
        types.BotCommand("recorrentes", "Lista despesas recorrentes"),
        types.BotCommand("remover_recorrente", "Remove despesa recorrente"),

        # Metas de Economia
        types.BotCommand("adicionar_meta", "Cria uma nova meta de economia"),
        types.BotCommand("metas", "Mostra metas de economia"),
        types.BotCommand("contribuir_meta", "Adiciona valor a uma meta"),

        # Comprovante
        types.BotCommand("foto", "Escanear comprovante com a câmera"),
    ]
    import time
    max_retries = 3
    for attempt in range(1, max_retries + 1):
        try:
            scopes = [
                types.BotCommandScopeDefault(),
                types.BotCommandScopeAllPrivateChats(),
                types.BotCommandScopeAllGroupChats(),
                types.BotCommandScopeAllChatAdministrators(),
            ]
            for scope in scopes:
                bot.delete_my_commands(scope=scope)
                bot.set_my_commands(commands, scope=scope)
            logging.getLogger("financialbot").info(
                "Registered %d bot commands across all scopes", len(commands)
            )
            return
        except Exception as exc:
            logging.getLogger("financialbot").warning(
                "Failed to register bot commands (attempt %d/%d): %s",
                attempt, max_retries, exc,
            )
            if attempt < max_retries:
                time.sleep(2 ** attempt)


setupBotCommands()


# ============================================================================
# COMMAND HANDLERS
# ============================================================================

@bot.message_handler(commands=['inicio', 'start'])
def sendWelcome(message):
    """Handle /inicio command."""
    first_name = message.from_user.first_name
    bot.send_message(message.chat.id, WELCOME_MESSAGE.format(first_name=first_name))
    
    commands = bot.get_my_commands()
    text = COMMANDS_HEADER
    for cmd in commands:
        text += f"/{cmd.command} – {cmd.description}\n"
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(commands=['ajuda'])
def sendHelp(message):
    """Handle /ajuda command."""
    commands = bot.get_my_commands()
    text = COMMANDS_HEADER
    for cmd in commands:
        text += f"/{cmd.command} – {cmd.description}\n"
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(commands=['adicionar'])
def addExpenseCmd(message):
    """Handle /adicionar command."""
    expense_handler.handleAddCommand(message)


@bot.message_handler(commands=['resumo_mensal'])
def monthlySummaryCmd(message):
    """Handle /resumo_mensal command."""
    report_handler.handleMonthlySummary(message)


@bot.message_handler(commands=['relatorio'])
def quickReportCmd(message):
    """Handle /relatorio command."""
    report_handler.handleQuickReport(message)


@bot.message_handler(commands=['listar'])
def getAllExpensesCmd(message):
    """Handle /listar command."""
    report_handler.handleGetAll(message)


@bot.message_handler(commands=['buscar_por_data'])
def getByDateCmd(message):
    """Handle /buscar_por_data command."""
    date_handler.handleGetByDate(message)


@bot.message_handler(commands=['foto'])
def scanReceiptCmd(message):
    """Handle /foto command."""
    receipt_handler.handleScanCommand(message)


@bot.message_handler(commands=['buscar'])
def searchExpenseCmd(message):
    """Handle /buscar command."""
    expense_handler.handleSearchCommand(message)


@bot.message_handler(commands=['editar'])
def editExpenseCmd(message):
    """Handle /editar command."""
    expense_handler.handleEditCommand(message)


@bot.message_handler(commands=['categorias'])
def categoriesCmd(message):
    """Handle /categorias command."""
    category_handler.handleListCategories(message)


@bot.message_handler(commands=['definir_orcamento'])
def setBudgetCmd(message):
    """Handle /definir_orcamento command."""
    budget_handler.handleSetBudget(message)


@bot.message_handler(commands=['orcamentos'])
def budgetsCmd(message):
    """Handle /orcamentos command."""
    budget_handler.handleListBudgets(message)


@bot.message_handler(commands=['comparativo'])
def insightsCmd(message):
    """Handle /comparativo command."""
    insight_handler.handleInsights(message)


@bot.message_handler(commands=['adicionar_recorrente'])
def addRecurringCmd(message):
    """Handle /adicionar_recorrente command."""
    recurring_handler.handleAddRecurring(message)


@bot.message_handler(commands=['recorrentes'])
def recurringCmd(message):
    """Handle /recorrentes command."""
    recurring_handler.handleListRecurring(message)


@bot.message_handler(commands=['remover_recorrente'])
def removeRecurringCmd(message):
    """Handle /remover_recorrente command."""
    recurring_handler.handleDeleteRecurring(message)


@bot.message_handler(commands=['adicionar_meta'])
def addGoalCmd(message):
    """Handle /adicionar_meta command."""
    goal_handler.handleAddGoal(message)


@bot.message_handler(commands=['metas'])
def goalsCmd(message):
    """Handle /metas command."""
    goal_handler.handleListGoals(message)


@bot.message_handler(commands=['contribuir_meta'])
def contributeGoalCmd(message):
    """Handle /contribuir_meta command."""
    goal_handler.handleContributeStart(message)


@bot.message_handler(content_types=['photo'])
def photoMessage(message):
    """Handle any incoming photo message as a receipt scan attempt."""
    receipt_handler.handlePhotoMessage(message)


@bot.message_handler(commands=['deletar'])
def deleteExpenseCmd(message):
    """Handle /Deletar command."""
    expense_handler.handleDeleteCommand(message)


# Register command handlers for cross-flow abort detection
from handlers.BaseHandler import BaseHandler
BaseHandler.registerCommands({
    "inicio": sendWelcome,
    "start": sendWelcome,
    "ajuda": sendHelp,
    "adicionar": expense_handler.handleAddCommand,
    "listar": report_handler.handleGetAll,
    "buscar": expense_handler.handleSearchCommand,
    "buscar_por_data": date_handler.handleGetByDate,
    "editar": expense_handler.handleEditCommand,
    "deletar": expense_handler.handleDeleteCommand,
    "resumo_mensal": report_handler.handleMonthlySummary,
    "relatorio": report_handler.handleQuickReport,
    "comparativo": insight_handler.handleInsights,
    "categorias": category_handler.handleListCategories,
    "definir_orcamento": budget_handler.handleSetBudget,
    "orcamentos": budget_handler.handleListBudgets,
    "adicionar_recorrente": recurring_handler.handleAddRecurring,
    "recorrentes": recurring_handler.handleListRecurring,
    "remover_recorrente": recurring_handler.handleDeleteRecurring,
    "adicionar_meta": goal_handler.handleAddGoal,
    "metas": goal_handler.handleListGoals,
    "contribuir_meta": goal_handler.handleContributeStart,
    "foto": receipt_handler.handleScanCommand,
})

# ============================================================================
# CALLBACK HANDLERS
# ============================================================================

@bot.callback_query_handler(func=lambda call: call.data.startswith('START-DAY;') or call.data.startswith('END-DAY;'))
def handleDayCallback(call):
    """Handle day selection from calendar."""
    try:
        date_handler.handleDaySelection(call)
    except Exception:
        logging.getLogger("financialbot").error("handleDayCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('START-PREV-MONTH;') or call.data.startswith('END-PREV-MONTH;') or call.data.startswith('START-NEXT-MONTH;') or call.data.startswith('END-NEXT-MONTH;'))
def handleMonthNavCallback(call):
    """Handle prev/next month navigation in calendar."""
    try:
        date_handler.handleMonthNavigation(call)
    except Exception:
        logging.getLogger("financialbot").error("handleMonthNavCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('RECEIPT'))
def handleReceiptCallback(call):
    """Handle receipt confirmation / edit / cancel callbacks."""
    try:
        if call.data == 'RECEIPT_CONFIRM':
            receipt_handler.handleConfirm(call)
        elif call.data.startswith('RECEIPT_EDIT_FIELD') or call.data == 'RECEIPT_EDIT_DONE':
            receipt_handler.handleEditField(call)
        elif call.data == 'RECEIPT_EDIT':
            receipt_handler.handleEdit(call)
        elif call.data == 'RECEIPT_CANCEL':
            receipt_handler.handleCancelAction(call)
    except Exception:
        logging.getLogger("financialbot").error("handleReceiptCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('RCPAYMENT_'))
def handleReceiptPaymentCallback(call):
    """Handle payment method selection in receipt flow."""
    try:
        receipt_handler.handleReceiptPaymentCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleReceiptPaymentCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('RCINST_'))
def handleReceiptInstallmentCallback(call):
    """Handle installment selection in receipt flow."""
    try:
        receipt_handler.handleReceiptInstallmentCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleReceiptInstallmentCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('RCCAT_'))
def handleReceiptCategoryCallback(call):
    """Handle category selection in receipt flow."""
    try:
        receipt_handler.handleReceiptCategoryCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleReceiptCategoryCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('PAYMENT'))
def handlePaymentCallback(call):
    """Handle payment method selection."""
    try:
        expense_handler.handlePaymentCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handlePaymentCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('INST_'))
def handleInstallmentCallback(call):
    """Handle installment selection in expense flow."""
    try:
        expense_handler.handleInstallmentCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleInstallmentCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('CATEGORY'))
def handleCategoryCallback(call):
    """Handle category selection."""
    try:
        expense_handler.handleCategoryCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleCategoryCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('EDIT_'))
def handleEditFieldCallback(call):
    """Handle edit field selection."""
    try:
        expense_handler.handleEditFieldCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleEditFieldCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data == 'CATEGORY_CREATE')
def handleCategoryCreateCallback(call):
    """Handle create category from /categories."""
    try:
        category_handler.handleCreateCategoryStart(call)
    except Exception:
        logging.getLogger("financialbot").error("handleCategoryCreateCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('BUDGET_CAT_'))
def handleBudgetCategoryCallback(call):
    """Handle budget category selection."""
    try:
        budget_handler.handleBudgetCategoryCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleBudgetCategoryCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('RPAYMENT_'))
def handleRecurringPaymentCallback(call):
    """Handle recurring expense payment method."""
    try:
        recurring_handler.handlePaymentCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleRecurringPaymentCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('RCAT_'))
def handleRecurringCategoryCallback(call):
    """Handle recurring expense category selection."""
    try:
        recurring_handler.handleCategoryCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleRecurringCategoryCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('RDEL_'))
def handleRecurringDeleteCallback(call):
    """Handle recurring expense deletion."""
    try:
        recurring_handler.handleDeleteCallback(call)
    except Exception:
        logging.getLogger("financialbot").error("handleRecurringDeleteCallback crashed", exc_info=True)


@bot.callback_query_handler(func=lambda call: call.data.startswith('GOAL_CONT_'))
def handleGoalContributeCallback(call):
    """Handle goal contribution selection."""
    try:
        goal_handler.handleContributeSelect(call)
    except Exception:
        logging.getLogger("financialbot").error("handleGoalContributeCallback crashed", exc_info=True)


def generateRecurringExpenses():
    """Auto-generate expenses from recurring subscriptions."""
    logger = logging.getLogger("financialbot")
    try:
        due = expense_service.getDueRecurringExpenses()
        now = datetime.datetime.now()
        today = now.strftime("%d-%m-%Y")
        for r in due:
            day = r["day_of_month"]
            day = min(day, 28)
            expense_date = f"{day:02d}-{now.month:02d}-{now.year}"
            expense_service.createExpense(
                user_id=r["user_id"],
                name=r["name"],
                amount=r["amount"],
                installments=1,
                date=expense_date,
                category_id=r["category_id"],
                payment_method=r["payment_method"],
            )
            expense_service.markRecurringGenerated(r["id"], today)
            logger.info("Auto-generated recurring expense: %s for user %d", r["name"], r["user_id"])
        if due:
            logger.info("Generated %d recurring expenses", len(due))
    except Exception as e:
        logger.error("Failed to generate recurring expenses: %s", e)


if __name__ == "__main__":
    # Pre-download OCR models at startup (non-blocking — runs in background)
    def _warmOcr():
        try:
            ocr_service._getOcr()
            logging.getLogger("financialbot").info("OCR warm-up complete")
        except Exception as exc:
            logging.getLogger("financialbot").warning("OCR warm-up failed: %s", exc)
    threading.Thread(target=_warmOcr, daemon=True).start()

    llm_service.warmUp()

    # Generate due recurring expenses
    generateRecurringExpenses()

    # Logging test
    print("[PRINT] Bot starting up — stdout works", flush=True)
    logging.getLogger("financialbot").info("[LOGGER] Bot starting up — logging works")
    sys.stdout.flush()

    print("🤖 Financial Bot started! Polling for messages...", flush=True)
    sys.stdout.flush()
    
    # Polling with retry logic for network errors only
    retry_delay = 5

    while True:
        try:
            bot.polling(non_stop=True, interval=0, timeout=60)
        except KeyboardInterrupt:
            print("\n🛑 Bot stopped by user", flush=True)
            break
        except (ConnectionError, TimeoutError, requests.exceptions.ConnectionError, requests.exceptions.ReadTimeout) as e:
            logging.getLogger("financialbot").warning(
                "Polling network error: %s. Retrying in %ds...", e, retry_delay
            )
            import time
            time.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 60)
        except Exception as e:
            print(f"❌ BOT CRASHED: {type(e).__name__}: {str(e)[:200]}", flush=True)
            logging.getLogger("financialbot").error("Unexpected polling error — restarting container", exc_info=True)
            raise

