import contextlib
import sqlite3
from abc import abstractmethod, ABC
from dataclasses import dataclass
from typing import Generic, TypeVar, Optional

T = TypeVar('T')  # Define a generic type variable for Repository


@dataclass
class Expenses:
    id: Optional[int]
    user_id: int
    name: str
    date: str
    amount: float
    installment: int
    category_id: Optional[int] = None
    payment_method: Optional[str] = None
    local_id: Optional[int] = None
    member_id: Optional[int] = None


class IExpenseRepository(ABC):
    """Interface/Abstract base class for Expense Repository implementations.

    This abstraction layer allows for multiple implementations (SQLite, Cloud DB, etc.)
    without changing the business logic in main.py. Similar to Java interfaces.
    """

    @abstractmethod
    def get(self, id: int) -> Expenses:
        """Get a single expense by ID."""
        raise NotImplementedError

    @abstractmethod
    def getAll(self) -> list[Expenses]:
        """Get all expenses."""
        raise NotImplementedError

    @abstractmethod
    def getByUser(self, user_id: int) -> list[Expenses]:
        """Get all expenses for a specific user."""
        raise NotImplementedError

    @abstractmethod
    def getByDateInterval(self, start_date: str, end_date: str) -> list[Expenses]:
        """Get expenses within a date interval (format: DD-MM-YYYY)."""
        raise NotImplementedError

    @abstractmethod
    def getByUserAndMonth(self, user_id: int, year: int, month: int) -> list[Expenses]:
        """Get all expenses for a specific user in a given month."""
        raise NotImplementedError

    @abstractmethod
    def getTotalByMonth(self, user_id: int, year: int, month: int) -> float:
        """Get total expense amount for a user in a given month."""
        raise NotImplementedError

    @abstractmethod
    def add(self, **kwargs: object) -> None:
        """Add a new expense. Required kwargs: name, amount, installment, user_id."""
        raise NotImplementedError

    @abstractmethod
    def update(self, id: int, **kwargs: object) -> None:
        """Update an expense by ID."""
        raise NotImplementedError

    @abstractmethod
    def delete(self, id: int) -> None:
        """Delete an expense by ID."""
        raise NotImplementedError

    @abstractmethod
    def getByUserAndLocalId(self, user_id: int, local_id: int) -> Expenses:
        """Get expense by user_id and local_id (sequential per-user ID)."""
        raise NotImplementedError

    @abstractmethod
    def searchByName(self, user_id: int, query: str) -> list[Expenses]:
        """Search expenses by name (LIKE)."""
        raise NotImplementedError

    # --- Member (family member / card holder) ---

    @abstractmethod
    def getMembers(self, user_id: int, includeInactive: bool = False) -> list[tuple]:
        """Return list of (id, name) members belonging to a user."""
        raise NotImplementedError

    @abstractmethod
    def getMember(self, user_id: int, member_id: int) -> tuple | None:
        """Return (id, name) for a member, or None if it does not belong to the user."""
        raise NotImplementedError

    @abstractmethod
    def createMember(self, user_id: int, name: str) -> int:
        """Create a member, reactivating an existing one with the same name."""
        raise NotImplementedError

    @abstractmethod
    def renameMember(self, user_id: int, member_id: int, name: str) -> None:
        """Rename a member."""
        raise NotImplementedError

    @abstractmethod
    def deactivateMember(self, user_id: int, member_id: int) -> None:
        """Soft-delete a member so historical expenses keep their attribution."""
        raise NotImplementedError

    # --- Category ---

    @abstractmethod
    def getAllCategories(self, user_id: int | None = None) -> list[tuple]:
        """Return list of (id, name). If user_id given, includes global + user's custom."""
        raise NotImplementedError

    @abstractmethod
    def createCategory(self, name: str, user_id: int | None = None) -> int:
        """Create a new category. user_id=None means global."""
        raise NotImplementedError

    @abstractmethod
    def getCategoryTotalForMonth(self, user_id: int, category_id: int, month: int, year: int) -> float:
        """Sum of expenses in a category for a given month."""
        raise NotImplementedError

    # --- Budget ---

    @abstractmethod
    def setBudget(self, user_id: int, category_id: int, month: int, year: int, amount: float) -> None:
        """Upsert a monthly budget for a category."""
        raise NotImplementedError

    @abstractmethod
    def getBudgetsForMonth(self, user_id: int, month: int, year: int) -> list[dict]:
        """Return list of {category_id, category_name, amount} for the month."""
        raise NotImplementedError

    # --- Savings Goal ---

    @abstractmethod
    def addSavingsGoal(self, user_id: int, name: str, target_amount: float, deadline: str | None) -> int:
        raise NotImplementedError

    @abstractmethod
    def getSavingsGoals(self, user_id: int) -> list[dict]:
        """Return list of {id, name, target_amount, current_amount, deadline, created_at}."""
        raise NotImplementedError

    @abstractmethod
    def contributeToGoal(self, goal_id: int, amount: float) -> None:
        raise NotImplementedError

    @abstractmethod
    def deleteSavingsGoal(self, goal_id: int) -> None:
        raise NotImplementedError

    # --- Recurring Expense ---

    @abstractmethod
    def addRecurringExpense(
        self, user_id: int, name: str, amount: float,
        category_id: int | None, payment_method: str | None,
        day_of_month: int, member_id: int | None = None,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    def getRecurringExpenses(self, user_id: int) -> list[dict]:
        """Return list of recurring expense dicts."""
        raise NotImplementedError

    @abstractmethod
    def getDueRecurringExpenses(self) -> list[dict]:
        """Return all active recurring expenses where last_generated < this month."""
        raise NotImplementedError

    @abstractmethod
    def markRecurringGenerated(self, recurring_id: int, date: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def deleteRecurringExpense(self, recurring_id: int) -> None:
        raise NotImplementedError
