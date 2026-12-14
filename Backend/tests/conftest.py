"""Tests run against the MySQL database in Backend/.env (a local NovaDB with every migration applied).
Each test gets its own throwaway owner and business, deleted afterwards (the rest cascades)."""
import os
import sys
import uuid
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from logic.business_logic import BusinessLogic  # noqa: E402
from logic.chat_logic import ChatLogic  # noqa: E402
from utils.dal import DAL  # noqa: E402


class FakeNotifier:
    """Records the owner notifications instead of sending emails."""

    def __init__(self):
        self.sent = []

    def notify(self, business, event, conversation_id, **data):
        self.sent.append((event, data))


@pytest.fixture
def dal():
    dal = DAL()
    yield dal
    dal.close()


@pytest.fixture
def business(dal):
    tag = uuid.uuid4().hex[:10]
    owner_id, business = BusinessLogic(dal).register(f"test-{tag}@example.com", "password123", f"Test {tag}")
    yield business
    dal.execute("DELETE FROM owners WHERE id = %s", (owner_id,))


@pytest.fixture
def chat(dal, business):
    """A new customer conversation of the test business: its id."""
    return ChatLogic(dal).create_conversation(business["id"])["id"]


@pytest.fixture
def notifier(monkeypatch):
    fake = FakeNotifier()
    # The routes create their own NotificationService: record those too
    monkeypatch.setattr("services.notification_service.NotificationService.notify",
                        lambda self, *args, **kwargs: fake.notify(*args, **kwargs))
    return fake
