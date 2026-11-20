"""Handler for report-related commands."""
from datetime import datetime
from handlers.BaseHandler import BaseHandler
from services.ReportService import ReportService
from Messages import GET_ALL_EXPENSES_FORMAT


class ReportHandler(BaseHandler):
    """Handles report-related commands."""

    def __init__(self, bot, state_manager, report_service: ReportService):
        """
        Initialize report handler.
        
        Args:
            bot: TeleBot instance
            state_manager: ConversationManager
            report_service: ReportService for business logic
        """
        super().__init__(bot, state_manager)
        self.report_service = report_service

    def handleMonthlySummary(self, message) -> None:
        """Handle /monthlysummary command."""
        try:
            now = datetime.now()
            summary = self.report_service.getMonthlySummary(
                message.from_user.id,
                now.year,
                now.month
            )
            formatted_report = self.report_service.formatMonthlySummary(summary)
            self.sendInfo(message.chat.id, formatted_report)
        except Exception as e:
            self.sendError(message.chat.id, f"❌ Error generating monthly summary: {str(e)}")

    def handleQuickReport(self, message) -> None:
        """Handle /quickreport command."""
        try:
            report = self.report_service.getQuickReport(message.from_user.id)
            formatted_report = self.report_service.formatQuickReport(report)
            self.sendInfo(message.chat.id, formatted_report)
        except Exception as e:
            self.sendError(message.chat.id, f"❌ Error generating quick report: {str(e)}")

    def handleGetAll(self, message) -> None:
        """Handle /get command - list all expenses."""
        try:
            expenses = self.report_service.report_generator.repository.getByUser(message.from_user.id)
            msg = self.report_service.report_generator.formatExpenseList(expenses)
            self.sendInfo(message.chat.id, msg)
        except Exception as e:
            self.sendError(message.chat.id, f"❌ Error retrieving expenses: {str(e)}")
