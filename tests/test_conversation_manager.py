import pytest
from state.ConversationManager import ConversationManager


class TestUserState:
    def test_set_and_getUserState(self):
        manager = ConversationManager()
        manager.setUserState(1, {"step": "awaiting_value", "valor": None})

        state = manager.getUserState(1)
        assert state == {"step": "awaiting_value", "valor": None}

    def test_getUserState_default(self):
        manager = ConversationManager()
        state = manager.getUserState(999)
        assert state == {}

    def test_updateUserState(self):
        manager = ConversationManager()
        manager.setUserState(1, {"step": "awaiting_value"})
        manager.updateUserState(1, "valor_despesa", "150.00")

        state = manager.getUserState(1)
        assert state["step"] == "awaiting_value"
        assert state["valor_despesa"] == "150.00"

    def test_clearUserState(self):
        manager = ConversationManager()
        manager.setUserState(1, {"step": "done"})
        manager.clearUserState(1)

        state = manager.getUserState(1)
        assert state == {}

    def test_clearUserState_nonexistent(self):
        manager = ConversationManager()
        manager.clearUserState(999)
        state = manager.getUserState(999)
        assert state == {}

    def test_multiple_users_independent(self):
        manager = ConversationManager()
        manager.setUserState(1, {"step": "step1"})
        manager.setUserState(2, {"step": "step2"})

        assert manager.getUserState(1) == {"step": "step1"}
        assert manager.getUserState(2) == {"step": "step2"}

    def test_update_creates_state_if_not_exists(self):
        manager = ConversationManager()
        manager.updateUserState(1, "key", "value")

        state = manager.getUserState(1)
        assert state == {"key": "value"}


class TestDateSelectionState:
    def test_initDateSelection(self):
        manager = ConversationManager()
        manager.initDateSelection(100, 2026, 6)

        state = manager.getDateSelectionState(100)
        assert state["start_selected"] is False
        assert state["end_selected"] is False
        assert state["start_date"] is None
        assert state["end_date"] is None

    def test_initDateSelection_sets_shown_date(self):
        manager = ConversationManager()
        manager.initDateSelection(100, 2026, 6)
        assert manager.getShownDate(100) == (2026, 6)

    def test_updateDateSelectionState(self):
        manager = ConversationManager()
        manager.initDateSelection(100, 2026, 6)
        manager.updateDateSelectionState(100, "start_date", "01-06-2026")

        state = manager.getDateSelectionState(100)
        assert state["start_date"] == "01-06-2026"

    def test_get_date_selection_default(self):
        manager = ConversationManager()
        state = manager.getDateSelectionState(999)
        assert state == {}

    def test_clearDateSelection(self):
        manager = ConversationManager()
        manager.initDateSelection(100, 2026, 6)
        manager.clearDateSelection(100)

        state = manager.getDateSelectionState(100)
        assert state == {}

    def test_shown_date(self):
        manager = ConversationManager()
        manager.setShownDate(100, 2026, 6)

        shown = manager.getShownDate(100)
        assert shown == (2026, 6)

    def test_shown_date_default(self):
        from datetime import datetime
        manager = ConversationManager()
        shown = manager.getShownDate(999)
        assert shown == (datetime.now().year, datetime.now().month)

    def test_multiple_chats_independent(self):
        manager = ConversationManager()
        manager.initDateSelection(100, 2026, 6)
        manager.initDateSelection(200, 2025, 1)

        s1 = manager.getDateSelectionState(100)
        s2 = manager.getDateSelectionState(200)
        assert s1["end_selected"] is False
        assert s2["end_selected"] is False
        assert manager.getShownDate(100) == (2026, 6)
        assert manager.getShownDate(200) == (2025, 1)


class TestReceiptState:
    def test_set_and_getReceiptState(self):
        manager = ConversationManager()
        data = {"step": "confirming", "parsed_data": {"amount": 150.0}}
        manager.setReceiptState(1, data)

        state = manager.getReceiptState(1)
        assert state == data

    def test_getReceiptState_default(self):
        manager = ConversationManager()
        state = manager.getReceiptState(999)
        assert state == {}

    def test_updateReceiptState(self):
        manager = ConversationManager()
        manager.setReceiptState(1, {"step": "confirming", "parsed_data": {}})
        manager.updateReceiptState(1, "payment_method", "pix")

        state = manager.getReceiptState(1)
        assert state["step"] == "confirming"
        assert state["payment_method"] == "pix"

    def test_updateReceiptState_with_nested(self):
        manager = ConversationManager()
        manager.setReceiptState(1, {"step": "confirming", "parsed_data": {"amount": 100.0}})
        manager.updateReceiptState(1, "parsed_data", {
            **manager.getReceiptState(1).get("parsed_data", {}),
            "store_name": "Supermercado",
        })

        state = manager.getReceiptState(1)
        assert state["parsed_data"]["amount"] == 100.0
        assert state["parsed_data"]["store_name"] == "Supermercado"

    def test_clearReceiptState(self):
        manager = ConversationManager()
        manager.setReceiptState(1, {"step": "done"})
        manager.clearReceiptState(1)

        state = manager.getReceiptState(1)
        assert state == {}
