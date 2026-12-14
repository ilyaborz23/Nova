from datetime import datetime, timedelta, timezone
import uuid
import pytest
from fastapi import HTTPException
from logic.admin_logic import AdminLogic
from logic.business_logic import BusinessLogic
from logic.usage_logic import UsageLogic
from routes import business_routes, public_routes
from utils.plans import plan_of

NOW = datetime(2026, 12, 14, 12, 0)


def test_plans_differ_in_chats_site_chat_and_products():
    social = plan_of({"plan": "social"}, NOW)
    assert (social["price"], social["chats"], social["site_chat"], social["products"]) == (199, 300, False, False)
    assert plan_of({"plan": "business"}, NOW)["chats"] == 1000
    shop = plan_of({"plan": "shop"}, NOW)
    assert (shop["chats"], shop["products"]) == (3000, True)


def test_the_trial_is_the_plan_itself_and_only_for_social_and_start():
    trial = plan_of({"plan": "social", "trial_ends_at": NOW + timedelta(days=3)}, NOW)
    assert trial["trial"] and not trial["site_chat"] and not trial["products"] and trial["chats"] == 300
    over = plan_of({"plan": "start", "trial_ends_at": NOW - timedelta(minutes=1)}, NOW)
    assert not over["trial"] and over["trial_ends_at"] is None
    assert not plan_of({"plan": "shop", "trial_ends_at": NOW + timedelta(days=3)}, NOW)["trial"]


def test_the_admins_own_limit_wins():
    assert plan_of({"plan": "start", "monthly_chat_limit": 50}, NOW)["chats"] == 50


def test_a_new_business_gets_14_days_of_its_plan(business):
    features = business["features"]
    assert features["plan"] == "start" and features["trial"] and not features["products"]
    days = (business["trial_ends_at"] - datetime.now(timezone.utc).replace(tzinfo=None)).days
    assert 13 <= days <= 14


def test_sign_up_on_a_plan(dal):
    tag = uuid.uuid4().hex[:10]
    for plan, expected in (("social", "social"), ("shop", "start")):  # shop has no trial: Nova switches it on
        owner_id, business = BusinessLogic(dal).register(f"t-{plan}-{tag}@example.com", "password123", f"T {tag}", plan)
        try:
            assert business["features"]["plan"] == expected and business["features"]["trial"]
        finally:
            dal.execute("DELETE FROM owners WHERE id = %s", (owner_id,))


def test_business_and_shop_have_no_trial(dal, business):
    AdminLogic(dal).set_plan(business["id"], "business", trial_days=14)
    assert BusinessLogic(dal).get_business(business["id"])["trial_ends_at"] is None


def test_admin_moves_a_business_between_plans(dal, business):
    logic = AdminLogic(dal)
    logic.set_plan(business["id"], "business", trial_days=0)
    moved = BusinessLogic(dal).get_business(business["id"])
    assert moved["features"]["plan"] == "business" and not moved["features"]["trial"]
    assert UsageLogic(dal).usage(moved)["limit"] == 1000
    details = logic.get_business_details(business["id"])
    assert details["features"]["chats"] == 1000 and details["default_chat_limit"] == 1000


def test_products_need_the_shop_plan(dal, business):
    # Not in the start plan, not even in its free trial
    with pytest.raises(HTTPException) as err:
        business_routes.require_products(business["id"], dal)
    assert err.value.status_code == 403
    AdminLogic(dal).set_plan(business["id"], "shop")
    business_routes.require_products(business["id"], dal)  # no error


def test_social_plan_has_no_chat_button_on_a_site(dal, business):
    assert public_routes.get_business_card(business["slug"], dal)["site_chat"] is True
    AdminLogic(dal).set_plan(business["id"], "social", trial_days=14)  # not even in its trial
    assert public_routes.get_business_card(business["slug"], dal)["site_chat"] is False


def test_billing_counts_plans_past_the_trial_and_lists_trials_that_end_soon(dal, business):
    admin = AdminLogic(dal)
    before = admin.get_billing()
    # A new start business is in its 14-day trial: not paying yet, and its trial does not end soon
    row = next(b for b in admin.get_businesses() if b["id"] == business["id"])
    assert (row["plan"], row["price"], row["trial"]) == ("start", 249, True)
    assert business["id"] not in [b["id"] for b in before["trials_ending"]]

    dal.execute("UPDATE businesses SET trial_ends_at = UTC_TIMESTAMP() + INTERVAL 2 DAY WHERE id = %s",
                (business["id"],))
    assert business["id"] in [b["id"] for b in admin.get_billing()["trials_ending"]]

    admin.set_plan(business["id"], "business", 0)  # paid from the start: no trial
    after = admin.get_billing()
    assert after["monthly"] == before["monthly"] + 449
    assert after["by_plan"]["business"] == before["by_plan"]["business"] + 1
    assert after["trials"] == before["trials"] - 1

    admin.set_free(business["id"], True)  # Nova's own chat, a friend: keeps the plan, pays nothing
    free = admin.get_billing()
    assert free["monthly"] == before["monthly"] and free["free"] == before["free"] + 1
    assert next(b for b in admin.get_businesses() if b["id"] == business["id"])["plan"] == "business"
    admin.set_free(business["id"], False)

    admin.set_active(business["id"], False)  # a blocked business pays nothing
    assert admin.get_billing()["monthly"] == before["monthly"]
