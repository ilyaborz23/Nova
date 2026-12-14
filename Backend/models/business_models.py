import re
from typing import Literal, Optional
from zoneinfo import available_timezones
from pydantic import BaseModel, Field, field_validator

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterModel(BaseModel):
    """Body of POST /api/auth/register"""
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=8, max_length=72)  # bcrypt uses the first 72 bytes
    business_name: str = Field(min_length=2, max_length=100)
    # The plan picked on the pricing section: social or start (14 days free); anything else = start
    plan: Optional[str] = Field(default=None, max_length=20)


class LoginModel(BaseModel):
    """Body of POST /api/auth/login"""
    email: str = Field(max_length=255)
    password: str = Field(max_length=72)


def safe_link(value):
    """A link in the chat: https:// or a path of the Nova site (/register), never javascript: or another scheme.
    Empty = no link (None)."""
    value = (value or "").strip()
    if not value:
        return None
    # A path must not start with // or /\ : browsers read those as another site
    if not (re.fullmatch(r"https://\S+", value) or re.fullmatch(r"/(?![/\\])\S*", value)):
        raise ValueError("A button link must start with https://")
    return value


class QuickReplyModel(BaseModel):
    """A button on the chat's welcome screen: sends `label` to the bot, or opens `url`."""
    label: str = Field(min_length=1, max_length=60)
    url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("label")
    @classmethod
    def clean_label(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("A button needs a text")
        return value

    @field_validator("url")
    @classmethod
    def safe_url(cls, value):
        return safe_link(value)


HEX_COLOR = r"^#[0-9a-fA-F]{6}$"


class WidgetThemeModel(BaseModel):
    """The chat's look beyond the main color. Text colors are picked from these, so they always read well."""
    chat_bg: str = Field(default="#f6f6fb", pattern=HEX_COLOR)   # behind the messages
    bubble: str = Field(default="#ffffff", pattern=HEX_COLOR)    # the assistant's messages and the input
    radius: Literal["round", "medium", "square"] = "round"
    position: Literal["right", "left"] = "right"                # the chat button's corner on the site
    # A greeting bubble that pops up next to the closed chat button (empty text = the bot's greeting)
    teaser: bool = True
    teaser_text: str = Field(default="", max_length=160)

    @field_validator("teaser_text")
    @classmethod
    def clean_teaser(cls, value):
        return " ".join(value.split())


WEEKDAYS = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class OpeningHoursModel(BaseModel):
    """Booking hours by weekday: {"sun": ["09:00", "18:00"], ..., "sat": None} (None = closed).
    When `enabled`, the bot books only inside them."""
    enabled: bool = False
    days: dict[Literal["sun", "mon", "tue", "wed", "thu", "fri", "sat"], Optional[list[str]]] = {}

    @field_validator("days")
    @classmethod
    def valid_days(cls, days):
        clean = {}
        for day in WEEKDAYS:
            hours = days.get(day)
            if hours is None:
                clean[day] = None
                continue
            if len(hours) != 2 or not all(TIME.match(h) for h in hours):
                raise ValueError("Hours must look like 09:00")
            if hours[0] >= hours[1]:
                raise ValueError("The closing time must be after the opening time")
            clean[day] = hours
        return clean


class BusinessUpdateModel(BaseModel):
    """Body of PUT /api/business. Only the fields sent are changed."""
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    slug: Optional[str] = Field(default=None, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", min_length=3, max_length=60)
    description: Optional[str] = Field(default=None, max_length=5000)
    services: Optional[str] = Field(default=None, max_length=5000)
    working_hours: Optional[str] = Field(default=None, max_length=255)
    opening_hours: Optional[OpeningHoursModel] = None
    bookings_enabled: Optional[bool] = None
    currency: Optional[Literal["ILS", "USD", "EUR", "GBP"]] = None
    # The chat shows prices converted into it; "" = as in the store
    display_currency: Optional[Literal["", "ILS", "USD", "EUR", "GBP"]] = None
    tone: Optional[str] = Field(default=None, max_length=255)
    greeting: Optional[str] = Field(default=None, max_length=255)
    timezone: Optional[str] = Field(default=None, max_length=64)
    bot_name: Optional[str] = Field(default=None, max_length=50)
    tagline: Optional[str] = Field(default=None, max_length=100)
    quick_replies: Optional[list[QuickReplyModel]] = Field(default=None, max_length=3)
    # The main button above the message box. Empty strings remove it.
    cta_label: Optional[str] = Field(default=None, max_length=60)
    cta_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("cta_url")
    @classmethod
    def safe_cta_url(cls, value):
        return value if value is None else (safe_link(value) or "")
    brand_color: Optional[str] = Field(default=None, pattern=HEX_COLOR)
    widget_theme: Optional[WidgetThemeModel] = None
    widget_language: Optional[Literal["en", "he", "ru"]] = None

    # Owner notifications. An empty email / WhatsApp number turns that channel off.
    notify_email: Optional[str] = Field(default=None, max_length=255)
    notify_whatsapp: Optional[str] = Field(default=None, max_length=30)
    notify_language: Optional[Literal["en", "he", "ru"]] = None
    notify_leads: Optional[bool] = None
    notify_bookings: Optional[bool] = None
    notify_handoff: Optional[bool] = None

    @field_validator("notify_email")
    @classmethod
    def valid_email(cls, value):
        if value and not re.match(EMAIL_PATTERN, value.strip()):
            raise ValueError("Enter a valid email, or leave it empty")
        return value.strip().lower() if value else value

    @field_validator("notify_whatsapp")
    @classmethod
    def international_phone(cls, value):
        """'+972 52-123-4567' -> '972521234567' (the format WhatsApp needs). Empty = off."""
        if not value or not value.strip():
            return value
        text = value.strip()
        digits = re.sub(r"\D", "", text)
        if text.startswith("00"):
            digits = digits[2:]
        elif not text.startswith("+"):
            raise ValueError("Write the number with the country code, e.g. +972 52 123 4567")
        if not 8 <= len(digits) <= 15:
            raise ValueError("Write the number with the country code, e.g. +972 52 123 4567")
        return digits

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value):
        if value is not None and value not in available_timezones():
            raise ValueError("Unknown time zone, e.g. Asia/Jerusalem or Europe/Berlin")
        return value


class BookingStatusModel(BaseModel):
    """Body of PATCH /api/business/bookings/{id}"""
    status: Literal["new", "confirmed", "cancelled"]
