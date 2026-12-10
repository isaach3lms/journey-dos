"""The public text message opt-in page.

**The incident.** Twilio rejected Journey's campaign registration twice. The
second notice, 2026-12-09, gave two reasons:

    "The URL submitted as the opt-in example leads directly to the Privacy
     Policy rather than the actual opt-in interface."

    "Simply collecting a phone number through a general form, transaction, or
     interaction, or bundling consent with Terms of Service or a Privacy
     Policy, does not meet carrier requirements."

So the tests here are not only about the code working. Most of them assert a
property a human reviewer checks by opening one URL, and each one of those is
a rejection if it breaks. `TestWhatTheReviewerChecks` is that list, written
from the rejection notice line by line, because the next person to tidy this
page will not have the notice in front of them.

The expensive mistake to avoid: a page that passes every functional test and
still fails review because the checkbox arrived pre-ticked or the form
refused to submit without it.
"""

from __future__ import annotations

import pytest

from app.content import MESSAGING_TERMS, SMS_OPTIN
from app.extensions import db as _db
from app.models import Church, Person, SmsConsent, to_e164
from app.models.sms_consent import (
    DISCLOSURE_VERSION,
    PROGRAM_INFORMATIONAL,
    PROGRAM_LEGACY_BUNDLED,
    PROGRAM_PROMOTIONAL,
    SOURCE_WEB_FORM,
)
from tests.conftest import JOURNEY_HOST

H = {"Host": JOURNEY_HOST}

GOOD = {
    "first_name": "Camila",
    "last_name": "Reyes",
    "email": "camila@example.com",
    "phone": "(573) 555-4085",
    "wants_promotional": "1",
    "wants_informational": "1",
}


def journey(db):
    return db.session.scalar(db.select(Church).where(Church.slug == "journey"))


@pytest.fixture
def open_church(db):
    """A church with the contact details a carrier requires.

    The page deliberately refuses sign-ups without these, so every test about
    the form itself needs them. Kept as a fixture rather than set inline so
    that the one test about a church *without* them cannot be written by
    accident.
    """
    church = journey(db)
    church.sms_support_phone = "(573) 555-0190"
    church.sms_support_email = "office@journeychurchsemo.com"
    db.session.commit()
    return church


def box_markup(page: str, field: str) -> str:
    """The markup around one checkbox, for asserting what is not on it.

    `checked` and `required` are both attributes a behavioural test cannot
    see: one is restored by re-rendering, the other is enforced only by a
    browser. Both are rejections, so both are checked on the markup.
    """
    at = page.index(f'name="{field}"')
    return page[at - 160:at + 160]


def fieldsets(page: str) -> list[str]:
    import re

    return re.findall(r"<fieldset.*?</fieldset>", page, re.S)


def again(client):
    """Clear the 15 second cooldown so a test can submit twice.

    The cooldown is real and tested below. Without clearing it, every test
    about a second submission silently asserts against the cooldown message
    instead of the behaviour it was written for, which is how two of these
    passed for the wrong reason the first time they ran.
    """
    # The headers matter. A session cookie is scoped to its host, so
    # `session_transaction()` without them opens the session for `localhost`
    # and pops a key that was never there, leaving the real cooldown in
    # place. That silently turned two tests below into assertions about the
    # cooldown message.
    with client.session_transaction(headers=H) as sess:
        sess.pop("sms_optin_at", None)


def post(client, **overrides):
    data = dict(GOOD)
    data.update(overrides)
    data = {k: v for k, v in data.items() if v is not None}
    return client.post("/text-updates/", data=data, headers=H,
                       follow_redirects=False)


def consents(db):
    return db.session.scalars(db.select(SmsConsent)).all()


def row_for(db, program):
    """The one consent row for a programme. Asserts there is exactly one.

    A submission writes two rows now, so reaching for `consents(db)[0]`
    silently tests whichever the database happened to return first.
    """
    rows = [c for c in consents(db) if c.program == program]
    assert len(rows) == 1, f"{len(rows)} rows for {program}"
    return rows[0]


def allowed(church_id, program, phone="573-555-4085"):
    from app import sms_consent

    return sms_consent.is_allowed(church_id, phone, program)


