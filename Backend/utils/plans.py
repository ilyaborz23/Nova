from datetime import datetime, timezone

# Nova's plans (ILS a month, without VAT). They differ only in the chat on the website, the monthly chats and the products:
# WhatsApp / Instagram / Messenger, answers, leads, bookings, Google Calendar and the webhook are in every plan.
PLANS = {
    "social":   {"price": 199, "chats": 300,  "site_chat": False, "products": False},
    "start":    {"price": 249, "chats": 300,  "site_chat": True,  "products": False},
    "business": {"price": 449, "chats": 1000, "site_chat": True,  "products": False},
    "shop":     {"price": 749, "chats": 3000, "site_chat": True,  "products": True},
}
DEFAULT_PLAN = "start"
TRIAL_DAYS = 14
TRIAL_PLANS = ("social", "start")  # the only plans with a free trial; business and shop are paid from the start


def in_trial(business, now=None):
    """True while the business's free trial runs (trial_ends_at is in UTC)."""
    ends = business.get("trial_ends_at")
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    return bool(ends) and now < ends


def plan_of(business, now=None):
    """What the business may use now:
    {"plan", "price", "chats", "site_chat", "products", "trial": bool, "trial_ends_at"}.
    `chats` is the admin's own limit for this business when set, else the plan's."""
    name = business.get("plan") if business.get("plan") in PLANS else DEFAULT_PLAN
    trial = name in TRIAL_PLANS and in_trial(business, now)  # the trial is the plan itself, free for 14 days
    features = PLANS[name]
    return {
        "plan": name,
        "price": PLANS[name]["price"],
        "chats": business.get("monthly_chat_limit") or PLANS[name]["chats"],
        "site_chat": features["site_chat"],
        "products": features["products"],
        "trial": trial,
        "trial_ends_at": business.get("trial_ends_at") if trial else None,
    }
