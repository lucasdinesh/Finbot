"""Report generation service."""
from Reports import ReportGenerator, MonthlySummary, QuickReport, PersonReport
from Database import IExpenseRepository


class ReportService:
    """Service layer for report operations."""

    def __init__(self, repository: IExpenseRepository):
        """
        Initialize report service.
        
        Args:
            repository: IExpenseRepository implementation
        """
        self.report_generator = ReportGenerator(repository)

    def getMonthlySummary(
        self, 
        user_id: int, 
        year: int, 
        month: int
    ) -> MonthlySummary:
        """
        Get monthly summary for a user.
        
        Args:
            user_id: User ID
            year: Year
            month: Month (1-12)
            
        Returns:
            MonthlySummary object
        """
        return self.report_generator.getMonthlySummary(user_id, year, month)

    def getQuickReport(self, user_id: int) -> QuickReport:
        """
        Get quick report comparing current and previous month.
        
        Args:
            user_id: User ID
            
        Returns:
            QuickReport object
        """
        return self.report_generator.getQuickReport(user_id)

    def formatMonthlySummary(self, summary: MonthlySummary) -> str:
        """Format monthly summary as text."""
        return self.report_generator.formatMonthlySummary(summary)

    def formatQuickReport(self, report: QuickReport) -> str:
        """Format quick report as text."""
        return self.report_generator.formatQuickReport(report)

    def getPersonReport(
        self,
        user_id: int,
        member_id: int | None,
        year: int,
        month: int,
    ) -> PersonReport:
        """Get a monthly report filtered by person."""
        return self.report_generator.getPersonReport(user_id, member_id, year, month)

    def formatPersonReport(self, report: PersonReport) -> str:
        """Format a person report as text."""
        return self.report_generator.formatPersonReport(report)

    def buildPersonCsv(self, report: PersonReport) -> str:
        """Build a CSV string for a person report."""
        return self.report_generator.buildPersonCsv(report)

    def formatExpenseList(self, expenses, member_names: dict | None = None) -> str:
        """Format a list of expenses as text."""
        return self.report_generator.formatExpenseList(expenses, member_names)

    def getMemberNames(self, user_id: int) -> dict[int, str]:
        """Return a mapping of member_id -> name for display."""
        return dict(self.report_generator.repository.getMembers(user_id, includeInactive=True))