class TestWhatTheReviewerChecks:
    """One test per line of the 2026-12-09 rejection notice.

    Every assertion here is something a carrier reviewer verifies by opening
    the opt-in URL. A failure in this class is a rejected registration, not a
    cosmetic bug, so none of these should be relaxed to make a refactor pass.
    """

    def test_the_page_is_a_form_and_not_a_policy(self, client, open_church):
        """The literal first rejection reason. The URL submitted as the
        opt-in example has to be the form, with the phone input on it as
        loaded, not a document that mentions texting."""
        page = client.get("/text-updates/", headers=H).data.decode()

        assert '<form method="post"' in page
        assert 'name="phone"' in page
        assert 'name="wants_promotional"' in page
        assert 'name="wants_informational"' in page

    def test_the_phone_field_is_visible_without_interacting(
            self, client, open_church):
        """"Displays all input fields, including the phone number field."

        Not inside a `details`, not `type=hidden`, not revealed by ticking
        something first."""
        page = client.get("/text-updates/", headers=H).data.decode()
        field = page[page.index('name="phone"') - 200:
                     page.index('name="phone"') + 120]

        assert 'type="tel"' in field
        assert "hidden" not in field
        assert "<details" not in page

    def test_neither_consent_box_is_pre_ticked(self, client, open_church):
        """A pre-ticked box is not express written consent, and it is the
        first thing a reviewer looks for. Both, because the 2026-12-10
        rejection split one box into two and a loop is what stops the
        second one being added without this guarantee."""
        page = client.get("/text-updates/", headers=H).data.decode()

        for field in ("wants_promotional", "wants_informational"):
            box = box_markup(page, field)
            assert "checked" not in box, field

    def test_neither_consent_box_is_required(self, client, open_church):
        """"Completely optional rather than required to submit the form."

        On the markup rather than by posting, because `required` is enforced
        by the browser and ignored by a test client: a mutation adding it
        escaped every behavioural test here while making the page fail
        review for exactly the reason it was rejected.
        """
        page = client.get("/text-updates/", headers=H).data.decode()

        for field in ("wants_promotional", "wants_informational"):
            assert "required" not in box_markup(page, field), field

    def test_they_stay_unticked_after_a_refused_submission(
            self, client, open_church):
        """Re-rendering a form usually restores what somebody typed, which is
        right for every other field and wrong for these two. A box that comes
        back ticked is indistinguishable, to a reviewer, from one ticked by
        default."""
        page = post(client, first_name="").data.decode()

        for field in ("wants_promotional", "wants_informational"):
            assert "checked" not in box_markup(page, field), field

    def test_each_label_is_about_texts_and_nothing_else(self):
        """"Bundling consent with Terms of Service or a Privacy Policy does
        not meet carrier requirements."

        Each label names text messages and the church. Neither may also be
        agreeing to the terms, the policy, or anything transactional."""
        for key in ("promo_label", "info_label"):
            label = SMS_OPTIN[key].lower()
            assert "text messages" in label, key
            for bundled in ("terms", "privacy", "policy", "purchase",
                            "donat", "register", "agree to the"):
                assert bundled not in label, f"{key}: {bundled}"

    def test_the_boxes_use_the_carrier_s_own_two_words(self, client,
                                                       open_church):
        """"Promotional" and "Informational", not a friendlier rewording.

        A reviewer holds the Use Case Category and Summary next to this
        page. Headings like "Invitations and promotions" make them
        translate between two vocabularies to decide whether the page
        matches the registration, and the 2026-12-10 denial was a mismatch
        between exactly those fields.
        """
        page = client.get("/text-updates/", headers=H).data.decode()

        assert SMS_OPTIN["promo_legend"] == "Promotional"
        assert SMS_OPTIN["info_legend"] == "Informational"
        assert ">Promotional</legend>" in page
        assert ">Informational</legend>" in page

    def test_neither_label_describes_the_other_message_type(self):
        """The 2026-12-10 rejection, in one assertion.

            "If you only plan to send promotional content, the opt-in must
             not reference informational messages (and vice versa)."

        A reviewer reads each checkbox on its own. A promotional label that
        mentions reminders is a single consent covering two use cases again,
        however many boxes are on the page.
        """
        promo = (SMS_OPTIN["promo_label"] + " " + SMS_OPTIN["promo_says"]).lower()
        info = (SMS_OPTIN["info_label"] + " " + SMS_OPTIN["info_says"]).lower()

        assert "marketing" in promo and "promotional" in promo
        for leaked in ("reminder", "informational", "schedule change"):
            assert leaked not in promo, f"promotional label says {leaked}"

        assert "informational" in info
        for leaked in ("promotion", "marketing", "invitation",
                       "giving campaign"):
            assert leaked not in info, f"informational label says {leaked}"

    def test_the_links_are_outside_the_consent_fieldset(
            self, client, open_church):
        """The terms and the policy are linked, which is required, but below
        the form rather than inside the checkbox's own block. Same
        requirement as the test above, enforced on the markup."""
        page = client.get("/text-updates/", headers=H).data.decode()
        for block in fieldsets(page):
            assert "wants_" in block
            assert "messaging-terms" not in block
            assert "privacy" not in block

    def test_the_form_submits_without_consent(self, client, open_church, db):
        """"Completely optional rather than required to submit the form."

        The property a reviewer tests by submitting without ticking. It has
        to succeed, and it has to write no consent row."""
        response = post(client, wants_promotional=None,
                        wants_informational=None)

        assert response.status_code == 200
        assert SMS_OPTIN["sent_heading"].encode() in response.data
        assert consents(db) == []

    def test_declining_says_plainly_that_no_texts_are_coming(
            self, client, open_church):
        """A success page that says "you are signed up" after somebody
        declined texts is what makes optionality look fake."""
        page = post(client, wants_promotional=None,
                    wants_informational=None).data.decode()

        assert "not sign up for text messages" in page

    def test_nothing_on_the_page_describes_one_blended_programme(
            self, client, open_church):
        """The page heading and subtitle are read before the checkboxes.

        The subtitle used to list reminders and ministry updates together,
        which at the top of a page offering two separate choices reads as
        one programme described twice. A reviewer skimming top to bottom
        would see the bundling the 2026-12-10 notice refused before ever
        reaching the two boxes.
        """
        page = client.get("/text-updates/", headers=H).data.decode()
        above = page[:page.index(SMS_OPTIN["consent_heading"])]

        for blended in ("marketing and informational", "reminders, ministry"):
            assert blended not in above, blended

    def test_the_church_name_is_on_the_page(self, client, open_church):
        """"Complete and clearly branded with the church's name." A page
        branded with the software vendor fails."""
        page = client.get("/text-updates/", headers=H).data.decode()

        assert page.count("The Journey") >= 2
        assert "Between Sundays" not in page

    def test_every_required_disclosure_is_on_the_page(
            self, client, open_church):
        """The six a carrier requires. Each one is named rather than the set
        counted, so removing one fails with the name of what went."""
        page = client.get("/text-updates/", headers=H).data.decode()

        # Per box since 2026-12-10. One line naming both message types is
        # the bundled consent the carrier refused, so the page must carry
        # each kind separately and never the pair in one phrase.
        assert "marketing and promotional text messages" in page
        assert "informational text messages" in page
        assert "marketing and informational" not in page
        assert "Message frequency varies" in page
        assert "Message and data rates may apply" in page
        assert "Reply STOP" in page
        assert "Reply HELP" in page or "HELP for help" in page
        assert "Both are optional" in page

    def test_the_rates_line_omits_standard_for_a_us_only_sender(self):
        """Twilio permits dropping "Standard" only for a sender that messages
        US numbers only, which `to_e164` enforces. If that ever changes, this
        line has to change with it, and this test is the reminder."""
        assert SMS_OPTIN["disclosure_rates"] == (
            "Message and data rates may apply.")
        assert to_e164("+44 20 7946 0958") == ""

    def test_the_customer_care_contact_is_shown(self, client, open_church):
        """A way to reach a human at the church about the messaging
        programme. Required, and the thing Journey's first two submissions
        had nothing to point at."""
        page = client.get("/text-updates/", headers=H).data.decode()

        assert "(573) 555-0190" in page
        assert "office@journeychurchsemo.com" in page

    def test_the_contact_line_never_prints_a_dangling_connector(
            self, client, db):
        """It read "Contact The Journey Church at  or ." on the live page.

        The line joined two fields with "or" in the template, so the
        connectors printed whether or not there was anything to connect.
        A public page telling a congregant to make contact "at or" is worse
        than one with no contact line, and a reviewer reads it as an
        unfinished page.
        """
        church = journey(db)
        church.sms_support_email = "info@thejourneychurchsemo.com"
        church.sms_support_phone = ""
        db.session.commit()

        for url in ("/text-updates/", "/messaging-terms/"):
            page = client.get(url, headers=H).data.decode()
            assert "at info@thejourneychurchsemo.com." in page, url
            assert " or ." not in page, url
            assert "at  or" not in page, url

    def test_the_contact_line_joins_two_when_there_are_two(
            self, client, open_church):
        page = client.get("/text-updates/", headers=H).data.decode()

        assert ("at office@journeychurchsemo.com or (573) 555-0190."
                in page)

    def test_both_documents_are_reachable_from_the_page(
            self, client, open_church):
        """Linked, separately, and both must actually render."""
        page = client.get("/text-updates/", headers=H).data.decode()

        assert "/messaging-terms/" in page
        assert "/privacy/" in page
        assert client.get("/messaging-terms/", headers=H).status_code == 200
        assert client.get("/privacy/", headers=H).status_code == 200

    def test_the_page_needs_no_sign_in(self, client, open_church):
        """A reviewer has no account. A page behind a login is a page they
        report as unreachable."""
        assert client.get("/text-updates/", headers=H).status_code == 200
        assert client.get("/messaging-terms/", headers=H).status_code == 200


