"""Request validation. Error strings are shown to visitors, so they are written for humans."""
import re
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-']+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9+()\-\s]{7,20}$")
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Event types = the original booking form's options + the services already listed on the site.
EVENT_TYPES = ["Wedding", "Destination Wedding", "Pre-Wedding", "Engagement", "Portrait", "Other",
               "Film Shoot", "Videography", "Corporate Photography", "Event Photography", "Commercial Photography"]
STYLES = ["Candid", "Fine Art", "Editorial", "Cinematic", "Traditional", "Intimate", "Not sure yet"]
LOCATION_TYPES = ["Ajmer", "Elsewhere in India", "Outside India", "Not decided"]
SOURCES = ["form", "planner", "assistant"]


def clean(v: str, maxlen: int) -> str:
    v = CTRL.sub("", (v or "")).strip()
    if len(v) > maxlen:
        raise ValueError(f"Please keep this under {maxlen} characters.")
    return v


class _Base(BaseModel):
    model_config = {"extra": "ignore"}
    website: str = ""  # honeypot: real visitors never see/fill this

    @field_validator("name", "email", mode="before", check_fields=False)
    @classmethod
    def _str(cls, v):
        return "" if v is None else str(v)


class ContactIn(_Base):
    name: str = ""
    email: str
    phone: str = ""
    message: str = ""

    @field_validator("name")
    @classmethod
    def v_name(cls, v):
        v = clean(v, 120)
        if not v:
            raise ValueError("Please enter your name.")
        return v

    @field_validator("email")
    @classmethod
    def v_email(cls, v):
        v = clean(v, 200)
        if not EMAIL_RE.match(v):
            raise ValueError("Please enter a valid email address.")
        return v.lower()

    @field_validator("phone")
    @classmethod
    def v_phone(cls, v):
        v = clean(v, 25)
        if v and not PHONE_RE.match(v):
            raise ValueError("Please enter a valid phone number.")
        return v

    @field_validator("message")
    @classmethod
    def v_msg(cls, v):
        return clean(v, 3000)


class NewsletterIn(_Base):
    email: str

    @field_validator("email")
    @classmethod
    def v_email(cls, v):
        v = clean(v, 200)
        if not EMAIL_RE.match(v):
            raise ValueError("Please enter a valid email address.")
        return v.lower()


class BookingIn(ContactIn):
    event_date: str = ""
    date_flexible: bool = False
    event_type: str = "Wedding"
    style: str = ""
    location: str = ""
    location_type: str = ""
    budget: str = ""
    package_id: Optional[int] = None
    source: str = "form"

    @field_validator("event_date")
    @classmethod
    def v_date(cls, v):
        v = clean(v, 10)
        if not v:
            return ""
        try:
            d = date.fromisoformat(v)
        except ValueError:
            raise ValueError("Please choose a valid date.")
        if d < date.today():
            raise ValueError("The event date can't be in the past.")
        if d.year > date.today().year + 5:
            raise ValueError("Please choose a date within the next five years.")
        return v

    @field_validator("event_type")
    @classmethod
    def v_type(cls, v):
        v = clean(v, 60) or "Wedding"
        if v not in EVENT_TYPES:
            raise ValueError("Please choose one of the listed event types.")
        return v

    @field_validator("style")
    @classmethod
    def v_style(cls, v):
        v = clean(v, 40)
        if v and v not in STYLES:
            raise ValueError("Please choose one of the listed styles.")
        return v

    @field_validator("location_type")
    @classmethod
    def v_loct(cls, v):
        v = clean(v, 40)
        if v and v not in LOCATION_TYPES:
            raise ValueError("Please choose one of the listed locations.")
        return v

    @field_validator("location")
    @classmethod
    def v_loc(cls, v):
        return clean(v, 160)

    @field_validator("budget")
    @classmethod
    def v_budget(cls, v):
        return clean(v, 60)

    @field_validator("source")
    @classmethod
    def v_source(cls, v):
        return v if v in SOURCES else "form"


class LoginIn(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=300)


class UnlockIn(BaseModel):
    password: str = Field(max_length=300)


class ChatMsg(BaseModel):
    role: str
    content: str = Field(max_length=2000)


class ChatIn(BaseModel):
    messages: list[ChatMsg] = Field(max_length=30)
    mode: str = "chat"
