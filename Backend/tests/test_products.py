import pytest
from datetime import datetime
from logic.business_logic import BusinessLogic
from logic.chat_logic import ChatLogic
from logic.product_logic import ProductLogic, clean_product, parse_csv
from routes import public_routes
from services.assistant_service import AssistantService
from services.store_service import shopify_product, woocommerce_product

CSV = (
    "id,title,price,old_price,category,description,url,cart_url,images,in_stock\n"
    "J1,Down jacket,959.90,1599.90,Jackets,Warm down jacket for strong cold,https://s.example/p/j1,"
    "https://s.example/cart/add?id=1,https://s.example/1.jpg | javascript:alert(1),yes\n"
    "J2,Rain jacket,399,,Jackets,Light rain shell,https://s.example/p/j2,,https://s.example/2.jpg,yes\n"
    "B1,Hiking boots,650,,Shoes,Waterproof boots,https://s.example/p/b1,,,no\n"
).encode()


@pytest.fixture(autouse=True)
def shop_plan(dal, business):
    """Products in the chat come with the shop plan."""
    dal.execute("UPDATE businesses SET plan = 'shop' WHERE id = %s", (business["id"],))
    business.update(BusinessLogic(dal).get_business(business["id"]))


def load(dal, business):
    ProductLogic(dal).replace(business["id"], parse_csv(CSV), "csv")
    return {p["title"]: p for p in ProductLogic(dal).list(business["id"])["items"]}


def test_csv_import_keeps_only_safe_links(dal, business):
    products = load(dal, business)
    jacket = products["Down jacket"]
    assert jacket["price"] == 959.9 and jacket["compare_price"] == 1599.9
    assert jacket["images"] == ["https://s.example/1.jpg"]           # javascript: dropped
    assert jacket["cart_url"] == "https://s.example/cart/add?id=1"
    assert products["Hiking boots"]["in_stock"] is False


def test_import_again_updates_and_removes(dal, business):
    load(dal, business)
    smaller = CSV.replace(b"959.90", b"899.00").split(b"\n")
    ProductLogic(dal).replace(business["id"], parse_csv(b"\n".join(smaller[:2]) + b"\n"), "csv")
    items = ProductLogic(dal).list(business["id"])["items"]
    assert [(p["title"], p["price"]) for p in items] == [("Down jacket", 899.0)]


def test_search_by_words_without_embeddings(dal, business):
    load(dal, business)
    found = ProductLogic(dal).search(business["id"], "warm jacket")
    assert found[0]["title"] == "Down jacket"
    assert found[-1]["title"] == "Hiking boots"                     # sold out: last
    assert [p["title"] for p in ProductLogic(dal).search(business["id"], "jacket", max_price=500)][0] == "Rain jacket"


def test_store_catalogs_are_read():
    shop = shopify_product("https://shop.example", {
        "id": 7, "title": "Puffer", "handle": "puffer", "body_html": "<p>Warm &amp; light</p>", "product_type": "Jackets",
        "images": [{"src": "https://cdn.example/a.jpg"}],
        "variants": [{"id": 11, "title": "S", "price": "959.94", "compare_at_price": "1599.90", "available": True},
                     {"id": 12, "title": "M", "price": "959.94", "compare_at_price": None, "available": False}],
    })
    product = clean_product(shop)
    assert product["url"] == "https://shop.example/products/puffer"
    assert product["description"] == "Warm & light"
    assert [v["title"] for v in product["variants"]] == ["S", "M"] and product["in_stock"]
    woo = clean_product(woocommerce_product({
        "id": 33, "name": "Mug", "type": "simple", "permalink": "https://w.example/mug", "on_sale": True,
        "prices": {"price": "4990", "regular_price": "5990", "currency_minor_unit": 2},
        "images": [{"src": "https://w.example/mug.jpg"}], "is_in_stock": True, "categories": [{"name": "Kitchen"}],
    }))
    assert (float(woo["price"]), float(woo["compare_price"]), woo["variants"][0]["id"]) == (49.9, 59.9, "33")


def tools_for(dal, business, chat, notifier, cards):
    business = BusinessLogic(dal).get_business(business["id"])
    service = AssistantService(dal, llm=object(), notifier=notifier)
    return {n: fn for n, (_, fn) in service._tools(business, chat, datetime.now(), cards, has_products=True).items()}


def test_show_products_only_from_this_business(dal, business, chat, notifier):
    products = load(dal, business)
    cards = []
    t = tools_for(dal, business, chat, notifier, cards)
    other = products["Rain jacket"]["id"]
    result = t["show_products"](product_ids=[products["Down jacket"]["id"], other, 999999999],
                                recommended_id=other, reason="Light and cheap")
    assert result == {"ok": True, "shown": 2}
    card = cards[0]
    assert [p["title"] for p in card["items"]] == ["Rain jacket", "Down jacket"]   # the pick first
    assert card["recommended"] == other and card["reason"] == "Light and cheap"


def test_choices_and_history(dal, business, chat, notifier):
    load(dal, business)
    cards = []
    t = tools_for(dal, business, chat, notifier, cards)
    assert t["offer_choices"](question="For whom?", options=[{"label": "Men"}, {"label": "Women"}])["ok"]
    ChatLogic(dal).add_message(chat, "user", "I need a jacket")
    ChatLogic(dal).add_message(chat, "assistant", "", cards)
    history = ChatLogic(dal).get_history(chat)
    assert "[Asked with answer buttons: For whom? - Men | Women]" in history[-1]["content"]


def test_bookings_off_removes_booking_tools(dal, business, chat, notifier):
    BusinessLogic(dal).update_business(business["id"], {"bookings_enabled": False})
    names = set(tools_for(dal, business, chat, notifier, []))
    assert "book_appointment" not in names and "show_products" in names


def test_public_card_and_similar(dal, business):
    products = load(dal, business)
    dal.execute("UPDATE businesses SET shop_url = 'https://s.example', shop_platform = 'woocommerce' WHERE id = %s",
                (business["id"],))
    card = public_routes.get_business_card(business["slug"], dal)
    assert card["shop"] == {"platform": "woocommerce", "url": "https://s.example"}
    similar = public_routes.similar_products(business["slug"], products["Down jacket"]["id"], dal)
    assert similar["items"][0]["title"] == "Rain jacket"           # same category, in stock


def test_question_repeated_as_text_is_dropped(dal, business, chat, notifier, monkeypatch):
    load(dal, business)

    class RepeatingLLM:
        def get_reply(self, history, prompt, tools):
            tools["offer_choices"][1](question="For whom?", options=["Men", "Women"])
            return "For whom? "
    monkeypatch.setattr("logic.knowledge_logic.KnowledgeLogic.search", lambda *a, **k: [])
    business = BusinessLogic(dal).get_business(business["id"])
    reply, cards = AssistantService(dal, llm=RepeatingLLM(), notifier=notifier).answer(
        business, chat, [{"role": "user", "content": "I need a jacket"}])
    assert reply == "" and cards[0]["type"] == "choices"