class TestTheMessagingTerms:
    def test_it_carries_the_required_sections(self, client, open_church):
        page = client.get("/messaging-terms/", headers=H).data.decode()

        assert "Message frequency varies" in page
        assert "Message and data rates may apply" in page
        assert "not liable for delayed or undelivered messages" in page
        assert "is shared with or sold to third parties" in page
        assert "No mobile information" in page
        assert "not a condition of any purchase" in page

    def test_it_lists_every_stop_word_a_carrier_requires(self, client,
                                                         open_church):
        """All of these have to work, and saying so is part of the terms."""
        page = client.get("/messaging-terms/", headers=H).data.decode()

        for word in ("STOP", "STOPALL", "UNSUBSCRIBE", "OPTOUT", "CANCEL",
                     "END", "REVOKE", "QUIT"):
            assert word in page, word

    def test_the_church_contact_is_shown(self, client, open_church):
        page = client.get("/messaging-terms/", headers=H).data.decode()

        assert "(573) 555-0190" in page
        assert "office@journeychurchsemo.com" in page


class TestTheRecordItWrites:
    """What a carrier audit asks for, a year later, about one number."""

    def test_it_stores_the_number_in_e164(self, client, open_church, db):
        post(client)

        assert row_for(db, PROGRAM_PROMOTIONAL).phone_e164 == "+15735554085"
        assert row_for(db, PROGRAM_INFORMATIONAL).phone_e164 == "+15735554085"

    def test_it_stores_when_where_and_what_they_saw(
            self, client, open_church, db):
        """On every row. An audit asks about one agreement, so evidence on
        only one of the two would leave the other indefensible."""
        post(client)

        for row in consents(db):
            assert row.consented_at is not None, row.program
            assert row.source == SOURCE_WEB_FORM, row.program
            assert row.disclosure_version == DISCLOSURE_VERSION, row.program
            assert row.ip, row.program
            assert row.user_agent, row.program

    def test_each_row_stores_its_own_programme_wording(
            self, client, open_church, db):
        """A copy, not a reference, and one programme's words per row.

        A record quoting both labels would prove the person was shown a
        bundled consent, which is exactly what the carrier refused on
        2026-12-10. So the promotional row carries the promotional label
        and must not carry the informational one.
        """
        page = client.get("/text-updates/", headers=H).data.decode()
        post(client)

        promo = row_for(db, PROGRAM_PROMOTIONAL).disclosure_text
        info = row_for(db, PROGRAM_INFORMATIONAL).disclosure_text

        assert SMS_OPTIN["promo_says"] in promo
        assert SMS_OPTIN["info_says"] not in promo
        assert SMS_OPTIN["info_says"] in info
        assert SMS_OPTIN["promo_says"] not in info

        # The shared delivery terms belong on both, and on the page.
        for line in (SMS_OPTIN["disclosure_frequency"],
                     SMS_OPTIN["disclosure_rates"],
                     SMS_OPTIN["disclosure_stop"],
                     SMS_OPTIN["disclosure_optional"]):
            assert line in promo, line
            assert line in info, line
            assert line in page, line

        assert "The Journey" in promo and "The Journey" in info

    def test_each_row_names_its_programme(self, client, open_church, db):
        """A row that does not say which programme proves nothing about the
        message that was sent."""
        post(client)

        assert sorted(c.program for c in consents(db)) == [
            "informational", "promotional"]

    def test_it_keeps_the_name_they_gave(self, client, open_church, db):
        post(client)

        for row in consents(db):
            assert row.name == "Camila Reyes"
            assert row.email == "camila@example.com"


