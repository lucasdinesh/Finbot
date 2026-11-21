"""Tests for per-person attribution and the DB-managed people list."""
from unittest.mock import create_autospec

import pytest

import LocalRepository
from Database import IExpenseRepository, Expenses
from services.ExpenseService import ExpenseService
from services.ReportService import ReportService


@pytest.fixture
def mock_repo():
    return create_autospec(IExpenseRepository, instance=True)


@pytest.fixture
def person_expenses():
    return [
        Expenses(id=1, user_id=10, name="Mercado", date="10-11-2026",
                 amount=120.0, installment=1, category_id=None,
                 payment_method="credito", local_id=1, person="Lucas"),
        Expenses(id=2, user_id=20, name="Farmacia", date="12-11-2026",
                 amount=60.0, installment=1, category_id=None,
                 payment_method="pix", local_id=1, person="Lucas"),
    ]


class TestPeopleService:
    def test_add_person_trims_name(self, mock_repo):
        mock_repo.addPerson.return_value = 7
        service = ExpenseService(mock_repo)

        assert service.addPerson("  Lucas  ") == 7
        mock_repo.addPerson.assert_called_once_with("Lucas")

    def test_add_person_rejects_empty_name(self, mock_repo):
        service = ExpenseService(mock_repo)

        with pytest.raises(ValueError, match="NAME_EMPTY"):
            service.addPerson("   ")
        mock_repo.addPerson.assert_not_called()

    def test_get_people(self, mock_repo):
        mock_repo.getPeople.return_value = [(1, "Ana"), (2, "Lucas")]
        service = ExpenseService(mock_repo)

        assert service.getPeople() == [(1, "Ana"), (2, "Lucas")]


class TestPersonOnExpense:
    def test_create_expense_saves_person(self, mock_repo):
        mock_repo.getBudgetsForMonth.return_value = []
        service = ExpenseService(mock_repo)

        service.createExpense(
            user_id=1, name="Mercado", amount=100.0, installments=1,
            date="01-06-2026", category_id=1, payment_method="credito",
            person="Lucas",
        )

        _, kwargs = mock_repo.add.call_args
        assert kwargs["person"] == "Lucas"

    def test_create_expense_without_person_keeps_legacy_call(self, mock_repo):
        mock_repo.getBudgetsForMonth.return_value = []
        service = ExpenseService(mock_repo)

        service.createExpense(
            user_id=1, name="Mercado", amount=100.0, installments=1,
            date="01-06-2026", category_id=1, payment_method="pix",
        )

        _, kwargs = mock_repo.add.call_args
        assert "person" not in kwargs

    def test_update_expense_validates_person(self, mock_repo):
        service = ExpenseService(mock_repo)

        with pytest.raises(ValueError, match="PERSON_INVALID"):
            service.updateExpense(1, person="  ")
        mock_repo.update.assert_not_called()


class TestPersonReport:
    def test_get_person_monthly_summary_uses_family_query(self, mock_repo, person_expenses):
        mock_repo.getByPersonAndMonth.return_value = person_expenses
        mock_repo.getAllCategories.return_value = []
        service = ReportService(mock_repo)

        summary = service.getPersonMonthlySummary("Lucas", 2026, 11)

        mock_repo.getByPersonAndMonth.assert_called_once_with("Lucas", 2026, 11)
        assert summary.total_expenses == 2
        assert summary.total_amount == pytest.approx(180.0)

    def test_format_person_summary(self, mock_repo, person_expenses):
        mock_repo.getByPersonAndMonth.return_value = person_expenses
        mock_repo.getAllCategories.return_value = []
        service = ReportService(mock_repo)
        summary = service.getPersonMonthlySummary("Lucas", 2026, 11)

        text = service.formatPersonSummary(summary, "Lucas")

        assert "Lucas" in text
        assert "Mercado" in text
        assert "180.00" in text

    def test_csv_export_contains_person_and_total(self, mock_repo, person_expenses):
        mock_repo.getByPersonAndMonth.return_value = person_expenses
        mock_repo.getAllCategories.return_value = []
        service = ReportService(mock_repo)
        summary = service.getPersonMonthlySummary("Lucas", 2026, 11)

        data = service.buildPersonCsv(summary, "Lucas").decode("utf-8-sig")

        assert "Data;Despesa;Pessoa" in data
        assert "Mercado" in data
        assert "Lucas" in data
        assert "180,00" in data

    def test_xlsx_export_is_valid_zip(self, mock_repo, person_expenses):
        mock_repo.getByPersonAndMonth.return_value = person_expenses
        mock_repo.getAllCategories.return_value = []
        service = ReportService(mock_repo)
        summary = service.getPersonMonthlySummary("Lucas", 2026, 11)

        data = service.buildPersonXlsx(summary, "Lucas")

        assert data[:2] == b"PK"


class TestLocalRepositoryPerson:
    @pytest.fixture
    def repo(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            LocalRepository, "DATABASE", str(tmp_path / "person_test.db")
        )
        return LocalRepository.LocalRepository()

    def test_people_crud(self, repo):
        person_id = repo.addPerson("Lucas")
        assert repo.getPeople() == [(person_id, "Lucas")]

        # Adding the same name twice must not duplicate it.
        assert repo.addPerson("Lucas") == person_id
        assert len(repo.getPeople()) == 1

        repo.deletePerson(person_id)
        assert repo.getPeople() == []

    def test_expense_person_roundtrip(self, repo):
        repo.addPerson("Lucas")
        repo.add(
            name="Mercado", amount=120.0, installment=1, user_id=10,
            date="10-11-2026", category_id=None, payment_method="credito",
            person="Lucas",
        )

        expenses = repo.getByPersonAndMonth("Lucas", 2026, 11)

        assert len(expenses) == 1
        assert expenses[0].name == "Mercado"
        assert expenses[0].person == "Lucas"
        assert expenses[0].local_id is not None

    def test_unattributed_expenses_are_reported_as_not_informed(self, repo):
        repo.add(
            name="Sem dono", amount=10.0, installment=1, user_id=10,
            date="10-11-2026",
        )

        expenses = repo.getByPersonAndMonth("Não informado", 2026, 11)

        assert len(expenses) == 1
        assert expenses[0].person is None

    def test_recurring_expense_keeps_person(self, repo):
        repo.addPerson("Lucas")
        recurring_id = repo.addRecurringExpense(
            10, "Netflix", 55.90, None, "credito", 15, "Lucas"
        )

        items = repo.getRecurringExpenses(10)

        assert items[0]["id"] == recurring_id
        assert items[0]["person"] == "Lucas"
