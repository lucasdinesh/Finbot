"""Business logic for expense operations."""
import logging
from typing import Optional, List
from datetime import datetime
from domain.Models import Expenses
from Database import IExpenseRepository
from utils.Validators import ExpenseValidator

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


_VALID_PAYMENT_METHODS = frozenset({"pix", "dinheiro", "credito"})


class ExpenseService:
    """Service layer for expense operations."""

    def __init__(self, repository: IExpenseRepository):
        self.repository = repository

    @staticmethod
    def _validateDate(date: str) -> None:
        try:
            datetime.strptime(date.strip(), "%d-%m-%Y")
        except ValueError:
            raise ValueError("DATE_NOT_SPECIFIED")

    @staticmethod
    def _validateAmount(amount: object) -> None:
        if not isinstance(amount, (int, float)) or amount <= 0:
            raise ValueError("VALUE_MUST_BE_POSITIVE")

    @staticmethod
    def _validateName(name: str) -> None:
        is_valid, err = ExpenseValidator.validateName(name)
        if not is_valid:
            raise ValueError(err)

    @staticmethod
    def _validateInstallments(installments: object) -> None:
        if not isinstance(installments, int) or installments < 1 or installments > 1000:
            raise ValueError("INSTALLMENTS_INVALID")

    @staticmethod
    def _validatePaymentMethod(payment_method: object) -> None:
        if payment_method is not None:
            pm = str(payment_method).lower().strip()
            if pm not in _VALID_PAYMENT_METHODS:
                raise ValueError("PAYMENT_METHOD_INVALID")

    @staticmethod
    def _validatePerson(person: object) -> None:
        if person is None:
            return
        if not isinstance(person, str) or not person.strip():
            raise ValueError("PERSON_INVALID")
        if len(person.strip()) > 50:
            raise ValueError("PERSON_TOO_LONG")

    def createExpense(
        self,
        user_id: int,
        name: str,
        amount: float,
        installments: int,
        date: str = None,
        category_id: int = None,
        payment_method: str = None,
        person: str = None,
    ) -> Optional[str]:
        if date:
            self._validateDate(date)

        self._validateAmount(amount)
        self._validateName(name)
        self._validateInstallments(installments)
        self._validatePaymentMethod(payment_method)
        self._validatePerson(person)
        if isinstance(person, str):
            person = person.strip()

        logger.info(
            "Saving expense: user=%d, name=%s, amount=%.2f, installments=%d, date=%s, category_id=%s, payment_method=%s, person=%s",
            user_id, name, amount, installments, date or "today", category_id, payment_method, person,
        )
        add_kwargs = {
            "name": name,
            "amount": amount,
            "installment": installments,
            "user_id": user_id,
            "date": date,
            "category_id": category_id,
            "payment_method": payment_method,
        }
        if person is not None:
            add_kwargs["person"] = person
        self.repository.add(**add_kwargs)
        logger.info("Expense saved successfully")

        alert = self._checkBudgetAlert(user_id, category_id)
        return alert

    def _checkBudgetAlert(self, user_id: int, category_id: int | None) -> Optional[str]:
        if category_id is None:
            return None
        now = datetime.now()
        budgets = self.repository.getBudgetsForMonth(user_id, now.month, now.year)
        for b in budgets:
            if b["category_id"] == category_id:
                total = self.repository.getCategoryTotalForMonth(
                    user_id, category_id, now.month, now.year
                )
                if total > b["amount"]:
                    from Messages import BUDGET_OVER
                    return BUDGET_OVER.format(total=total, budget=b["amount"], category=b["category_name"])
        return None

    def getUserExpenses(self, user_id: int) -> List[Expenses]:
        result = self.repository.getByUser(user_id)
        logger.info("get_user_expenses(user=%d): %d expenses", user_id, len(result))
        return result

    def getExpensesByMonth(
        self, 
        user_id: int, 
        year: int, 
        month: int
    ) -> List[Expenses]:
        result = self.repository.getByUserAndMonth(user_id, year, month)
        logger.info("get_expenses_by_month(user=%d, %d-%02d): %d expenses",
                     user_id, year, month, len(result))
        return result

    def getExpensesByPersonAndMonth(self, person: str, year: int, month: int) -> List[Expenses]:
        """Family mode: all users' expenses attributed to a person."""
        result = self.repository.getByPersonAndMonth(person, year, month)
        logger.info("get_expenses_by_person_and_month(person=%s, %d-%02d): %d expenses",
                     person, year, month, len(result))
        return result

    def getTotalByMonth(
        self, 
        user_id: int, 
        year: int, 
        month: int
    ) -> float:
        total = self.repository.getTotalByMonth(user_id, year, month)
        logger.info("get_total_by_month(user=%d, %d-%02d): R$ %.2f",
                     user_id, year, month, total)
        return total

    def getExpensesByDateRange(
        self, 
        start_date: str, 
        end_date: str
    ) -> List[Expenses]:
        result = self.repository.getByDateInterval(start_date, end_date)
        logger.info("get_expenses_by_date_range(%s to %s): %d expenses",
                     start_date, end_date, len(result))
        return result

    def getExpenseById(self, expense_id: int) -> Expenses:
        logger.info("get_expense_by_id(id=%d)", expense_id)
        return self.repository.get(expense_id)

    def getExpenseByUserAndLocalId(self, user_id: int, local_id: int) -> Expenses:
        logger.info("get_expense_by_user_and_local_id(user=%d, local_id=%d)", user_id, local_id)
        return self.repository.getByUserAndLocalId(user_id, local_id)

    def deleteExpense(self, expense_id: int) -> None:
        logger.info("delete_expense(id=%d)", expense_id)
        self.repository.delete(expense_id)

    def searchExpensesByName(self, user_id: int, query: str) -> list[Expenses]:
        logger.info("search_expenses_by_name(user=%d, query=%s)", user_id, query)
        return self.repository.searchByName(user_id, query)

    def updateExpense(self, expense_id: int, **kwargs) -> None:
        if "amount" in kwargs:
            self._validateAmount(kwargs["amount"])
        if "name" in kwargs:
            self._validateName(kwargs["name"])
        if "installment" in kwargs:
            self._validateInstallments(kwargs["installment"])
        if "date" in kwargs and kwargs["date"] is not None:
            self._validateDate(kwargs["date"])
        if "payment_method" in kwargs:
            self._validatePaymentMethod(kwargs["payment_method"])
        if "person" in kwargs:
            self._validatePerson(kwargs["person"])
            if isinstance(kwargs["person"], str):
                kwargs["person"] = kwargs["person"].strip()
        logger.info("update_expense(id=%d, kwargs=%s)", expense_id, kwargs)
        self.repository.update(expense_id, **kwargs)

    def getCategories(self, user_id: int | None = None) -> list[tuple]:
        return self.repository.getAllCategories(user_id)

    def createCategory(self, name: str, user_id: int | None = None) -> int:
        if not name:
            raise ValueError("NAME_EMPTY")
        if len(name) > 100:
            raise ValueError("NAME_TOO_LONG")
        return self.repository.createCategory(name, user_id)

    def getCategoryTotalForMonth(self, user_id: int, category_id: int, month: int, year: int) -> float:
        return self.repository.getCategoryTotalForMonth(user_id, category_id, month, year)

    def setBudget(self, user_id: int, category_id: int, month: int, year: int, amount: float) -> None:
        self._validateAmount(amount)
        self.repository.setBudget(user_id, category_id, month, year, amount)

    def getBudgetsForMonth(self, user_id: int, month: int, year: int) -> list[dict]:
        return self.repository.getBudgetsForMonth(user_id, month, year)

    def addSavingsGoal(self, user_id: int, name: str, target_amount: float, deadline: str | None) -> int:
        if not name:
            raise ValueError("NAME_EMPTY")
        if len(name) > 100:
            raise ValueError("NAME_TOO_LONG")
        self._validateAmount(target_amount)
        if deadline is not None:
            self._validateDate(deadline)
        return self.repository.addSavingsGoal(user_id, name, target_amount, deadline)

    def getSavingsGoals(self, user_id: int) -> list[dict]:
        return self.repository.getSavingsGoals(user_id)

    def contributeToGoal(self, goal_id: int, amount: float) -> None:
        self._validateAmount(amount)
        self.repository.contributeToGoal(goal_id, amount)

    def deleteSavingsGoal(self, goal_id: int) -> None:
        self.repository.deleteSavingsGoal(goal_id)

    # --- People ---

    def getPeople(self) -> list[tuple]:
        return self.repository.getPeople()

    def addPerson(self, name: str) -> int:
        name = (name or "").strip()
        if not name:
            raise ValueError("NAME_EMPTY")
        if len(name) > 50:
            raise ValueError("NAME_TOO_LONG")
        return self.repository.addPerson(name)

    def deletePerson(self, person_id: int) -> None:
        self.repository.deletePerson(person_id)

    def addRecurringExpense(self, user_id: int, name: str, amount: float,
                              category_id: int | None, payment_method: str | None,
                              day_of_month: int, person: str | None = None) -> int:
        if not name:
            raise ValueError("NAME_EMPTY")
        if len(name) > 100:
            raise ValueError("NAME_TOO_LONG")
        self._validateAmount(amount)
        if payment_method is not None:
            self._validatePaymentMethod(payment_method)
        self._validatePerson(person)
        if isinstance(person, str):
            person = person.strip()
        if not isinstance(day_of_month, int) or day_of_month < 1 or day_of_month > 31:
            raise ValueError("DAY_INVALID")
        if person is None:
            return self.repository.addRecurringExpense(
                user_id, name, amount, category_id, payment_method, day_of_month
            )
        return self.repository.addRecurringExpense(
            user_id, name, amount, category_id, payment_method, day_of_month, person
        )

    def getRecurringExpenses(self, user_id: int) -> list[dict]:
        return self.repository.getRecurringExpenses(user_id)

    def getDueRecurringExpenses(self) -> list[dict]:
        return self.repository.getDueRecurringExpenses()

    def markRecurringGenerated(self, recurring_id: int, date: str) -> None:
        self.repository.markRecurringGenerated(recurring_id, date)

    def deleteRecurringExpense(self, recurring_id: int) -> None:
        self.repository.deleteRecurringExpense(recurring_id)