class TestGuardsNothingElseReaches:
    """Two defences that every other test here walks past.

    Both were found by mutation rather than by review: breaking them left
    the whole suite green. A guard no test can reach is a guard that will be
    removed by somebody tidying up, and these two are the difference between
    a defensible consent record and a worthless one.
    """

    def test_a_row_without_a_programme_is_refused(self, open_church, db):
        """The column had a default until 2026-12-10, when one programme
        became two. A default would now pick one of them for a caller that
        forgot, and a consent row naming the wrong programme is worse than
        no row: it asserts a permission nobody gave.
        """
        from sqlalchemy.exc import IntegrityError

        _db.session.add(SmsConsent(
            church_id=open_church.id,
            phone_e164="+15735557001",
            disclosure_version=DISCLOSURE_VERSION,
            disclosure_text="whatever the page said",
        ))

        with pytest.raises(IntegrityError):
            _db.session.commit()
        _db.session.rollback()

    def test_revoking_twice_keeps_the_first_time(self, open_church, db):
        """Called on the row rather than through `revoke_all`, which filters
        to live rows and so can never reach this guard twice. The real path
        is a carrier delivering the same STOP webhook twice, and the first
        STOP is the one that has to be on the record.
        """
        from datetime import datetime, timedelta, timezone

        row = SmsConsent(
            church_id=open_church.id,
            phone_e164="+15735557001",
            program=PROGRAM_PROMOTIONAL,
            disclosure_version=DISCLOSURE_VERSION,
            disclosure_text="whatever the page said",
        )
        _db.session.add(row)
        _db.session.commit()

        earlier = datetime.now(timezone.utc) - timedelta(days=3)
        row.revoked_at = earlier
        row.revoke_reason = "reply"

        row.revoke("staff")

        assert row.revoked_at == earlier
        assert row.revoke_reason == "reply"


