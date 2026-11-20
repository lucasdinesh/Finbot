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
    def _normalizeMemberName(name: str) -> str:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("MEMBER_NAME_EMPTY")
        name = name.strip()
        if len(name) > 50:
            raise ValueError("MEMBER_NAME_TOO_LONG")
        return name

    def _validateMember(self, user_id: int, member_id: int | None) -> None:
        if member_id is None:
            return
        if not self.repository.getMember(user_id, member_id):
            raise ValueError("MEMBER_NOT_FOUND")

    def createExpense(
        self,
        user_id: int,
        name: str,
        amount: float,
        installments: int,
        date: str = None,
        category_id: int = None,
        payment_method: str = None,
        member_id: int = None,
    ) -> Optional[str]:
        if date:
            self._validateDate(date)

        self._validateAmount(amount)
        self._validateName(name)
        self._validateInstallments(installments)
        self._validatePaymentMethod(payment_method)
        self._validateMember(user_id, member_id)

        logger.info(
            "Saving expense: user=%d, name=%s, amount=%.2f, installments=%d, date=%s, category_id=%s, payment_method=%s, member_id=%s",
            user_id, name, amount, installments, date or "today", category_id, payment_method, member_id,
        )
        self.repository.add(
            name=name,
            amount=amount,
            installment=installments,
            user_id=user_id,
            date=date,
            category_id=category_id,
            payment_method=payment_method,
            member_id=member_id,
        )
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
        if "member_id" in kwargs and kwargs["member_id"] is not None:
            expense = self.repository.get(expense_id)
            self._validateMember(expense.user_id, kwargs["member_id"])
        logger.info("update_expense(id=%d, kwargs=%s)", expense_id, kwargs)
        self.repository.update(expense_id, **kwargs)

    # --- Member ---

    def getMembers(self, user_id: int, includeInactive: bool = False) -> list[tuple]:
        return self.repository.getMembers(user_id, includeInactive)

    def getMemberNames(self, user_id: int, includeInactive: bool = True) -> dict[int, str]:
        return dict(self.repository.getMembers(user_id, includeInactive))

    def createMember(self, user_id: int, name: str) -> int:
        normalized = self._normalizeMemberName(name)
        return self.repository.createMember(user_id, normalized)

    def renameMember(self, user_id: int, member_id: int, name: str) -> None:
        normalized = self._normalizeMemberName(name)
        self._validateMember(user_id, member_id)
        for existing_id, existing_name in self.repository.getMembers(user_id, includeInactive=True):
            if existing_id != member_id and existing_name.lower() == normalized.lower():
                raise ValueError("MEMBER_EXISTS")
        self.repository.renameMember(user_id, member_id, normalized)

    def deactivateMember(self, user_id: int, member_id: int) -> None:
        self._validateMember(user_id, member_id)
        self.repository.deactivateMember(user_id, member_id)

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

    def addRecurringExpense(self, user_id: int, name: str, amount: float,
                              category_id: int | None, payment_method: str | None,
                              day_of_month: int, member_id: int | None = None) -> int:
        if not name:
            raise ValueError("NAME_EMPTY")
        if len(name) > 100:
            raise ValueError("NAME_TOO_LONG")
        self._validateAmount(amount)
        if payment_method is not None:
            self._validatePaymentMethod(payment_method)
        if not isinstance(day_of_month, int) or day_of_month < 1 or day_of_month > 31:
            raise ValueError("DAY_INVALID")
        self._validateMember(user_id, member_id)
        return self.repository.addRecurringExpense(user_id, name, amount, category_id, payment_method, day_of_month, member_id)

    def getRecurringExpenses(self, user_id: int) -> list[dict]:
        return self.repository.getRecurringExpenses(user_id)

    def getDueRecurringExpenses(self) -> list[dict]:
        return self.repository.getDueRecurringExpenses()

    def markRecurringGenerated(self, recurring_id: int, date: str) -> None:
        self.repository.markRecurringGenerated(recurring_id, date)

    def deleteRecurringExpense(self, recurring_id: int) -> None:
        self.repository.deleteRecurringExpense(recurring_id)
