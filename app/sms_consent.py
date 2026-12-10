"""Taking, recording and withdrawing consent to be texted.

The rules a carrier enforces live here rather than in the route, because the
same rules have to hold for the web form, for a texted keyword, and for a
STOP arriving on a webhook. A rule written once in a view is a rule the other
two entry points do not have.

Four of them are worth stating plainly, because each one is a way this can
fail an audit rather than a way it can crash:

1. **Consent is per programme.** Holding consent for church updates says
   nothing about any other programme. `is_allowed` takes the programme and
   there is no version that does not.
2. **A revoked number stays revoked until the person acts.** Nothing in this
   module un-revokes a row. Opting back in writes a new row, so the history
   shows the STOP was honoured.
3. **The words shown are stored with the agreement.** Not a reference to the
   current copy, a copy of the text. An audit asks what that person saw.
4. **Staff cannot create consent.** There is no function here that takes a
   number from an office keyboard and calls it consent, which is the single
   most common way a church gets its number blocked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from flask import current_app

from app.content import SMS_OPTIN
from app.extensions import db
from app.matching import normalize_phone
from app.models import Person
from app.models.sms_consent import (
    DISCLOSURE_VERSION,
    PROGRAM_CHURCH,
    REVOKE_REPLY,
    SOURCE_WEB_FORM,
    STOP_WORDS,
    SmsConsent,
    to_e164,
)

# Loose on purpose. An address is confirmed by sending to it, so the only job
# here is to catch a typo before somebody waits for an email that cannot
# arrive. A stricter pattern turns away real addresses.
EMAIL_SHAPE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")

MAX_NAME = 80
MAX_EMAIL = 255


class OptInRefused(Exception):
    """Raised with the content key that explains the refusal to the person."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class OptInResult:
    """What happened, in the two shapes the page has to report.

    `consent` is None when somebody submitted without checking the box. That
    is a success, not a failure: it is what makes the box provably optional,
    which is the thing Twilio rejected the last submission for.
    """

    person: Person | None
    consent: SmsConsent | None

    @property
    def took_texts(self) -> bool:
        return self.consent is not None


def disclosure_text(church_name: str) -> str:
    """Exactly what the page shows, as one block, for the stored record.

    Built from the same strings the template renders rather than written out
    again here. Two copies of a legal disclosure is how the page and the
    evidence end up disagreeing, and the evidence is the one nobody looks at
    until it matters.
    """
    return "\n".join(
        (
            SMS_OPTIN["consent_label"].format(church=church_name),
            SMS_OPTIN["disclosure_frequency"],
            SMS_OPTIN["disclosure_rates"],
            SMS_OPTIN["disclosure_stop"],
            SMS_OPTIN["disclosure_optional"],
        )
    )


def live_consent(
    church_id: int, phone: str, program: str = PROGRAM_CHURCH
) -> SmsConsent | None:
    """The current agreement for this number, or None."""
    e164 = to_e164(phone)
    if not e164:
        return None
    return db.session.scalar(
        db.select(SmsConsent)
        .where(
            SmsConsent.church_id == church_id,
            SmsConsent.phone_e164 == e164,
            SmsConsent.program == program,
            SmsConsent.revoked_at.is_(None),
        )
        .order_by(SmsConsent.consented_at.desc())
    )


def is_allowed(
    church_id: int, phone: str, program: str = PROGRAM_CHURCH
) -> bool:
    """Whether this church may text this number about this programme.

    The only question the sender should ever ask. Called before every send,
    including a send to a number a staff member just typed, because the
    roster holding a phone number is not permission to text it.
    """
    return live_consent(church_id, phone, program) is not None