class TestLinkingToTheRoster:
    def test_an_exact_phone_match_is_linked(self, client, open_church, db):
        church = open_church
        person = Person(church_id=church.id, first_name="Camila",
                        last_name="Reyes", stage="member")
        person.phone = "573-555-4085"
        db.session.add(person)
        db.session.commit()

        post(client)

        assert {c.person_id for c in consents(db)} == {person.id}

    def test_an_ambiguous_match_is_left_unlinked(self, client, open_church, db):
        """Two people on the same number is a household sharing a phone.
        Guessing which one agreed would attach consent to the wrong person,
        and the cost of not guessing is that staff link it by hand."""
        church = open_church
        for first in ("Camila", "Mateo"):
            person = Person(church_id=church.id, first_name=first,
                            last_name="Reyes", stage="member")
            person.phone = "573-555-4085"
            db.session.add(person)
        db.session.commit()

        post(client)

        assert {c.person_id for c in consents(db)} == {None}

    def test_a_stranger_still_gets_a_consent_row(
            self, client, open_church, db):
        """Somebody can agree to texts before the church has a record of
        them. Refusing until a person row exists would mean either turning
        them away or creating a half-record from a public form."""
        post(client)

        assert len(consents(db)) == 2
        for row in consents(db):
            assert row.person_id is None
            assert row.is_live


class TestWhatItTurnsAway:
    def test_a_number_it_cannot_send_to(self, client, open_church, db):
        page = post(client, phone="555").data.decode()

        assert SMS_OPTIN["bad_phone"] in page
        assert consents(db) == []

    def test_a_ticked_box_with_no_number(self, client, open_church, db):
        """The one combination that must never be quietly accepted. It looks
        like consent and cannot be acted on, so the row would assert
        permission for nothing."""
        page = post(client, phone="").data.decode()

        assert SMS_OPTIN["bad_phone"] in page
        assert consents(db) == []

    def test_a_submission_with_neither_a_way_to_reach_them(
            self, client, open_church, db):
        page = post(client, email="", phone="", wants_promotional=None,
                    wants_informational=None).data.decode()

        assert SMS_OPTIN["need_something"] in page
        assert consents(db) == []

    def test_a_missing_name(self, client, open_church, db):
        page = post(client, last_name="").data.decode()

        assert SMS_OPTIN["need_name"] in page
        assert consents(db) == []

    def test_a_second_agreement_for_everything_already_taken(
            self, client, open_church, db):
        post(client)
        again(client)
        page = post(client, phone="+1 573 555 4085").data.decode()

        assert "already signed up" in page
        assert len(consents(db)) == 2

    def test_two_submissions_in_a_row_are_slowed_down(
            self, client, open_church, db):
        """Somebody pressing submit twice, or a script. Shared with the
        connect card rather than reinvented, and 15 seconds rather than
        one-per-session because a welcome desk tablet takes sign-ups one
        after another and has to get through."""
        post(client)
        page = post(client, phone="573-555-7001").data.decode()

        assert SMS_OPTIN["too_fast"] in page
        assert len(consents(db)) == 2

    def test_a_bot_filling_the_trap_is_answered_like_a_good_one(
            self, client, open_church, db):
        """Telling a bot it failed is how it learns to stop filling the
        field. Same defence as the connect card."""
        page = post(client, website="http://spam.example").data.decode()

        assert SMS_OPTIN["sent_heading"] in page
        assert consents(db) == []


