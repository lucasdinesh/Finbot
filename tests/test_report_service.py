from unittest.mock import create_autospec
import pytest
from Database import IExpenseRepository, Expenses
from services.ReportService import ReportService
from Reports import MonthlySummary, QuickReport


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
    ]


@pytest.fixture
def sample_categories():
    return [
        (1, "Alimentação"),
        (2, "Transporte"),
    ]


class TestReportService:
    def test_getMonthlySummary(self, mock_repo, sample_expenses, sample_categories):
        mock_repo.getByUserAndMonth.return_value = sample_expenses
        mock_repo.getAllCategories.return_value = sample_categories
        service = ReportService(mock_repo)

        summary = service.getMonthlySummary(1, 2026, 6)

        assert isinstance(summary, MonthlySummary)
        assert summary.total_expenses == 2
        assert summary.total_amount == pytest.approx(230.50, 0.01)

    def test_getMonthlySummary_no_expenses(self, mock_repo):
        mock_repo.getByUserAndMonth.return_value = []
        mock_repo.getAllCategories.return_value = []
        service = ReportService(mock_repo)

        summary = service.getMonthlySummary(1, 2026, 6)

        assert summary.total_expenses == 0
        assert summary.total_amount == 0.0

    def test_getQuickReport(self, mock_repo, sample_expenses):
        from datetime import datetime
        mock_repo.getByUserAndMonth.side_effect = [sample_expenses, []]
        mock_repo.getTotalByMonth.side_effect = [230.50, 0.0]
        mock_repo.getAllCategories.return_value = []
        service = ReportService(mock_repo)

        report = service.getQuickReport(1)

        assert isinstance(report, QuickReport)
        assert report.current_month_total == pytest.approx(230.50, 0.01)

    def test_formatMonthlySummary(self, mock_repo, sample_expenses, sample_categories):
        mock_repo.getByUserAndMonth.return_value = sample_expenses
        mock_repo.getAllCategories.return_value = sample_categories
        service = ReportService(mock_repo)
        summary = service.getMonthlySummary(1, 2026, 6)

        output = service.formatMonthlySummary(summary)

        assert isinstance(output, str)
        assert "Supermercado" in output

    def test_formatQuickReport(self, mock_repo, sample_expenses):
        mock_repo.getByUserAndMonth.side_effect = [sample_expenses, []]
        mock_repo.getTotalByMonth.side_effect = [230.50, 0.0]
        mock_repo.getAllCategories.return_value = []
        service = ReportService(mock_repo)
        report = service.getQuickReport(1)

        output = service.formatQuickReport(report)

        assert isinstance(output, str)
