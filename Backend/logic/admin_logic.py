from datetime import datetime, timedelta, timezone
from logic.usage_logic import UsageLogic
from utils.plans import PLANS, TRIAL_PLANS, plan_of
from utils.app_config import AppConfig

# Admins also own a business row (registration makes one), but they are not customers of Nova:
# their businesses are left out of the admin panel's lists, totals and charts.
CUSTOMER_BUSINESSES = (
    "(SELECT cb.id FROM businesses cb JOIN owners co ON co.id = cb.owner_id WHERE co.is_admin = 0)"
)

TRIAL_WARNING_DAYS = 3  # trials that end this soon are listed in the admin panel: time to call about paying

# What the activity chart can count per day: (table, date column, condition, business id column)
ACTIVITY_METRICS = {
    "messages": ("messages m JOIN conversations c ON c.id = m.conversation_id", "m.created_at", "m.role = 'user'",
                 "c.business_id"),
    "conversations": ("conversations c", "c.created_at", "1 = 1", "c.business_id"),
    "leads": ("leads c", "c.created_at", "1 = 1", "c.business_id"),
    "bookings": ("bookings c", "c.created_at", "1 = 1", "c.business_id"),
    "businesses": ("businesses c", "c.created_at", "1 = 1", "c.id"),
}


class AdminLogic:
    """The Nova platform admin: every business on the platform, not just one."""

    def __init__(self, dal):
        self.dal = dal

    def get_stats(self):
        """Totals of the platform's customer businesses, and how many of them came in the last 7 days."""
        mine = f"business_id IN {CUSTOMER_BUSINESSES}"
        stats = self.dal.get_scalar(
            "SELECT "
            f"(SELECT COUNT(*) FROM businesses WHERE id IN {CUSTOMER_BUSINESSES}) AS businesses, "
            f"(SELECT COUNT(*) FROM businesses WHERE id IN {CUSTOMER_BUSINESSES} AND is_active = 0) AS blocked, "
            f"(SELECT COUNT(*) FROM businesses WHERE id IN {CUSTOMER_BUSINESSES} "
            "  AND created_at >= NOW() - INTERVAL 7 DAY) AS businesses_7d, "
            f"(SELECT COUNT(*) FROM conversations WHERE {mine}) AS conversations, "
            f"(SELECT COUNT(*) FROM conversations WHERE {mine} AND created_at >= NOW() - INTERVAL 7 DAY) "
            "  AS conversations_7d, "
            "(SELECT COUNT(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            f"  WHERE m.role = 'user' AND c.{mine}) AS customer_messages, "
            "(SELECT COUNT(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            f"  WHERE m.role = 'user' AND c.{mine} AND m.created_at >= NOW() - INTERVAL 7 DAY) "
            "  AS customer_messages_7d, "
            f"(SELECT COUNT(*) FROM leads WHERE {mine}) AS leads, "
            f"(SELECT COUNT(*) FROM bookings WHERE {mine}) AS bookings, "
            f"(SELECT COUNT(*) FROM documents WHERE {mine}) AS documents"
        )

        stats["converted_chats"] = self.dal.get_scalar(
            "SELECT COUNT(DISTINCT c.id) AS total FROM conversations c "
            "JOIN leads l ON l.conversation_id = c.id AND l.business_id = c.business_id "
            f"WHERE c.business_id IN {CUSTOMER_BUSINESSES}"
        )["total"]
        # Only send provider names and error flags. Never expose credentials or raw errors.
        stats["connections"] = self.dal.get_table(
            "SELECT business_id, provider, last_error IS NOT NULL AS failed FROM integrations "
            f"WHERE {mine} UNION ALL "
            "SELECT business_id, channel, last_error IS NOT NULL FROM channels "
            f"WHERE {mine} ORDER BY failed DESC, provider"
        )
        return stats

    def get_businesses(self):
        """Every customer business (not the admins') with its owner, its plan and how much it uses the bot."""
        rows = self.dal.get_table(
            "SELECT b.id, b.name, b.slug, b.is_active, b.is_free, b.created_at, b.plan, b.trial_ends_at, "
            "b.monthly_chat_limit, "
            "o.email AS owner_email, o.is_admin, "
            "(SELECT COUNT(*) FROM conversations c WHERE c.business_id = b.id) AS conversations, "
            "(SELECT COUNT(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "  WHERE c.business_id = b.id AND m.role = 'user') AS customer_messages, "
            "(SELECT COUNT(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "  WHERE c.business_id = b.id AND m.role = 'user' "
            "  AND m.created_at >= UTC_TIMESTAMP() - INTERVAL 30 DAY) AS messages_30d, "
            "(SELECT MAX(m.created_at) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "  WHERE c.business_id = b.id) AS last_activity, "
            "(SELECT COUNT(*) FROM leads l WHERE l.business_id = b.id) AS leads, "
            "(SELECT COUNT(*) FROM bookings k WHERE k.business_id = b.id) AS bookings, "
            "(SELECT COUNT(*) FROM documents d WHERE d.business_id = b.id) AS documents "
            "FROM businesses b JOIN owners o ON o.id = b.owner_id WHERE o.is_admin = 0 "
            "ORDER BY b.created_at DESC"
        )
        for row in rows:
            features = plan_of(row)  # the plan, its price, and whether it is still a free trial
            row.update(plan=features["plan"], price=features["price"], trial=features["trial"],
                       trial_ends_at=features["trial_ends_at"])
            row.pop("monthly_chat_limit", None)
        return rows

    def get_billing(self, now=None):
        """What the plans bring in a month (₪ without VAT): active businesses past their free trial.
        Nova has no payments yet: this is what the businesses should pay, not what was paid.
        Also the trials that end within TRIAL_WARNING_DAYS days (soonest first): time to call about paying."""
        now = now or datetime.now(timezone.utc).replace(tzinfo=None)
        businesses = self.get_businesses()
        paying = [b for b in businesses if b["is_active"] and not b["trial"] and not b["is_free"]]
        ending = sorted(
            (b for b in businesses
             if b["is_active"] and b["trial"] and not b["is_free"]
             and b["trial_ends_at"] <= now + timedelta(days=TRIAL_WARNING_DAYS)),
            key=lambda b: b["trial_ends_at"],
        )
        return {
            "monthly": sum(b["price"] for b in paying),
            "paying": len(paying),
            "by_plan": {name: sum(1 for b in paying if b["plan"] == name) for name in PLANS},
            "trials": sum(1 for b in businesses if b["is_active"] and b["trial"]),
            "free": sum(1 for b in businesses if b["is_active"] and b["is_free"]),
            "trials_ending": [{k: b[k] for k in ("id", "name", "owner_email", "plan", "price", "trial_ends_at")}
                              for b in ending],
        }

    def get_business(self, business_id):
        return self.dal.get_scalar(
            "SELECT b.id, b.name, b.is_active, b.owner_id, o.is_admin FROM businesses b "
            "JOIN owners o ON o.id = b.owner_id WHERE b.id = %s",
            (business_id,),
        )

    def set_active(self, business_id, is_active):
        self.dal.execute("UPDATE businesses SET is_active = %s WHERE id = %s", (int(is_active), business_id))

    def delete_business(self, owner_id):
        """Deletes the owner; their business and all its data go with it (ON DELETE CASCADE)."""
        self.dal.execute("DELETE FROM owners WHERE id = %s", (owner_id,))

    # ---------- activity by day (charts) ----------

    def get_activity(self, days, business_id=None):
        """Per-day counts for the last `days` days (today included), zeros on quiet days:
        {"days": ["2026-12-01", ...], "messages": [3, 0, ...], "conversations": [...], ...}.
        With `business_id`, only that business (and no "businesses" series)."""
        # "Today" comes from MySQL, the same clock that wrote created_at
        today = self.dal.get_scalar("SELECT CURDATE() AS today")["today"]
        first = today - timedelta(days=days - 1)
        result = {"days": [(first + timedelta(days=i)).isoformat() for i in range(days)]}
        for metric, (source, column, condition, business_column) in ACTIVITY_METRICS.items():
            if business_id is not None and metric == "businesses":
                continue
            where = f"{condition} AND {column} >= %s"
            params = [first]
            if business_id is not None:
                where += f" AND {business_column} = %s"
                params.append(business_id)
            else:
                where += f" AND {business_column} IN {CUSTOMER_BUSINESSES}"
            rows = self.dal.get_table(
                f"SELECT DATE({column}) AS day, COUNT(*) AS n FROM {source} WHERE {where} GROUP BY day",
                tuple(params),
            )
            counts = {r["day"].isoformat(): r["n"] for r in rows}
            result[metric] = [counts.get(d, 0) for d in result["days"]]
        return result

    # ---------- one business, in detail ----------

    def get_business_details(self, business_id):
        business = self.dal.get_scalar(
            "SELECT b.id, b.name, b.slug, b.description, b.services, b.working_hours, b.tone, b.greeting, "
            "b.timezone, b.bot_name, b.brand_color, b.widget_language, b.is_active, b.monthly_chat_limit, b.plan, b.trial_ends_at, b.is_free, b.created_at, "
            "o.email AS owner_email, o.is_admin "
            "FROM businesses b JOIN owners o ON o.id = b.owner_id WHERE b.id = %s",
            (business_id,),
        )
        if not business:
            return None
        business["usage"] = UsageLogic(self.dal).usage(business)
        business["features"] = plan_of(business)
        business["default_chat_limit"] = PLANS[business["features"]["plan"]]["chats"]  # what "no own limit" means
        business["documents"] = self.dal.get_table(
            "SELECT id, filename, chunk_count, created_at FROM documents WHERE business_id = %s ORDER BY created_at DESC",
            (business_id,),
        )
        business["conversations"] = self.dal.get_table(
            "SELECT c.id, c.title, c.created_at, COUNT(m.id) AS message_count, MAX(m.created_at) AS last_message_at "
            "FROM conversations c LEFT JOIN messages m ON m.conversation_id = c.id "
            "WHERE c.business_id = %s GROUP BY c.id "
            "ORDER BY COALESCE(MAX(m.created_at), c.created_at) DESC LIMIT 20",
            (business_id,),
        )
        business["totals"] = self.dal.get_scalar(
            "SELECT "
            "(SELECT COUNT(*) FROM conversations WHERE business_id = %s) AS conversations, "
            "(SELECT COUNT(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "  WHERE c.business_id = %s AND m.role = 'user') AS customer_messages, "
            "(SELECT COUNT(*) FROM leads WHERE business_id = %s) AS leads, "
            "(SELECT COUNT(*) FROM bookings WHERE business_id = %s) AS bookings",
            (business_id,) * 4,
        )
        return business

    def set_chat_limit(self, business_id, limit):
        """New customer chats per month for this business; None = the server's default (MONTHLY_CHAT_LIMIT).
        A raised limit lets the owner be warned and emailed again this month."""
        self.dal.execute(
            "UPDATE businesses SET monthly_chat_limit = %s, limit_notified_month = NULL, limit_warned_month = NULL "
            "WHERE id = %s",
            (limit, business_id),
        )

    def set_plan(self, business_id, plan, trial_days=None):
        """Changes the business's plan. trial_days: None = leave the trial as it is, 0 = end it now,
        N = a free trial of N days from now (social and start only: business and shop have no trial).
        The warnings about the limit may come again this month."""
        if plan not in TRIAL_PLANS:
            trial_days = 0
        if trial_days is None:
            self.dal.execute(
                "UPDATE businesses SET plan = %s, limit_notified_month = NULL, limit_warned_month = NULL WHERE id = %s",
                (plan, business_id))
        else:
            self.dal.execute(
                "UPDATE businesses SET plan = %s, limit_notified_month = NULL, limit_warned_month = NULL, "
                "trial_ends_at = IF(%s = 0, NULL, UTC_TIMESTAMP() + INTERVAL %s DAY) WHERE id = %s",
                (plan, trial_days, trial_days, business_id))

    def set_free(self, business_id, is_free):
        """A business that does not pay keeps its plan; it is only left out of the money a month."""
        self.dal.execute("UPDATE businesses SET is_free = %s WHERE id = %s", (bool(is_free), business_id))

    def get_conversation_messages(self, business_id, conversation_id):
        """Messages of one conversation, or None if it is not this business's."""
        if not self.dal.get_scalar(
            "SELECT id FROM conversations WHERE id = %s AND business_id = %s", (conversation_id, business_id)
        ):
            return None
        return self.dal.get_table(
            "SELECT id, role, content, created_at FROM messages WHERE conversation_id = %s ORDER BY id",
            (conversation_id,),
        )