def submit(
    church,
    *,
    first_name: str = "",
    last_name: str = "",
    email: str = "",
    phone: str = "",
    wants_texts: bool = False,
    ip: str | None = None,
    user_agent: str | None = None,
    source: str = SOURCE_WEB_FORM,
    program: str = PROGRAM_CHURCH,
) -> OptInResult:
    """Record a sign-up from the public opt-in form.

    Writes a consent row only when `wants_texts` is true and the number is
    sendable. Everything else is a refusal with a reason the page can show.

    Does not commit. The caller commits, so that telling staff and writing
    the row either both happen or neither does.
    """
    first_name = (first_name or "").strip()[:MAX_NAME]
    last_name = (last_name or "").strip()[:MAX_NAME]
    email = (email or "").strip().lower()[:MAX_EMAIL]
    raw_phone = (phone or "").strip()

    if not first_name or not last_name:
        raise OptInRefused("need_name")

    if email and not EMAIL_SHAPE.match(email):
        raise OptInRefused("bad_email")

    e164 = to_e164(raw_phone) if raw_phone else ""
    if raw_phone and not e164:
        raise OptInRefused("bad_phone")

    if wants_texts and not e164:
        # Checking the box without a number is the one combination that must
        # not be quietly accepted: it looks like consent and cannot be acted
        # on, so the row would assert permission for nothing.
        raise OptInRefused("bad_phone")

    if not email and not (e164 and wants_texts):
        raise OptInRefused("need_something")

    if not wants_texts:
        # A submission with no consent. Still a success, and still linked to
        # a roster record if one matches, so staff see the person without the
        # church gaining a permission nobody granted.
        return OptInResult(person=_match(church.id, email, e164), consent=None)

    if live_consent(church.id, e164, program) is not None:
        raise OptInRefused("already")

    person = _match(church.id, email, e164)
    consent = SmsConsent(
        church_id=church.id,
        person_id=person.id if person else None,
        phone_e164=e164,
        program=program,
        first_name=first_name,
        last_name=last_name,
        email=email or None,
        source=source,
        ip=(ip or "")[:45] or None,
        user_agent=(user_agent or "")[:255] or None,
        disclosure_version=DISCLOSURE_VERSION,
        disclosure_text=disclosure_text(church.name),
    )
    db.session.add(consent)
    return OptInResult(person=person, consent=consent)


def _match(church_id: int, email: str, e164: str) -> Person | None:
    """The roster record this sign-up belongs to, if there is an obvious one.

    Phone first, then email, and only an exact single match counts. A guess
    here would attach somebody's consent to the wrong person, and the cost of
    not matching is that staff link it by hand.
    """
    if e164:
        digits = normalize_phone(e164)
        if digits:
            rows = db.session.scalars(
                db.select(Person).where(
                    Person.church_id == church_id,
                    Person.phone_last4 == digits[-4:],
                )
            ).all()
            exact = [p for p in rows if normalize_phone(p.phone) == digits]
            if len(exact) == 1:
                return exact[0]

    if email:
        rows = db.session.scalars(
            db.select(Person).where(
                Person.church_id == church_id,
                db.func.lower(Person.email) == email,
            )
        ).all()
        if len(rows) == 1:
            return rows[0]

    return None


def is_stop_word(body: str | None) -> bool:
    """Whether an inbound reply is an opt-out.

    Case and punctuation are ignored because people type "Stop." and "STOP!"
    and a carrier treats both as an opt-out whatever this code decides.
    """
    cleaned = re.sub(r"[^A-Za-z-]", "", (body or "").strip()).upper()
    return cleaned in STOP_WORDS


def revoke_all(
    church_id: int, phone: str, reason: str = REVOKE_REPLY
) -> int:
    """Withdraw every live consent this number has with this church.

    Every programme, not just the one the message came from. Somebody who
    replies STOP is saying stop, and a system that keeps texting them about a
    second programme because the opt-out was scoped to the first is the
    behaviour that gets a sending number blocked.

    Does not commit, for the same reason as `submit`: a STOP that is recorded
    but whose confirmation fails to send must not be half-applied.
    """
    e164 = to_e164(phone)
    if not e164:
        current_app.logger.warning("stop from an unreadable number")
        return 0

    rows = db.session.scalars(
        db.select(SmsConsent).where(
            SmsConsent.church_id == church_id,
            SmsConsent.phone_e164 == e164,
            SmsConsent.revoked_at.is_(None),
        )
    ).all()
    for row in rows:
        row.revoke(reason)
    return len(rows)
