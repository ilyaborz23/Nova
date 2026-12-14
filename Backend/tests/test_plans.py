from datetime import datetime, timedelta, timezone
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


def test_the_trial_has_everything_with_the_plans_chats():
    trial = plan_of({"plan": "social", "trial_ends_at": NOW + timedelta(days=3)}, NOW)
    assert trial["trial"] and trial["site_chat"] and trial["products"] and trial["chats"] == 300
    over = plan_of({"plan": "social", "trial_ends_at": NOW - timedelta(minutes=1)}, NOW)
    assert not over["trial"] and not over["site_chat"] and over["trial_ends_at"] is None


def test_the_admins_own_limit_wins():
    assert plan_of({"plan": "start", "monthly_chat_limit": 50}, NOW)["chats"] == 50


def test_a_new_business_gets_14_days_of_trial(business):
    features = business["features"]
    assert features["plan"] == "start" and features["trial"] and features["products"]
    days = (business["trial_ends_at"] - datetime.now(timezone.utc).replace(tzinfo=None)).days
    assert 13 <= days <= 14


def test_admin_moves_a_business_between_plans(dal, business):
    logic = AdminLogic(dal)
    logic.set_plan(business["id"], "business", trial_days=0)
    moved = BusinessLogic(dal).get_business(business["id"])
    assert moved["features"]["plan"] == "business" and not moved["features"]["trial"]
    assert UsageLogic(dal).usage(moved)["limit"] == 1000
    details = logic.get_business_details(business["id"])
    assert details["features"]["chats"] == 1000 and details["default_chat_limit"] == 1000


def test_products_need_the_shop_plan(dal, business):
    AdminLogic(dal).set_plan(business["id"], "start", trial_days=0)
    with pytest.raises(HTTPException) as err:
        business_routes.require_products(business["id"], dal)
    assert err.value.status_code == 403
    AdminLogic(dal).set_plan(business["id"], "shop")
    business_routes.require_products(business["id"], dal)  # no error


def test_social_plan_has_no_chat_button_on_a_site(dal, business):
    AdminLogic(dal).set_plan(business["id"], "social", trial_days=0)
    assert public_routes.get_business_card(business["slug"], dal)["site_chat"] is False
    AdminLogic(dal).set_plan(business["id"], "social", trial_days=14)
    assert public_routes.get_business_card(business["slug"], dal)["site_chat"] is True