class TestAChurchThatHasNotFinishedSettingUp:
    """No contact details means no sign-ups.

    Consent gathered on a page that cannot show a customer care contact is
    consent the church cannot defend at review, and a row asserting
    permission nobody can act on is worse than an empty table.
    """

    def test_the_page_says_so(self, client, db):
        page = client.get("/text-updates/", headers=H).data.decode()

        assert "has not finished setting up text messages" in page

    def test_it_refuses_the_submission(self, client, db):
        page = post(client).data.decode()

        assert "has not finished setting up text messages" in page
        assert consents(db) == []

    def test_an_email_alone_opens_it(self, client, db):
        """One contact is enough. Requiring both a phone and an email was
        my invention rather than a carrier rule, and it locked a church
        with no staffed phone line out of its own opt-in page."""
        church = journey(db)
        church.sms_support_email = "info@thejourneychurchsemo.com"
        db.session.commit()

        assert church.sms_optin_ready is True
        assert post(client).status_code == 200
        assert len(consents(db)) == 2

    def test_a_phone_alone_opens_it(self, client, db):
        church = journey(db)
        church.sms_support_phone = "(573) 555-0190"
        db.session.commit()

        assert church.sms_optin_ready is True


class TestOptingOut:
    def test_a_stop_reply_leaves_both_programmes(
            self, client, open_church, db):
        """One STOP, both programmes. Somebody replying STOP is saying
        stop, and a system that keeps texting them about invitations
        because the opt-out was scoped to reminders is the behaviour that
        gets a sending number blocked."""
        from app import sms_consent

        post(client)
        count = sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()

        assert count == 2
        assert allowed(open_church.id, PROGRAM_PROMOTIONAL) is False
        assert allowed(open_church.id, PROGRAM_INFORMATIONAL) is False

    def test_the_rows_are_kept_rather_than_deleted(
            self, client, open_church, db):
        """A revoked row is what proves a STOP was honoured. Deleting it
        destroys the evidence that the church was allowed to send for the
        period it did."""
        from app import sms_consent

        post(client)
        sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()

        assert len(consents(db)) == 2
        for row in consents(db):
            assert row.revoked_at is not None
            assert row.revoke_reason == "reply"
            assert row.disclosure_text

    def test_a_second_stop_does_not_move_the_first_time(
            self, client, open_church, db):
        from app import sms_consent

        post(client)
        sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()
        first = {c.id: c.revoked_at for c in consents(db)}

        sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()

        assert {c.id: c.revoked_at for c in consents(db)} == first

    def test_opting_back_in_writes_new_rows(self, client, open_church, db):
        """Rather than un-revoking the old ones, so the history shows the
        STOP was honoured in between."""
        from app import sms_consent

        post(client)
        sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()

        again(client)
        post(client)

        rows = sorted(consents(db), key=lambda r: r.id)
        assert len(rows) == 4
        assert [r.is_live for r in rows] == [False, False, True, True]

    @pytest.mark.parametrize("reply", [
        "STOP", "stop", "Stop.", "STOP!", " STOPALL ", "unsubscribe",
        "OptOut", "opt-out", "CANCEL", "end", "Quit", "REVOKE",
    ])
    def test_every_wording_a_carrier_requires_counts(self, reply):
        from app import sms_consent

        assert sms_consent.is_stop_word(reply), reply

    @pytest.mark.parametrize("reply", [
        "", "yes", "thanks", "stop by on sunday", "please stop sending these",
    ])
    def test_ordinary_replies_are_not_opt_outs(self, reply):
        """"Please stop sending these" is a human asking, which staff should
        see, not a carrier keyword. Treating a sentence as a STOP would mean
        nobody answers the person."""
        from app import sms_consent

        assert sms_consent.is_stop_word(reply) is False, reply


