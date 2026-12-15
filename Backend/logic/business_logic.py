import json
import secrets
from mysql.connector import IntegrityError
from utils.auth import check_password, hash_password
from utils.plans import DEFAULT_PLAN, TRIAL_DAYS, TRIAL_PLANS, plan_of
from utils.text_tools import make_slug

BUSINESS_FIELDS = (
    "id, slug, name, description, services, working_hours, opening_hours, bookings_enabled, shop_url, shop_platform, currency, display_currency, tone, greeting, timezone, "
    "bot_name, tagline, quick_replies, cta_label, cta_url, brand_color, widget_theme, widget_language, avatar_version, (avatar IS NOT NULL) AS has_avatar, is_active, plan, trial_ends_at, "
    "monthly_chat_limit, limit_notified_month, limit_warned_month, "
    "notify_email, notify_whatsapp, notify_language, notify_leads, notify_bookings, notify_handoff, "
    "(SELECT o.is_admin FROM owners o WHERE o.id = businesses.owner_id) AS is_admin, created_at"
)

# The only columns update_business may write. Column names go into the SQL text itself (a %s cannot hold a name),
# so they must never come from a request. Not here: plan, is_active, is_free, owner_id.
UPDATABLE_COLUMNS = frozenset((
    "name", "slug", "description", "services", "working_hours", "opening_hours", "bookings_enabled", "currency",
    "display_currency", "tone", "greeting", "timezone", "bot_name", "tagline", "quick_replies", "cta_label",
    "cta_url", "brand_color", "widget_theme", "widget_language", "notify_email", "notify_whatsapp",
    "notify_language", "notify_leads", "notify_bookings", "notify_handoff",
))


DEFAULT_THEME = {"chat_bg": "#f6f6fb", "bubble": "#ffffff", "radius": "round", "position": "right",
                 "teaser": True, "teaser_text": ""}


def _parsed(business):
    """quick_replies and widget_theme are stored as JSON text: the API gives a list and an object."""
    if business:
        try:
            business["quick_replies"] = json.loads(business["quick_replies"] or "[]")
        except ValueError:
            business["quick_replies"] = []
        try:
            business["widget_theme"] = {**DEFAULT_THEME, **json.loads(business["widget_theme"] or "{}")}
        except ValueError:
            business["widget_theme"] = dict(DEFAULT_THEME)
        if "plan" in business:
            # What the plan (or the free trial) allows now: chats a month, the chat on a site, products
            business["features"] = plan_of(business)
        if "opening_hours" in business:
            try:
                business["opening_hours"] = json.loads(business["opening_hours"]) if business["opening_hours"] else None
            except ValueError:
                business["opening_hours"] = None
    return business


class EmailTakenError(Exception):
    pass


class SlugTakenError(Exception):
    pass


class BlockedError(Exception):
    pass


class BusinessLogic:
    """Owners (login) and their businesses."""

    def __init__(self, dal):
        self.dal = dal

    def register(self, email, password, business_name, plan=DEFAULT_PLAN):
        """Creates the owner and their business (on `plan`: social / start get 14 free days).
        Returns (owner id, business)."""
        plan = plan if plan in TRIAL_PLANS else DEFAULT_PLAN  # business and shop are switched on by Nova
        try:
            owner_id = self.dal.execute(
                "INSERT INTO owners (email, password_hash) VALUES (%s, %s)",
                (email.lower(), hash_password(password)),
            )
        except IntegrityError:
            raise EmailTakenError()
        business_id = self.dal.execute(
            # Notifications go to the login email until the owner changes it in Settings
            "INSERT INTO businesses (owner_id, slug, name, notify_email, notify_language, plan, trial_ends_at) "
            f"VALUES (%s, %s, %s, %s, 'he', %s, UTC_TIMESTAMP() + INTERVAL {TRIAL_DAYS} DAY)",
            (owner_id, self._free_slug(business_name), business_name, email.lower(), plan),
        )
        return owner_id, self.get_business(business_id)

    def login(self, email, password):
        """(owner_id, business) if the email and password are right, else None.
        Raises BlockedError if a Nova admin blocked the business."""
        owner = self.dal.get_scalar(
            "SELECT o.id, o.password_hash, b.id AS business_id, b.is_active FROM owners o "
            "JOIN businesses b ON b.owner_id = o.id WHERE o.email = %s",
            (email.lower(),),
        )
        if not owner or not check_password(password, owner["password_hash"]):
            return None
        if not owner["is_active"]:
            raise BlockedError()
        return owner["id"], self.get_business(owner["business_id"])

    def get_business(self, business_id):
        return _parsed(self.dal.get_scalar(f"SELECT {BUSINESS_FIELDS} FROM businesses WHERE id = %s", (business_id,)))

    def get_by_slug(self, slug):
        return _parsed(self.dal.get_scalar(f"SELECT {BUSINESS_FIELDS} FROM businesses WHERE slug = %s", (slug,)))

    def update_business(self, business_id, fields):
        """Saves the settings the owner changed. Raises ValueError for a column outside UPDATABLE_COLUMNS."""
        unknown = set(fields) - UPDATABLE_COLUMNS
        if unknown:
            raise ValueError(f"Not a business setting: {', '.join(sorted(unknown))}")
        if "slug" in fields and self._slug_owner(fields["slug"]) not in (None, business_id):
            raise SlugTakenError()
        if "quick_replies" in fields:
            fields = {**fields, "quick_replies": json.dumps(fields["quick_replies"], ensure_ascii=False)}
        if "widget_theme" in fields:
            fields = {**fields, "widget_theme": json.dumps(fields["widget_theme"])}
        if "opening_hours" in fields:
            fields = {**fields, "opening_hours": json.dumps(fields["opening_hours"])}
        if fields:
            columns = ", ".join(f"{name} = %s" for name in fields)
            self.dal.execute(
                f"UPDATE businesses SET {columns} WHERE id = %s", (*fields.values(), business_id)
            )
        return self.get_business(business_id)

    # ---------- widget icon ----------

    def set_avatar(self, business_id, data, content_type):
        self.dal.execute(
            "UPDATE businesses SET avatar = %s, avatar_type = %s, avatar_version = avatar_version + 1 WHERE id = %s",
            (data, content_type, business_id),
        )
        return self.get_business(business_id)

    def delete_avatar(self, business_id):
        self.dal.execute(
            "UPDATE businesses SET avatar = NULL, avatar_type = NULL, avatar_version = avatar_version + 1 WHERE id = %s",
            (business_id,),
        )
        return self.get_business(business_id)

    def get_avatar(self, slug):
        """(bytes, content type) of the business's icon, or None."""
        row = self.dal.get_scalar("SELECT avatar, avatar_type FROM businesses WHERE slug = %s", (slug,))
        return (row["avatar"], row["avatar_type"]) if row and row["avatar"] else None

    def _slug_owner(self, slug):
        row = self.dal.get_scalar("SELECT id FROM businesses WHERE slug = %s", (slug,))
        return row["id"] if row else None

    def _free_slug(self, name):
        base = make_slug(name) or "business"
        slug = base
        while self._slug_owner(slug) is not None:
            slug = f"{base}-{secrets.token_hex(3)}"
        return slug
