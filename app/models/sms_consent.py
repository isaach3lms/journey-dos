"""Proof that one person agreed to receive texts from one church.

**Why this table exists at all.** Twilio rejected Journey's campaign
registration twice. The second rejection, 2026-12-09, said two things: the
opt-in URL pointed at the privacy policy rather than at a form, and consent
for marketing messages cannot be bundled with a privacy policy or terms of
service. A carrier audit asks a church to produce, for a specific number, the
moment that number's owner agreed and the exact words they were shown. A
boolean column on `person` cannot answer that, so this is a row per act of
consent rather than a flag.

**What a carrier asks for, and where it lives here.**

- Which number agreed: `phone_e164`.
- When: `consented_at`.
- Where from: `source`, plus `ip` and `user_agent`.
- What they were shown: `disclosure_version` and `disclosure_text`. The text
  is copied in full rather than referenced, because the wording on the page
  will change and an audit asks what *that* person saw, not what the page
  says today.
- What they agreed to: `program`. Consent for service reminders is not
  consent for a fundraising push, and the record has to name the program or
  it proves nothing about the message that was sent.

**Nothing here is ever deleted.** Withdrawing consent sets `revoked_at` and
`revoke_reason`. A deleted row would destroy the only evidence that the
church was allowed to text that number for the period it did, and a revoked
row is what proves a STOP was honoured. Same reasoning as
`app/models/support.py`: the record of what happened is the point.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TenantScoped, TimestampMixin, UTCDateTime, utcnow

# The programs a church can hold consent for. Separate because Twilio scopes
# consent to the subject matter described at opt-in: a number that agreed to
# service reminders has not agreed to a giving campaign, and sending one
# against the other consent is the violation that gets a number blocked.
#
# Journey registered a single program, because its privacy policy describes
# one: reminders, ministry updates, groups and serving, visit follow-up. The
# list exists so a second program is a row rather than a migration, and so a
# future split does not silently reuse the first program's consent.
PROGRAM_CHURCH = "church_updates"

PROGRAMS = (PROGRAM_CHURCH,)

PROGRAM_LABELS = {
    PROGRAM_CHURCH: "Church updates",
}

# Where the agreement happened. Every one of these has to be a place a human
# took a deliberate action, which is why there is no "import" and no "staff
# entered it". A number typed in by the office is not express written consent
# and must never be able to look like one in this table.
SOURCE_WEB_FORM = "web_form"
SOURCE_KEYWORD = "keyword"

SOURCES = (SOURCE_WEB_FORM, SOURCE_KEYWORD)

SOURCE_LABELS = {
    SOURCE_WEB_FORM: "Opt-in form",
    SOURCE_KEYWORD: "Texted a keyword",
}

# Bumped whenever the words on the opt-in page change in a way that alters
# what somebody is agreeing to. Kept beside the copy it describes, in
# `app/content.py`, and written onto every row so an audit can tell two
# wordings apart.
DISCLOSURE_VERSION = "2026-12-09.1"

# What a reply has to say to count as opting out. Carrier-mandated: all of
# these must work, not just STOP.
STOP_WORDS = frozenset(
    {"STOP", "STOPALL", "UNSUBSCRIBE", "OPTOUT", "OPT-OUT", "CANCEL", "END",
     "QUIT", "REVOKE"}
)

HELP_WORDS = frozenset({"HELP", "INFO"})

REVOKE_REPLY = "reply"
REVOKE_STAFF = "staff"
REVOKE_PERSON = "person"


def to_e164(raw: str | None) -> str:
    """A US ten-digit number as +1XXXXXXXXXX, or "" if it is not one.

    Deliberately strict and deliberately US-only. Journey sends to US numbers
    only, which is also what lets its disclosure say "Message and data rates
    may apply" without the word "Standard". A number this cannot read is
    refused at the form rather than stored in a shape Twilio will reject
    later, because a consent row for an unsendable number is worse than no
    row: it looks like permission the church does not have.
    """
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return ""
    # Neither an area code nor an exchange can start with 0 or 1 in the North
    # American plan, so these are typos rather than numbers.
    if digits[0] in "01" or digits[3] in "01":
        return ""
    return f"+1{digits}"


class SmsConsent(TenantScoped, TimestampMixin, db.Model):
    __tablename__ = "sms_consent"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Nullable on purpose. Somebody can agree to texts before they have a
    # roster record, and refusing consent until a person row exists would
    # mean either turning them away or creating a half-record on a public
    # form. Linked later by the same phone matching the rest of the app uses.
    person_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("person.id", ondelete="SET NULL"), index=True
    )
    person = relationship("Person")

    # E.164, because this is the value that goes to Twilio. The ten-digit
    # form used for matching elsewhere is derived rather than stored, so the
    # two can never disagree.
    phone_e164: Mapped[str] = mapped_column(String(16), nullable=False)

    program: Mapped[str] = mapped_column(
        String(40), nullable=False, default=PROGRAM_CHURCH
    )

    # What they typed, kept so staff can tell two people apart and so a
    # carrier audit has a name against the number.
    first_name: Mapped[Optional[str]] = mapped_column(String(80))
    last_name: Mapped[Optional[str]] = mapped_column(String(80))
    email: Mapped[Optional[str]] = mapped_column(String(255))

    consented_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow
    )
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default=SOURCE_WEB_FORM
    )

    # The evidence. An audit asks for these three together.
    ip: Mapped[Optional[str]] = mapped_column(String(45))
    user_agent: Mapped[Optional[str]] = mapped_column(String(255))
    disclosure_version: Mapped[str] = mapped_column(String(20), nullable=False)
    disclosure_text: Mapped[str] = mapped_column(Text, nullable=False)

    revoked_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)
    revoke_reason: Mapped[Optional[str]] = mapped_column(String(20))

    __table_args__ = (
        # Not unique on (church_id, phone_e164). A number that opted out and
        # opted back in has two true rows, and collapsing them would lose the
        # fact that a STOP was honoured in between. Uniqueness is enforced by
        # the logic layer refusing a second live row for the same number.
        Index("ix_sms_consent_church_phone", "church_id", "phone_e164"),
        Index("ix_sms_consent_live", "church_id", "program", "revoked_at"),
    )

    @property
    def is_live(self) -> bool:
        return self.revoked_at is None

    @property
    def phone_digits(self) -> str:
        """The ten digits, for matching against `Person.phone`."""
        return self.phone_e164[2:] if self.phone_e164.startswith("+1") else ""

    @property
    def name(self) -> str:
        return " ".join(p for p in (self.first_name, self.last_name) if p)

    def revoke(self, reason: str = REVOKE_REPLY) -> None:
        """Idempotent on purpose.

        A person who replies STOP twice, or whose STOP arrives twice from the
        carrier, must not have their original revocation time overwritten.
        The first STOP is the one that matters.
        """
        if self.revoked_at is None:
            self.revoked_at = utcnow()
            self.revoke_reason = reason

    def __repr__(self) -> str:  # pragma: no cover
        state = "live" if self.is_live else "revoked"
        return f"<SmsConsent {self.phone_e164} {self.program} {state}>"