class TestTheTwoAreIndependent:
    """The 2026-12-10 rejection, as behaviour rather than markup.

        "Carrier compliance requires each distinct message type to have its
         own separate opt-in, such as dedicated checkboxes, clearly
         describing the types of messages users are agreeing to receive."

    Two boxes that always move together are one box wearing a disguise, so
    every combination is exercised here.
    """

    def test_reminders_without_invitations(self, client, open_church, db):
        post(client, wants_promotional=None)

        assert len(consents(db)) == 1
        assert allowed(open_church.id, PROGRAM_INFORMATIONAL) is True
        assert allowed(open_church.id, PROGRAM_PROMOTIONAL) is False

    def test_invitations_without_reminders(self, client, open_church, db):
        post(client, wants_informational=None)

        assert len(consents(db)) == 1
        assert allowed(open_church.id, PROGRAM_PROMOTIONAL) is True
        assert allowed(open_church.id, PROGRAM_INFORMATIONAL) is False

    def test_both(self, client, open_church, db):
        post(client)

        assert len(consents(db)) == 2
        assert allowed(open_church.id, PROGRAM_PROMOTIONAL) is True
        assert allowed(open_church.id, PROGRAM_INFORMATIONAL) is True

    def test_neither(self, client, open_church, db):
        post(client, wants_promotional=None, wants_informational=None)

        assert consents(db) == []

    def test_adding_the_second_later_is_not_turned_away(
            self, client, open_church, db):
        """Somebody already taking reminders who comes back for invitations
        has to get them. A blanket "this number is already signed up" would
        refuse a real new agreement, which is how a church ends up with a
        promotional list of nobody."""
        post(client, wants_promotional=None)
        again(client)
        post(client, wants_informational=None)

        assert len(consents(db)) == 2
        assert allowed(open_church.id, PROGRAM_PROMOTIONAL) is True
        assert allowed(open_church.id, PROGRAM_INFORMATIONAL) is True

    def test_the_page_names_back_only_what_they_took(
            self, client, open_church):
        page = post(client, wants_promotional=None).data.decode()

        assert SMS_OPTIN["sent_info"] in page
        assert SMS_OPTIN["sent_promo"] not in page


class TestTheRetiredBundledConsent:
    """Rows taken under the single checkbox, before 2026-12-10.

    They were given against a label covering both message types, which is
    the thing the carrier refused. They are not consent for either new
    programme, and nothing may quietly promote them into one.
    """

    def _legacy(self, church, db):
        row = SmsConsent(
            church_id=church.id,
            phone_e164="+15735559000",
            program=PROGRAM_LEGACY_BUNDLED,
            disclosure_version="2026-12-09.1",
            disclosure_text="marketing and informational text messages",
        )
        db.session.add(row)
        db.session.commit()
        return row

    def test_it_allows_nothing(self, open_church, db):
        self._legacy(open_church, db)

        assert allowed(open_church.id, PROGRAM_PROMOTIONAL,
                       "573-555-9000") is False
        assert allowed(open_church.id, PROGRAM_INFORMATIONAL,
                       "573-555-9000") is False

    def test_asking_about_it_by_name_is_refused(self, open_church, db):
        """Not a programme consent can be held for, so the question itself
        is a mistake rather than something to answer False to. A caller
        passing a retired or misspelled programme should find out."""
        from app import sms_consent

        self._legacy(open_church, db)

        with pytest.raises(ValueError):
            sms_consent.is_allowed(open_church.id, "573-555-9000",
                                   PROGRAM_LEGACY_BUNDLED)

    def test_the_row_is_kept(self, open_church, db):
        """Deleting it would destroy the record of what the church did and
        when. The person gets asked again instead."""
        self._legacy(open_church, db)

        assert len(consents(db)) == 1

    def test_signing_up_again_is_not_blocked_by_it(
            self, client, open_church, db):
        self._legacy(open_church, db)
        post(client, phone="573-555-9000")

        assert len(consents(db)) == 3
        assert allowed(open_church.id, PROGRAM_PROMOTIONAL,
                       "573-555-9000") is True


class TestBeforeEverySend:
    """`is_allowed` is the only question a sender should ask, and it is
    asked about one programme."""

    def test_a_roster_phone_number_is_not_permission(self, open_church, db):
        person = Person(church_id=open_church.id, first_name="Mateo",
                        last_name="Reyes", stage="member")
        person.phone = "573-555-7001"
        db.session.add(person)
        db.session.commit()

        for program in (PROGRAM_PROMOTIONAL, PROGRAM_INFORMATIONAL):
            assert allowed(open_church.id, program, "573-555-7001") is False

    def test_consent_does_not_cross_programmes(self, client, open_church, db):
        """The heart of the 2026-12-10 rejection. Taking reminders must
        never answer yes to "may we send an invitation"."""
        post(client, wants_promotional=None)

        assert allowed(open_church.id, PROGRAM_INFORMATIONAL) is True
        assert allowed(open_church.id, PROGRAM_PROMOTIONAL) is False

    def test_consent_does_not_cross_churches(self, client, open_church, db):
        """Multi-tenant from day one. One church's consent is not another's,
        and the same number can belong to a member of both."""
        other = Church(name="Second Church", slug="second")
        db.session.add(other)
        db.session.commit()
        post(client)

        assert allowed(open_church.id, PROGRAM_PROMOTIONAL) is True
        assert allowed(other.id, PROGRAM_PROMOTIONAL) is False

    def test_an_unreadable_number_is_never_allowed(self, open_church):
        for junk in ("", "nope", "555", "+44 20 7946 0958"):
            assert allowed(open_church.id, PROGRAM_PROMOTIONAL,
                           junk) is False, junk

    def test_a_programme_that_does_not_exist_is_refused(self, open_church):
        """Rather than answered False. A typo in a programme name would
        otherwise look like "nobody consented", and a sender would quietly
        send to nobody while believing the list was empty."""
        from app import sms_consent

        for junk in ("", "marketing", "church_updates", "Promotional"):
            with pytest.raises(ValueError):
                sms_consent.is_allowed(open_church.id, "573-555-4085", junk)


