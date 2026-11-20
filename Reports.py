"""
Report generation module for financial expenses.
Provides monthly summaries, quick reports, and expense analysis.
"""

from dataclasses import dataclass
from typing import List, Dict
from datetime import datetime
from Database import Expenses, IExpenseRepository
from Messages import MONTH_NAMES


@dataclass
class ExpenseDetailWithInstallment:
    """Data class for expense with installment details."""
    expense: Expenses
    monthly_amount: float  # Pro-rata amount for the current month
    current_installment: int  # Current installment number
    total_installments: int  # Total installments


@dataclass
class MonthlySummary:
    """Data class for monthly expense summary."""
    year: int
    month: int
    total_amount: float  # Total pro-rata amount for the month
    total_expenses: int
    expenses: List[Expenses]  # Original expenses list
    expenses_with_installments: List[ExpenseDetailWithInstallment]  # Enhanced with installment info
    top_expenses: List[tuple]  # List of (name, amount) tuples
    categories_by_total: List[tuple]  # List of (category_name, total_amount) sorted desc
    members_by_total: List[tuple]  # List of (member_name, total_amount) sorted desc


@dataclass
class PersonReport:
    """Data class for a single person's monthly report."""
    user_id: int
    member_id: int | None
    member_name: str
    year: int
    month: int
    total_amount: float
    total_expenses: int
    expenses_with_installments: List[ExpenseDetailWithInstallment]
    previous_month_total: float
    previous_month_count: int
    categories: dict


@dataclass
class QuickReport:
    """Data class for quick expense report."""
    current_month_total: float
    current_month_expenses: int
    last_month_total: float
    last_month_expenses: int
    month_over_month_change: float  # Percentage change
    total_installments: int
    top_3_categories: List[tuple]  # List of (name, amount) tuples


