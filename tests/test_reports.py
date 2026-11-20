from datetime import datetime
from unittest.mock import create_autospec
import pytest

from Database import IExpenseRepository, Expenses
from Reports import ReportGenerator, MonthlySummary, QuickReport


@pytest.fixture
def mock_repo():
    return create_autospec(IExpenseRepository, instance=True)


@pytest.fixture
def sample_expenses():
    return [
        Expenses(id=1, user_id=1, name="Supermercado", date="01-06-2026",
                 amount=150.50, installment=1, category_id=1,
                 payment_method="pix", local_id=1),
        Expenses(id=2, user_id=1, name="Gasolina", date="02-06-2026",
                 amount=80.00, installment=1, category_id=2,
                 payment_method="dinheiro", local_id=2),
        Expenses(id=3, user_id=1, name="Curso", date="05-06-2026",
                 amount=300.00, installment=3, category_id=4,
                 payment_method="credito", local_id=3),
        Expenses(id=4, user_id=1, name="Aluguel", date="10-06-2026",
                 amount=1200.00, installment=1, category_id=3,
                 payment_method="pix", local_id=4),
    ]


@pytest.fixture
def sample_categories():
    return [
        (1, "Alimentação"),
        (2, "Transporte"),
        (3, "Moradia"),
        (4, "Educação"),
    ]


class TestReportGenerator:
    def test_getMonthlySummary(self, mock_repo, sample_expenses, sample_categories):
        mock_repo.getByUserAndMonth.return_value = sample_expenses
        mock_repo.getAllCategories.return_value = sample_categories
        report_gen = ReportGenerator(mock_repo)

        summary = report_gen.getMonthlySummary(1, 2026, 6)

        assert isinstance(summary, MonthlySummary)
        assert summary.year == 2026
        assert summary.month == 6
        assert summary.total_expenses == 4
        assert summary.total_amount == pytest.approx(1530.50, 0.01)
        assert len(summary.expenses) == 4

    def test_getMonthlySummary_no_expenses(self, mock_repo):
        mock_repo.getByUserAndMonth.return_value = []
        mock_repo.getAllCategories.return_value = []
        report_gen = ReportGenerator(mock_repo)

        summary = report_gen.getMonthlySummary(1, 2026, 6)

        assert summary.total_expenses == 0
        assert summary.total_amount == 0.0
        assert len(summary.expenses) == 0

    def test_getQuickReport(self, mock_repo, sample_expenses):
        mock_repo.getByUserAndMonth.side_effect = [
            sample_expenses,
            [],
        ]
        mock_repo.getTotalByMonth.side_effect = [1730.50, 0.0]
        mock_repo.getAllCategories.return_value = []
        report_gen = ReportGenerator(mock_repo)

        report = report_gen.getQuickReport(1)

        assert isinstance(report, QuickReport)
        assert report.current_month_total == pytest.approx(1730.50, 0.01)
        assert report.current_month_expenses == 4
        assert report.last_month_total == 0.0
        assert report.last_month_expenses == 0

    def test_installment_info_calculation(self, mock_repo, sample_categories):
        expense = Expenses(id=1, user_id=1, name="Curso", date="10-04-2026",
                           amount=300.00, installment=3, category_id=4,
                           payment_method="credito", local_id=1)
        mock_repo.getByUserAndMonth.return_value = [expense]
        mock_repo.getAllCategories.return_value = sample_categories
        report_gen = ReportGenerator(mock_repo)

        summary = report_gen.getMonthlySummary(1, 2026, 6)

        assert len(summary.expenses_with_installments) == 1
        inst = summary.expenses_with_installments[0]
        assert inst.monthly_amount == pytest.approx(100.0, 0.01)
        assert inst.current_installment == 3
        assert inst.total_installments == 3

    def test_top_expenses_ordering(self, mock_repo, sample_expenses, sample_categories):
        mock_repo.getByUserAndMonth.return_value = sample_expenses
        mock_repo.getAllCategories.return_value = sample_categories
        report_gen = ReportGenerator(mock_repo)

        summary = report_gen.getMonthlySummary(1, 2026, 6)

        top = summary.top_expenses
        assert len(top) <= 5
        for i in range(len(top) - 1):
            assert top[i][1] >= top[i + 1][1]

    def test_formatMonthlySummary(self, mock_repo, sample_expenses, sample_categories):
        mock_repo.getByUserAndMonth.return_value = sample_expenses[:2]
        mock_repo.getAllCategories.return_value = sample_categories
        report_gen = ReportGenerator(mock_repo)
        summary = report_gen.getMonthlySummary(1, 2026, 6)

        output = report_gen.formatMonthlySummary(summary)

        assert "Supermercado" in output
        assert "Gasolina" in output

    def test_formatQuickReport(self, mock_repo, sample_expenses):
        mock_repo.getByUserAndMonth.side_effect = [sample_expenses, []]
        mock_repo.getTotalByMonth.side_effect = [1730.50, 1000.0]
        mock_repo.getAllCategories.return_value = []
        report_gen = ReportGenerator(mock_repo)
        report = report_gen.getQuickReport(1)

        output = report_gen.formatQuickReport(report)

        assert "1,730.50" in output
        assert "1,000.00" in output

    def test_formatExpenseList(self, mock_repo, sample_expenses):
        report_gen = ReportGenerator(mock_repo)

        output = report_gen.formatExpenseList(sample_expenses)

        assert "Supermercado" in output
        assert "Gasolina" in output
        assert "Curso" in output
        assert "Aluguel" in output

    def test_getQuickReport_with_installments(self, mock_repo, sample_expenses):
        mock_repo.getByUserAndMonth.side_effect = [sample_expenses, []]
        mock_repo.getTotalByMonth.side_effect = [1730.50, 0.0]
        mock_repo.getAllCategories.return_value = []
        report_gen = ReportGenerator(mock_repo)

        report = report_gen.getQuickReport(1)

        expected_installments = sum(1 for e in sample_expenses if e.installment > 1)
        assert report.total_installments == expected_installments

    def test_category_ordering_in_summary(self, mock_repo, sample_expenses, sample_categories):
        mock_repo.getByUserAndMonth.return_value = sample_expenses
        mock_repo.getAllCategories.return_value = sample_categories
        report_gen = ReportGenerator(mock_repo)

        summary = report_gen.getMonthlySummary(1, 2026, 6)

        cats = summary.categories_by_total
        for i in range(len(cats) - 1):
            assert cats[i][1] >= cats[i + 1][1]

    def test_getQuickReport_month_over_month_change(self, mock_repo, sample_expenses):
        now = datetime.now()
        mock_repo.getByUserAndMonth.side_effect = [sample_expenses, sample_expenses[:2]]
        mock_repo.getTotalByMonth.side_effect = [1730.50, 230.50]
        mock_repo.getAllCategories.return_value = []
        report_gen = ReportGenerator(mock_repo)

        report = report_gen.getQuickReport(1)

        assert report.month_over_month_change != 0.0

    def test_format_empty_expense_list(self, mock_repo):
        report_gen = ReportGenerator(mock_repo)
        output = report_gen.formatExpenseList([])
        assert "Nenhuma" in output