class TestTheNumberReader:
    """`to_e164` decides what can be stored, so it is the gate on every row.

    Strict and US-only on purpose: a consent row for an unsendable number is
    worse than no row, because it looks like permission the church does not
    have.
    """

    @pytest.mark.parametrize("raw", [
        "(573) 555-4085", "573-555-4085", "573.555.4085", "5735554085",
        "+1 573 555 4085", "1-573-555-4085", " 573 555 4085 ",
    ])
    def test_the_spellings_a_church_actually_has(self, raw):
        assert to_e164(raw) == "+15735554085", raw

    @pytest.mark.parametrize("raw", [
        "", None, "555", "55555555555555", "+44 20 7946 0958",
        "073-555-4085",   # no area code starts with 0
        "173-555-4085",   # or with 1
        "573-055-4085",   # no exchange starts with 0
        "573-155-4085",   # or with 1
    ])
    def test_what_it_refuses(self, raw):
        assert to_e164(raw) == "", raw


class TestTheSettingsRow:
    def test_staff_can_fill_in_the_contact_details(self, staff, db):
        staff.post("/settings/text-messages/", headers=H, data={
            "sms_phone": "(573) 555-0190",
            "sms_email": "Office@JourneyChurchSEMO.com",
        })
        church = journey(db)

        assert church.sms_support_phone == "(573) 555-0190"
        # Lowercased on the way in, like every other address in the system.
        assert church.sms_support_email == "office@journeychurchsemo.com"
        assert church.sms_optin_ready is True

    def test_saving_only_an_email_opens_the_page(self, staff, db):
        page = staff.post("/settings/text-messages/", headers=H, data={
            "sms_phone": "", "sms_email": "info@thejourneychurchsemo.com",
        }, follow_redirects=True).data.decode()

        assert "stays closed" not in page
        assert journey(db).sms_optin_ready is True

    def test_saving_neither_says_the_page_is_still_closed(self, staff, db):
        page = staff.post("/settings/text-messages/", headers=H, data={
            "sms_phone": "", "sms_email": "",
        }, follow_redirects=True).data.decode()

        assert "stays closed" in page
        assert journey(db).sms_optin_ready is False

    def test_the_row_links_to_the_opt_in_page(self, staff, open_church):
        """A church asked for its opt-in URL hands over whatever it can find,
        and handing a carrier the privacy policy is how this was rejected
        twice. The link is on the settings row so there is nothing to
        guess."""
        page = staff.get("/settings/?open=text-messages", headers=H).data.decode()

        assert "/text-updates/" in page
        assert "/messaging-terms/" in page

    def test_the_row_counts_each_programme_separately(
            self, staff, open_church, db, client):
        """One total would hide the case that matters: plenty on reminders
        and nobody on invitations means the promotional box is not being
        ticked, which is worth knowing before a campaign goes out against a
        list that does not exist."""
        before = staff.get("/settings/?open=text-messages",
                           headers=H).data.decode()
        assert SMS_SETTINGS_NONE in before

        post(client, wants_promotional=None)
        after = staff.get("/settings/?open=text-messages",
                          headers=H).data.decode()

        assert "0 signed up for promotional" in after
        assert "1 for informational" in after

    def test_the_row_flags_people_on_the_retired_consent(
            self, staff, open_church, db):
        """They get nothing until they sign up again, so staff need to know
        how many need asking."""
        db.session.add(SmsConsent(
            church_id=open_church.id, phone_e164="+15735559000",
            program=PROGRAM_LEGACY_BUNDLED,
            disclosure_version="2026-12-09.1", disclosure_text="bundled"))
        db.session.commit()

        page = staff.get("/settings/?open=text-messages",
                         headers=H).data.decode()

        assert "old single checkbox" in page

    def test_a_member_cannot_change_it(self, member):
        response = member.post("/settings/text-messages/", headers=H, data={
            "sms_phone": "555", "sms_email": "x@example.com",
        })

        assert response.status_code in (302, 403)


SMS_SETTINGS_NONE = "Nobody has signed up for texts yet."