class ReportGenerator:
    """Generate various financial reports from expense data."""

    def __init__(self, repository: IExpenseRepository):
        """
        Initialize report generator with a repository.

        Args:
            repository: IExpenseRepository instance for data access
        """
        self.repository = repository

    def _calculateInstallmentInfo(self, expense: Expenses, target_year: int, target_month: int) -> tuple:
        """
        Calculate which installment we're on for a given target month.

        Args:
            expense: The expense object
            target_year: Target year
            target_month: Target month (1-12)

        Returns:
            Tuple of (monthly_amount, current_installment, total_installments)
        """
        # Parse expense date (format: DD-MM-YYYY)
        date_parts = expense.date.split('-')
        purchase_day = int(date_parts[0])
        purchase_month = int(date_parts[1])
        purchase_year = int(date_parts[2])

        # Calculate months elapsed since purchase
        months_elapsed = (target_year - purchase_year) * 12 + (target_month - purchase_month)

        # Calculate monthly pro-rata amount and round to 2 decimal places
        monthly_amount = round(float(expense.amount) / expense.installment, 2)

        # Calculate current installment number (1-indexed)
        current_installment = months_elapsed + 1

        # Clamp current installment to total installments
        current_installment = min(current_installment, expense.installment)
        current_installment = max(current_installment, 1)

        return monthly_amount, current_installment, expense.installment

    def getMonthlySummary(self, user_id: int, year: int, month: int) -> MonthlySummary:
        """
        Generate a comprehensive monthly summary for a user.

        Args:
            user_id: User ID
            year: Year (YYYY format)
            month: Month (1-12)

        Returns:
            MonthlySummary object with detailed expense information
        """
        expenses = self.repository.getByUserAndMonth(user_id, year, month)
        total_amount = self.repository.getTotalByMonth(user_id, year, month)

        # Calculate installment details for each expense
        expenses_with_installments = []
        pro_rata_total = 0.0
        
        for expense in expenses:
            monthly_amount, current_installment, total_installments = self._calculateInstallmentInfo(
                expense, year, month
            )
            expenses_with_installments.append(
                ExpenseDetailWithInstallment(
                    expense=expense,
                    monthly_amount=monthly_amount,
                    current_installment=current_installment,
                    total_installments=total_installments
                )
            )
            pro_rata_total += monthly_amount

        # Get top 5 expenses by pro-rata amount
        top_expenses = sorted(
            [(detail.expense.name, detail.monthly_amount) for detail in expenses_with_installments],
            key=lambda x: x[1],
            reverse=True
        )[:5]

        # Aggregate by category
        categories = dict(self.repository.getAllCategories(user_id))
        categories[None] = "Sem categoria"
        cat_totals: dict = {}
        for detail in expenses_with_installments:
            key = detail.expense.category_id or None
            cat_totals[key] = cat_totals.get(key, 0.0) + detail.monthly_amount
        categories_by_total = sorted(
            [(categories[k], v) for k, v in cat_totals.items()],
            key=lambda x: x[1],
            reverse=True,
        )

        # Aggregate by member (person who made the expense)
        member_names = dict(self.repository.getMembers(user_id, includeInactive=True))
        from Messages import MEMBER_NOT_INFORMED
        member_totals: dict = {}
        for detail in expenses_with_installments:
            member_id = detail.expense.member_id
            key = member_names.get(member_id, MEMBER_NOT_INFORMED) if member_id is not None else MEMBER_NOT_INFORMED
            member_totals[key] = member_totals.get(key, 0.0) + detail.monthly_amount
        members_by_total = sorted(
            member_totals.items(),
            key=lambda x: x[1],
            reverse=True,
        )

        return MonthlySummary(
            year=year,
            month=month,
            total_amount=pro_rata_total,
            total_expenses=len(expenses),
            expenses=expenses,
            expenses_with_installments=expenses_with_installments,
            top_expenses=top_expenses,
            categories_by_total=categories_by_total,
            members_by_total=members_by_total,
        )

    def getPersonReport(self, user_id: int, member_id: int | None, year: int, month: int) -> PersonReport:
        """
        Generate a monthly report filtered by the person who made the expense.

        Args:
            user_id: User ID
            member_id: Member ID, or None for expenses without a person
            year: Target year
            month: Target month (1-12)

        Returns:
            PersonReport object
        """
        from Messages import MEMBER_NOT_INFORMED

        members = dict(self.repository.getMembers(user_id, includeInactive=True))
        member_name = members.get(member_id, MEMBER_NOT_INFORMED) if member_id is not None else MEMBER_NOT_INFORMED

        expenses = self.repository.getByUserAndMonth(user_id, year, month)
        filtered = [e for e in expenses if e.member_id == member_id]

        details = []
        total_amount = 0.0
        for expense in filtered:
            monthly_amount, current_installment, total_installments = self._calculateInstallmentInfo(
                expense, year, month
            )
            details.append(
                ExpenseDetailWithInstallment(
                    expense=expense,
                    monthly_amount=monthly_amount,
                    current_installment=current_installment,
                    total_installments=total_installments,
                )
            )
            total_amount += monthly_amount

        if month == 1:
            prev_year, prev_month = year - 1, 12
        else:
            prev_year, prev_month = year, month - 1
        previous_expenses = self.repository.getByUserAndMonth(user_id, prev_year, prev_month)
        previous_filtered = [e for e in previous_expenses if e.member_id == member_id]
        previous_month_total = sum(
            self._calculateInstallmentInfo(e, prev_year, prev_month)[0]
            for e in previous_filtered
        )

        return PersonReport(
            user_id=user_id,
            member_id=member_id,
            member_name=member_name,
            year=year,
            month=month,
            total_amount=total_amount,
            total_expenses=len(filtered),
            expenses_with_installments=details,
            previous_month_total=previous_month_total,
            previous_month_count=len(previous_filtered),
            categories=dict(self.repository.getAllCategories(user_id)),
        )

    def buildPersonCsv(self, report: PersonReport) -> str:
        """Build a CSV string for a person report (semicolon separated for Excel pt-BR)."""
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output, delimiter=";", lineterminator="\n")
        writer.writerow([
            "ID", "Data", "Nome", "Valor da Parcela", "Valor Total",
            "Parcela Atual", "Total de Parcelas", "Categoria", "Forma de Pagamento",
        ])
        for detail in report.expenses_with_installments:
            expense = detail.expense
            category = report.categories.get(expense.category_id, "Sem categoria")
            writer.writerow([
                expense.local_id,
                expense.date,
                expense.name,
                f"{detail.monthly_amount:.2f}",
                f"{float(expense.amount):.2f}",
                detail.current_installment,
                detail.total_installments,
                category,
                expense.payment_method or "",
            ])
        writer.writerow([
            "", "", "TOTAL", f"{report.total_amount:.2f}", "", "", "", "", "",
        ])
        return output.getvalue()

    def getQuickReport(self, user_id: int) -> QuickReport:
        """
        Generate a quick report comparing current and previous month.

        Args:
            user_id: User ID

        Returns:
            QuickReport object with comparative analysis
        """
        now = datetime.now()
        current_month = now.month
        current_year = now.year

        # Get previous month
        if current_month == 1:
            prev_month = 12
            prev_year = current_year - 1
        else:
            prev_month = current_month - 1
            prev_year = current_year

        # Current month data
        current_total = self.repository.getTotalByMonth(user_id, current_year, current_month)
        current_expenses = self.repository.getByUserAndMonth(user_id, current_year, current_month)
        current_count = len(current_expenses)

        # Previous month data
        prev_total = self.repository.getTotalByMonth(user_id, prev_year, prev_month)
        prev_expenses = self.repository.getByUserAndMonth(user_id, prev_year, prev_month)
        prev_count = len(prev_expenses)

        # Calculate month-over-month change percentage
        if prev_total == 0:
            month_over_month_change = 0.0 if current_total == 0 else 100.0
        else:
            month_over_month_change = ((current_total - prev_total) / prev_total) * 100

        # Get top 3 categories (by total amount) from current month
        cats = dict(self.repository.getAllCategories(user_id))
        category_totals: Dict[str, float] = {}
        for expense in current_expenses:
            cat_name = cats.get(expense.category_id, "Sem categoria")
            category_totals[cat_name] = category_totals.get(cat_name, 0.0) + float(expense.amount)

        top_3_categories = sorted(
            category_totals.items(),
            key=lambda x: x[1],
            reverse=True
        )[:3]

        # Total active installments across all expenses
        total_installments = sum(1 for e in current_expenses if e.installment > 1)

        return QuickReport(
            current_month_total=current_total,
            current_month_expenses=current_count,
            last_month_total=prev_total,
            last_month_expenses=prev_count,
            month_over_month_change=month_over_month_change,
            total_installments=total_installments,
            top_3_categories=top_3_categories,
        )

    def formatMonthlySummary(self, summary: MonthlySummary) -> str:
        """
        Format monthly summary as readable text.

        Args:
            summary: MonthlySummary object

        Returns:
            Formatted string representation
        """
        from Messages import (
            MONTHLY_SUMMARY_HEADER, MONTHLY_SUMMARY_TOTAL, MONTHLY_SUMMARY_COUNT,
            MONTHLY_SUMMARY_TOP, MONTHLY_SUMMARY_CATEGORIES,
            MONTHLY_SUMMARY_MEMBERS, MONTHLY_SUMMARY_MEMBER_LINE,
        )

        text = MONTHLY_SUMMARY_HEADER.format(month_name=MONTH_NAMES[summary.month - 1], year=summary.year)
        text += MONTHLY_SUMMARY_TOTAL.format(total=summary.total_amount)
        text += MONTHLY_SUMMARY_COUNT.format(count=summary.total_expenses)

        if summary.expenses_with_installments:
            text += f"\n{MONTHLY_SUMMARY_TOP}"
            sorted_top = sorted(summary.expenses_with_installments, key=lambda d: d.monthly_amount, reverse=True)[:5]
            for i, detail in enumerate(sorted_top, 1):
                text += f"{i}. {detail.expense.name}\n"
                text += f"   💰 R${detail.monthly_amount:,.2f} | 📦 {detail.current_installment}/{detail.total_installments}\n"

        if summary.categories_by_total:
            text += MONTHLY_SUMMARY_CATEGORIES
            for name, amount in summary.categories_by_total:
                text += f"• {name}: R${amount:,.2f}\n"

        if summary.members_by_total:
            text += MONTHLY_SUMMARY_MEMBERS
            for name, amount in summary.members_by_total:
                text += MONTHLY_SUMMARY_MEMBER_LINE.format(name=name, amount=amount)

        return text

    def formatPersonReport(self, report: PersonReport) -> str:
        """Format a person report as readable text."""
        from Messages import (
            PERSON_REPORT_HEADER, PERSON_REPORT_TOTAL, PERSON_REPORT_COUNT,
            PERSON_REPORT_PREVIOUS, PERSON_REPORT_EXPENSES_HEADER,
            PERSON_REPORT_EXPENSE_FORMAT, PERSON_REPORT_EMPTY,
        )

        text = PERSON_REPORT_HEADER.format(
            name=report.member_name,
            month_name=MONTH_NAMES[report.month - 1],
            year=report.year,
        )
        text += PERSON_REPORT_TOTAL.format(total=report.total_amount)
        text += PERSON_REPORT_COUNT.format(count=report.total_expenses)
        text += PERSON_REPORT_PREVIOUS.format(
            total=report.previous_month_total,
            count=report.previous_month_count,
        )

        if report.expenses_with_installments:
            text += PERSON_REPORT_EXPENSES_HEADER
            for detail in sorted(report.expenses_with_installments, key=lambda d: d.monthly_amount, reverse=True):
                text += PERSON_REPORT_EXPENSE_FORMAT.format(
                    local_id=detail.expense.local_id,
                    name=detail.expense.name,
                    amount=detail.monthly_amount,
                    current=detail.current_installment,
                    total=detail.total_installments,
                )
        else:
            text += PERSON_REPORT_EMPTY.format(
                name=report.member_name,
                month_name=MONTH_NAMES[report.month - 1],
                year=report.year,
            )

        return text

    def formatQuickReport(self, report: QuickReport) -> str:
        """
        Format quick report as readable text.

        Args:
            report: QuickReport object

        Returns:
            Formatted string representation
        """
        from Messages import (QUICK_REPORT_HEADER, QUICK_REPORT_CURRENT_MONTH, QUICK_REPORT_CURRENT_TOTAL,
                            QUICK_REPORT_CURRENT_COUNT, QUICK_REPORT_LAST_MONTH, QUICK_REPORT_LAST_TOTAL,
                            QUICK_REPORT_LAST_COUNT, QUICK_REPORT_TREND_UP, QUICK_REPORT_TREND_DOWN,
                            QUICK_REPORT_TREND_EQUAL, QUICK_REPORT_TREND_LABEL, QUICK_REPORT_INSTALLMENTS,
                            QUICK_REPORT_TOP_3)
        
        now = datetime.now()
        current_month_name = MONTH_NAMES[now.month - 1]
        if now.month == 1:
            prev_month_name = MONTH_NAMES[11]
        else:
            prev_month_name = MONTH_NAMES[now.month - 2]

        text = QUICK_REPORT_HEADER
        text += QUICK_REPORT_CURRENT_MONTH.format(month_name=current_month_name)
        text += QUICK_REPORT_CURRENT_TOTAL.format(total=report.current_month_total)
        text += QUICK_REPORT_CURRENT_COUNT.format(count=report.current_month_expenses)

        text += QUICK_REPORT_LAST_MONTH.format(month_name=prev_month_name)
        text += QUICK_REPORT_LAST_TOTAL.format(total=report.last_month_total)
        text += QUICK_REPORT_LAST_COUNT.format(count=report.last_month_expenses)

        # Month-over-month change indicator
        if report.month_over_month_change > 0:
            trend = QUICK_REPORT_TREND_UP.format(percentage=report.month_over_month_change)
        elif report.month_over_month_change < 0:
            trend = QUICK_REPORT_TREND_DOWN.format(percentage=report.month_over_month_change)
        else:
            trend = QUICK_REPORT_TREND_EQUAL

        text += QUICK_REPORT_TREND_LABEL.format(trend=trend)
        text += QUICK_REPORT_INSTALLMENTS.format(count=report.total_installments)

        if report.top_3_categories:
            text += f"\n{QUICK_REPORT_TOP_3}"
            for i, (name, amount) in enumerate(report.top_3_categories, 1):
                text += f"{i}. {name}: R${amount:,.2f}\n"

        return text

    def formatExpenseList(self, expenses: List[Expenses], member_names: dict | None = None) -> str:
        """
        Format a list of expenses as readable text.

        Args:
            expenses: List of Expenses objects
            member_names: Optional mapping of member_id -> name

        Returns:
            Formatted string representation
        """
        if not expenses:
            return "Nenhuma despesa encontrada."

        from Messages import MEMBER_NOT_INFORMED

        text = "📋 *Despesas:*\n\n"
        for expense in sorted(expenses, key=lambda e: e.local_id or 0):
            text += f"• [#{expense.local_id}] {expense.name}\n"
            text += f"  💵 R${float(expense.amount):,.2f} | "
            text += f"📅 {expense.date} | "
            text += f"📦 {expense.installment}x"
            if member_names is not None:
                member = member_names.get(expense.member_id, MEMBER_NOT_INFORMED)
                text += f" | 👤 {member}"
            text += "\n"

        return text


