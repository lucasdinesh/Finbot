"""Report generation service."""
import csv
import io
from datetime import datetime
from Reports import ReportGenerator, MonthlySummary, QuickReport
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

    # ------------------------------------------------------------------
    # Per-person reports (family mode: across all bot users)
    # ------------------------------------------------------------------

    def getPersonMonthlySummary(self, person: str, year: int, month: int) -> MonthlySummary:
        """Get a person's monthly summary across all bot users."""
        return self.report_generator.getPersonMonthlySummary(person, year, month)

    def getPreviousPersonMonthlySummary(self, person: str) -> MonthlySummary:
        """Get a person's summary for the previous month."""
        now = datetime.now()
        if now.month == 1:
            year, month = now.year - 1, 12
        else:
            year, month = now.year, now.month - 1
        return self.report_generator.getPersonMonthlySummary(person, year, month)

    def formatPersonSummary(self, summary: MonthlySummary, person: str, previous: MonthlySummary = None) -> str:
        """Format a person's monthly summary as text."""
        return self.report_generator.formatPersonSummary(summary, person, previous)

    def _exportRows(self, summary: MonthlySummary, person: str) -> list[list]:
        """Build the shared row data used by CSV and XLSX exports."""
        categories = self.report_generator._getCategoryNames(summary.expenses)
        rows = []
        for detail in summary.expenses_with_installments:
            expense = detail.expense
            rows.append([
                expense.date,
                expense.name,
                person,
                float(expense.amount),
                detail.monthly_amount,
                f"{detail.current_installment}/{detail.total_installments}",
                categories.get(expense.category_id, "Sem categoria"),
                expense.payment_method or "-",
            ])
        return rows

    def buildPersonCsv(self, summary: MonthlySummary, person: str) -> bytes:
        """Build a semicolon-separated CSV (Excel-friendly, UTF-8 BOM)."""
        output = io.StringIO(newline="")
        writer = csv.writer(output, delimiter=";")
        writer.writerow([
            "Data", "Despesa", "Pessoa", "Valor total", "Valor no mês",
            "Parcela", "Categoria", "Forma de pagamento",
        ])
        for row in self._exportRows(summary, person):
            csv_row = list(row)
            csv_row[3] = f"{row[3]:.2f}".replace(".", ",")
            csv_row[4] = f"{row[4]:.2f}".replace(".", ",")
            writer.writerow(csv_row)
        writer.writerow([])
        total = f"{summary.total_amount:.2f}".replace(".", ",")
        writer.writerow(["", "", "TOTAL NO MÊS", "", total])
        return ("\ufeff" + output.getvalue()).encode("utf-8")

    def buildPersonXlsx(self, summary: MonthlySummary, person: str) -> bytes:
        """Build an XLSX workbook for a person's monthly expenses."""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter

        wb = Workbook()
        ws = wb.active
        ws.title = "Gastos"

        month_name = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
                      "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"][summary.month - 1]
        ws.append([f"Gastos de {person} — {month_name} {summary.year}"])
        ws.merge_cells("A1:H1")
        ws["A1"].font = Font(bold=True, size=14)
        ws["A1"].alignment = Alignment(horizontal="center")
        ws.append([])

        headers = [
            "Data", "Despesa", "Pessoa", "Valor total", "Valor no mês",
            "Parcela", "Categoria", "Forma de pagamento",
        ]
        ws.append(headers)
        header_row = ws.max_row
        fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        for cell in ws[header_row]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = fill
            cell.alignment = Alignment(horizontal="center")

        for row in self._exportRows(summary, person):
            ws.append(row)

        for row in ws.iter_rows(min_row=header_row + 1, min_col=4, max_col=5):
            for cell in row:
                cell.number_format = 'R$ #,##0.00'

        total_row = ws.max_row + 1
        ws.cell(row=total_row, column=3, value="TOTAL NO MÊS").font = Font(bold=True)
        total_cell = ws.cell(row=total_row, column=5, value=float(summary.total_amount))
        total_cell.font = Font(bold=True)
        total_cell.number_format = 'R$ #,##0.00'

        widths = [12, 32, 18, 14, 14, 10, 20, 20]
        for index, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(index)].width = width

        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue()
