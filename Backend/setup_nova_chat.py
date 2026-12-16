"""Turns a registered owner's business into "Nova": the assistant on Nova's own home page.

    python setup_nova_chat.py owner@example.com

Register a separate owner account for it first (at /register; not a Nova admin account, because admins
don't get the business dashboard). The script sets the name, texts, quick-reply buttons and the chat
address "nova", the Nova logo as the chat icon (examples/nova/nova-avatar.png), and uploads
examples/nova/nova-knowledge.md to its knowledge base.
Leads from Nova's site then arrive at that account (dashboard + its notification email).
After editing the knowledge file, replace only that document (the name, texts and look stay as they are):

    python setup_nova_chat.py --knowledge

Then set VITE_NOVA_CHAT_SLUG=<the printed address> in Frontend/.env and restart the frontend.
"""
import sys
from pathlib import Path
from logic.business_logic import BusinessLogic, SlugTakenError
from logic.knowledge_logic import KnowledgeLogic
from utils.dal import DAL

KNOWLEDGE_FILE = Path(__file__).parent / "examples" / "nova" / "nova-knowledge.md"
DOCUMENT_NAME = "Nova - about.md"
AVATAR_FILE = Path(__file__).parent / "examples" / "nova" / "nova-avatar.png"

SETTINGS = {
    "name": "Nova",
    "bot_name": "Nova",
    "tagline": "פשוט. חכם. זמין 24/7.",
    "greeting": "שלום! אני Nova 👋 אני עוזר AI שעונה ללקוחות של העסק שלכם באתר, קובע תורים ואוסף לידים. איך אפשר לעזור?",
    "widget_language": "he",
    "tone": "Friendly, short, in the visitor's language. Prices: 2-3 lines, Hebrew plan names, end with "
            "'המחירים לפני מע״מ.' and buttons to pick a plan. Sign-up link: [נסו עכשיו](/register).",
    "description": "Nova is an AI assistant for small businesses' websites: it answers customers, books "
                   "appointments and collects leads. Sign-up and building an assistant from the business's "
                   "website takes about a minute at /register.",
    "quick_replies": [
        {"label": "בנו לי עוזר מהאתר שלי", "url": "/register"},
        {"label": "כמה זה עולה?", "url": None},
        {"label": "יש לי שאלה אחרת", "url": None},
    ],
    # The main button, always above the message box
    "cta_label": "נסו בחינם",
    "cta_url": "/register",
    # The greeting next to the closed chat button
    "widget_theme": {"chat_bg": "#f6f6fb", "bubble": "#ffffff", "radius": "round", "position": "right",
                     "teaser": True, "teaser_text": "היי! 👋 רוצים עוזר AI שעונה ללקוחות שלכם 24/7?"},
}


def replace_knowledge(dal, business_id):
    knowledge = KnowledgeLogic(dal)
    old = dal.get_table("SELECT id FROM documents WHERE business_id = %s AND filename = %s",
                        (business_id, DOCUMENT_NAME))
    knowledge.add_document(business_id, DOCUMENT_NAME, KNOWLEDGE_FILE.read_bytes())
    for row in old:
        knowledge.delete_document(business_id, row["id"])
    return len(old)


def only_knowledge():
    dal = DAL()
    try:
        business = BusinessLogic(dal).get_by_slug("nova")
        if not business:
            sys.exit('There is no business with the address "nova".')
        replaced = replace_knowledge(dal, business["id"])
        print(f"Done. {DOCUMENT_NAME} is uploaded, old copies removed: {replaced}.")
    finally:
        dal.close()


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    if sys.argv[1] == "--knowledge":
        only_knowledge()
        return
    email = sys.argv[1].lower()
    dal = DAL()
    try:
        owner = dal.get_scalar(
            "SELECT o.is_admin, b.id AS business_id FROM owners o JOIN businesses b ON b.owner_id = o.id "
            "WHERE o.email = %s", (email,))
        if not owner:
            sys.exit(f"No owner with the email {email}. Register first at /register.")
        if owner["is_admin"]:
            print("Note: this is a Nova admin account, which has no business dashboard. "
                  "Leads will still be saved and emailed.")
        business_id = owner["business_id"]
        logic = BusinessLogic(dal)

        try:
            business = logic.update_business(business_id, {**SETTINGS, "slug": "nova"})
        except SlugTakenError:
            business = logic.update_business(business_id, SETTINGS)
            print(f'The address "nova" is taken; keeping "{business["slug"]}".')

        logic.set_avatar(business_id, AVATAR_FILE.read_bytes(), "image/png")

        replace_knowledge(dal, business_id)

        print(f'Done. The Nova chat: /chat/{business["slug"]}')
        print(f'Now set in Frontend/.env:  VITE_NOVA_CHAT_SLUG={business["slug"]}   and restart the frontend.')
    finally:
        dal.close()


if __name__ == "__main__":
    main()
