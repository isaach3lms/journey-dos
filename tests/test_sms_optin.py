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
from app.models.sms_consent import DISCLOSURE_VERSION, SOURCE_WEB_FORM
from tests.conftest import JOURNEY_HOST

H = {"Host": JOURNEY_HOST}

GOOD = {
    "first_name": "Camila",
    "last_name": "Reyes",
    "email": "camila@example.com",
    "phone": "(573) 555-4085",
    "wants_texts": "1",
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
        assert 'name="wants_texts"' in page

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

    def test_the_consent_box_is_not_pre_ticked(self, client, open_church):
        """A pre-ticked box is not express written consent, and it is the
        first thing a reviewer looks for."""
        page = client.get("/text-updates/", headers=H).data.decode()
        box = page[page.index('name="wants_texts"') - 120:
                   page.index('name="wants_texts"') + 120]

        assert "checked" not in box

    def test_the_consent_box_is_not_required(self, client, open_church):
        """"Completely optional rather than required to submit the form."

        On the markup rather than by posting, because `required` is enforced
        by the browser and ignored by a test client: a mutation adding it
        escaped every behavioural test here while making the page fail
        review for exactly the reason it was rejected.
        """
        page = client.get("/text-updates/", headers=H).data.decode()
        box = page[page.index('name="wants_texts"') - 120:
                   page.index('name="wants_texts"') + 120]

        assert "required" not in box

    def test_it_stays_unticked_after_a_refused_submission(
            self, client, open_church):
        """Re-rendering a form usually restores what somebody typed, which is
        right for every other field and wrong for this one. A box that comes
        back ticked is indistinguishable, to a reviewer, from one ticked by
        default."""
        page = post(client, first_name="").data.decode()
        box = page[page.index('name="wants_texts"') - 120:
                   page.index('name="wants_texts"') + 120]

        assert "checked" not in box

    def test_consent_is_about_texts_and_nothing_else(self, client, open_church):
        """"Bundling consent with Terms of Service or a Privacy Policy does
        not meet carrier requirements."

        The label names text messages and the church. It must not also be
        agreeing to the terms, the policy, or anything transactional."""
        label = SMS_OPTIN["consent_label"].lower()

        assert "text messages" in label
        for bundled in ("terms", "privacy", "policy", "purchase", "donat",
                        "register", "agree to the"):
            assert bundled not in label, bundled

    def test_the_links_are_outside_the_consent_fieldset(
            self, client, open_church):
        """The terms and the policy are linked, which is required, but below
        the form rather than inside the checkbox's own block. Same
        requirement as the test above, enforced on the markup."""
        page = client.get("/text-updates/", headers=H).data.decode()
        block = page[page.index("<fieldset"):page.index("</fieldset>")]

        assert 'name="wants_texts"' in block
        assert "messaging-terms" not in block
        assert "privacy" not in block

    def test_the_form_submits_without_consent(self, client, open_church, db):
        """"Completely optional rather than required to submit the form."

        The property a reviewer tests by submitting without ticking. It has
        to succeed, and it has to write no consent row."""
        response = post(client, wants_texts=None)

        assert response.status_code == 200
        assert SMS_OPTIN["sent_heading"].encode() in response.data
        assert consents(db) == []

    def test_declining_says_plainly_that_no_texts_are_coming(
            self, client, open_church):
        """A success page that says "you are signed up" after somebody
        declined texts is what makes optionality look fake."""
        page = post(client, wants_texts=None).data.decode()

        assert "not sign up for text messages" in page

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

        assert "marketing and informational text messages" in page
        assert "Message frequency varies" in page
        assert "Message and data rates may apply" in page
        assert "Reply STOP" in page
        assert "Reply HELP" in page or "HELP for help" in page
        assert "This is optional" in page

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
        row = consents(db)[0]

        assert row.phone_e164 == "+15735554085"

    def test_it_stores_when_where_and_what_they_saw(
            self, client, open_church, db):
        post(client)
        row = consents(db)[0]

        assert row.consented_at is not None
        assert row.source == SOURCE_WEB_FORM
        assert row.disclosure_version == DISCLOSURE_VERSION
        assert row.ip
        assert row.user_agent

    def test_the_stored_text_is_what_the_page_showed(
            self, client, open_church, db):
        """A copy, not a reference. The wording will change and an audit asks
        what that person saw, so every line the page renders under the
        checkbox has to be in the row."""
        page = client.get("/text-updates/", headers=H).data.decode()
        post(client)
        stored = consents(db)[0].disclosure_text

        assert "The Journey" in stored
        for line in (SMS_OPTIN["disclosure_frequency"],
                     SMS_OPTIN["disclosure_rates"],
                     SMS_OPTIN["disclosure_stop"],
                     SMS_OPTIN["disclosure_optional"]):
            assert line in stored, line
            assert line in page, line

    def test_it_names_the_programme(self, client, open_church, db):
        """Consent for church updates is not consent for anything else, and a
        row that does not say which programme proves nothing about the
        message that was sent."""
        post(client)

        assert consents(db)[0].program == "church_updates"

    def test_it_keeps_the_name_they_gave(self, client, open_church, db):
        post(client)
        row = consents(db)[0]

        assert row.name == "Camila Reyes"
        assert row.email == "camila@example.com"


class TestGuardsNothingElseReaches:
    """Two defences that every other test here walks past.

    Both were found by mutation rather than by review: breaking them left
    the whole suite green. A guard no test can reach is a guard that will be
    removed by somebody tidying up, and these two are the difference between
    a defensible consent record and a worthless one.
    """

    def test_a_row_written_without_a_programme_gets_the_default(
            self, open_church, db):
        """`submit` always passes the programme, so the column default is
        unreachable from the app and a mutation of it escaped. It still
        matters: a row created any other way must not land with a blank or
        arbitrary programme, because consent that does not name its
        programme proves nothing about the message that was sent.
        """
        row = SmsConsent(
            church_id=open_church.id,
            phone_e164="+15735557001",
            disclosure_version=DISCLOSURE_VERSION,
            disclosure_text="whatever the page said",
        )
        _db.session.add(row)
        _db.session.commit()

        assert row.program == "church_updates"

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

        assert consents(db)[0].person_id == person.id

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

        assert consents(db)[0].person_id is None

    def test_a_stranger_still_gets_a_consent_row(
            self, client, open_church, db):
        """Somebody can agree to texts before the church has a record of
        them. Refusing until a person row exists would mean either turning
        them away or creating a half-record from a public form."""
        post(client)
        row = consents(db)[0]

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
        page = post(client, email="", phone="", wants_texts=None).data.decode()

        assert SMS_OPTIN["need_something"] in page
        assert consents(db) == []

    def test_a_missing_name(self, client, open_church, db):
        page = post(client, last_name="").data.decode()

        assert SMS_OPTIN["need_name"] in page
        assert consents(db) == []

    def test_a_second_agreement_for_a_number_already_signed_up(
            self, client, open_church, db):
        post(client)
        again(client)
        page = post(client, phone="+1 573 555 4085").data.decode()

        assert "already signed up" in page
        assert len(consents(db)) == 1

    def test_two_submissions_in_a_row_are_slowed_down(
            self, client, open_church, db):
        """Somebody pressing submit twice, or a script. Shared with the
        connect card rather than reinvented, and 15 seconds rather than
        one-per-session because a welcome desk tablet takes sign-ups one
        after another and has to get through."""
        post(client)
        page = post(client, phone="573-555-7001").data.decode()

        assert SMS_OPTIN["too_fast"] in page
        assert len(consents(db)) == 1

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

    def test_one_field_is_not_enough(self, client, db):
        church = journey(db)
        church.sms_support_phone = "(573) 555-0190"
        db.session.commit()

        assert church.sms_optin_ready is False
        assert consents(db) == []


class TestOptingOut:
    def test_a_stop_reply_revokes_it(self, client, open_church, db):
        from app import sms_consent

        post(client)
        count = sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()

        assert count == 1
        assert consents(db)[0].is_live is False
        assert sms_consent.is_allowed(open_church.id, "573-555-4085") is False

    def test_the_row_is_kept_rather_than_deleted(
            self, client, open_church, db):
        """A revoked row is what proves a STOP was honoured. Deleting it
        destroys the evidence that the church was allowed to send for the
        period it did."""
        from app import sms_consent

        post(client)
        sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()
        row = consents(db)[0]

        assert len(consents(db)) == 1
        assert row.revoked_at is not None
        assert row.revoke_reason == "reply"
        assert row.disclosure_text

    def test_a_second_stop_does_not_move_the_first_time(
            self, client, open_church, db):
        """A person who replies STOP twice, or whose STOP arrives twice from
        the carrier, must keep their original revocation time. The first STOP
        is the one that matters."""
        from app import sms_consent

        post(client)
        sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()
        first = consents(db)[0].revoked_at

        sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()

        assert consents(db)[0].revoked_at == first

    def test_opting_back_in_writes_a_new_row(self, client, open_church, db):
        """Rather than un-revoking the old one, so the history shows the STOP
        was honoured in between."""
        from app import sms_consent

        post(client)
        sms_consent.revoke_all(open_church.id, "573-555-4085")
        db.session.commit()

        again(client)
        post(client)

        rows = sorted(consents(db), key=lambda r: r.id)
        assert len(rows) == 2
        assert rows[0].is_live is False
        assert rows[1].is_live is True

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


class TestBeforeEverySend:
    """`is_allowed` is the only question a sender should ask."""

    def test_a_roster_phone_number_is_not_permission(self, open_church, db):
        from app import sms_consent

        person = Person(church_id=open_church.id, first_name="Mateo",
                        last_name="Reyes", stage="member")
        person.phone = "573-555-7001"
        db.session.add(person)
        db.session.commit()

        assert sms_consent.is_allowed(open_church.id, "573-555-7001") is False

    def test_consent_does_not_cross_churches(self, client, open_church, db):
        """Multi-tenant from day one. One church's consent is not another's,
        and the same number can belong to a member of both."""
        other = Church(name="Second Church", slug="second")
        db.session.add(other)
        db.session.commit()
        post(client)

        assert sms_consent_allowed(open_church.id) is True
        assert sms_consent_allowed(other.id) is False

    def test_an_unreadable_number_is_never_allowed(self, open_church):
        from app import sms_consent

        for junk in ("", "nope", "555", "+44 20 7946 0958"):
            assert sms_consent.is_allowed(open_church.id, junk) is False, junk


def sms_consent_allowed(church_id: int) -> bool:
    from app import sms_consent

    return sms_consent.is_allowed(church_id, "573-555-4085")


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

    def test_saving_one_field_says_the_page_is_still_closed(self, staff, db):
        page = staff.post("/settings/text-messages/", headers=H, data={
            "sms_phone": "(573) 555-0190", "sms_email": "",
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

    def test_the_row_shows_whether_anybody_has_signed_up(
            self, staff, open_church, db, client):
        before = staff.get("/settings/?open=text-messages",
                           headers=H).data.decode()
        assert SMS_SETTINGS_NONE in before

        post(client)
        after = staff.get("/settings/?open=text-messages",
                          headers=H).data.decode()

        assert "1 live, 0 opted out." in after

    def test_a_member_cannot_change_it(self, member):
        response = member.post("/settings/text-messages/", headers=H, data={
            "sms_phone": "555", "sms_email": "x@example.com",
        })

        assert response.status_code in (302, 403)


SMS_SETTINGS_NONE = "Nobody has signed up for texts yet."
