"""A church-wide email must not be able to fail because of its subject line.

**The incident.** 2026-12-01, 8:54am. Staff sent the Advent devotional email
to the whole church and got "Something broke on our end". Nothing went out.

`messages.send_email` builds a reference out of the audience, the subject
capped at 60 characters, and a minute stamp. `broadcast.send` turned that into
a push tag by prefixing `broadcast:`. The tag column is 80 characters wide.

    broadcast:        10
    everyone           8
    :                  1
    subject[:60]      60
    :                  1
    202612011454      12
                   -----
                      92

Postgres refused the insert, the flush raised inside an autoflush triggered by
an unrelated query in the outbox, and the whole transaction rolled back. The
email was never queued. A 48 character subject would have worked and a 49
character one would not, with nothing anywhere saying so.

**What makes this worth a file of its own.** The 60 character cap on the
subject was deliberate. Somebody thought about length and wrote a bound. The
bug is that the bound was placed on one component while the limit applies to
the whole string, and the other 32 characters were never added up. Every test
here is about the total, never a component.
"""

import pytest

from app.models import Church, Person, PushSubscription, User
from app.models.base import utcnow
from app.models.push_queue import TAG_LIMIT, PushQueueItem, collapse_tag
from tests.conftest import JOURNEY_HOST

H = {"Host": JOURNEY_HOST}


@pytest.fixture
def congregation(db):
    """Two people who can actually be emailed.

    An audience with nobody in it never reaches the queue at all, so without
    this the end-to-end tests below pass against a send that did nothing.
    """
    church = db.session.scalar(db.select(Church).where(Church.slug == "journey"))
    people = []
    for first, last in (("Amy", "Davis"), ("Rob", "Quinn")):
        person = Person(
            church_id=church.id, first_name=first, last_name=last,
            email=f"{first.lower()}@example.com", stage="visitor",
            approved_at=utcnow(),
        )
        db.session.add(person)
        people.append(person)
    db.session.commit()
    return people


@pytest.fixture
def reachable(db, congregation):
    """One of them with a device, so `enqueue` actually makes a row.

    `reachable()` returns False for somebody who has never signed in, and a
    test asserting things about queued push rows when none are queued passes
    for the wrong reason.
    """
    person = congregation[0]
    church = db.session.scalar(db.select(Church).where(Church.slug == "journey"))
    user = User(church_id=church.id, email=person.email,
                name=person.full_name, role="member", person_id=person.id)
    user.set_password("correct-horse-battery-staple")
    user.mark_verified()
    user.accept_community()
    db.session.add(user)
    db.session.flush()
    PushSubscription.register(
        church.id, user,
        endpoint=f"https://push.example.com/{person.id}",
        p256dh="x" * 60, auth="y" * 20, label="Phone",
    )
    db.session.commit()
    return person

# The subject from the failed send, exactly as it reached the reference.
ADVENT = "The Journey Church - Week 1 Of Our Advent Devotional Is Here"

# The reference `messages.send_email` builds, reassembled here so the test
# fails if that shape changes rather than quietly testing something else.
ADVENT_REFERENCE = f"everyone:{ADVENT[:60]}:202612011454"


class TestTheTagAlwaysFits:
    def test_the_advent_subject_that_broke_it(self):
        """The regression, with the real string."""
        tag = collapse_tag("broadcast", ADVENT_REFERENCE)

        assert len(tag) <= TAG_LIMIT

    def test_the_old_construction_really_was_too_long(self):
        """Proves the test above is exercising the bug rather than passing
        for free. If this ever stops being true the regression test has
        quietly stopped testing a regression."""
        assert len(f"broadcast:{ADVENT_REFERENCE}") > TAG_LIMIT

    @pytest.mark.parametrize("length", [0, 1, 40, 47, 48, 49, 60, 200, 5000])
    def test_no_subject_length_can_overflow(self, length):
        """Including the 48/49 boundary, which is where this actually broke.
        Nobody should have to know that number."""
        reference = f"everyone:{('x' * length)[:60]}:202612011454"

        assert len(collapse_tag("broadcast", reference)) <= TAG_LIMIT

    def test_a_long_audience_cannot_overflow_it_either(self):
        """Audiences are short structured values today. That is a property of
        the current code, not of this function."""
        reference = f"{'group:' + 'g' * 200}:{'s' * 60}:202612011454"

        assert len(collapse_tag("broadcast", reference)) <= TAG_LIMIT

    def test_the_limit_is_read_off_the_column(self):
        """Not written out a second time. Widening the column should relax
        this function in the same commit, or the two drift and the next person
        debugs the gap."""
        assert TAG_LIMIT == PushQueueItem.__table__.c.tag.type.length


class TestItStillCollapsesTheRightThings:
    """A tag is what makes one notification replace another on a lock screen.
    Fitting the column is worthless if the tag stops meaning what it meant."""

    def test_the_same_send_gets_the_same_tag(self):
        """Every recipient of one broadcast shares a tag. Without this, a
        resend would stack instead of replacing."""
        first = collapse_tag("broadcast", ADVENT_REFERENCE)
        second = collapse_tag("broadcast", ADVENT_REFERENCE)

        assert first == second

    def test_two_sends_a_minute_apart_get_different_tags(self):
        """The timestamp is the only difference between these two references
        and it sits at the very end, which is exactly what plain truncation
        would have thrown away. A collision here means the second email
        silently replaces the first on every phone that had not been looked
        at yet."""
        earlier = collapse_tag("broadcast", f"everyone:{ADVENT[:60]}:202612011454")
        later = collapse_tag("broadcast", f"everyone:{ADVENT[:60]}:202612011455")

        assert earlier != later

    def test_two_long_subjects_sharing_a_prefix_get_different_tags(self):
        """The other half of the same trap. These agree for their first 70
        characters and differ after, which truncation cannot see."""
        shared = "A Very Long Advent Subject Line That Goes On For A While"
        first = collapse_tag("broadcast", f"everyone:{shared} One:202612011454")
        second = collapse_tag("broadcast", f"everyone:{shared} Two:202612011454")

        assert first != second

    def test_a_short_subject_keeps_its_readable_tag(self):
        """Most sends are nowhere near the limit, and their tags should look
        exactly as they always have. A fix that rewrites every tag in the
        product to a hash would be a bigger change than the bug."""
        tag = collapse_tag("broadcast", "everyone:Sunday:202612011454")

        assert tag == "broadcast:everyone:Sunday:202612011454"

    def test_a_different_audience_gets_a_different_tag(self):
        """Same subject, same minute, two audiences. These are two sends."""
        everyone = collapse_tag("broadcast", f"everyone:{ADVENT}:202612011454")
        one = collapse_tag("broadcast", f"person:129:{ADVENT}:202612011454")

        assert everyone != one


class TestTheWholeSendSurvivesIt:
    """The unit tests above would pass against a helper nothing calls. This
    is the send itself, through the route that failed."""

    def test_a_church_wide_email_with_the_advent_subject_goes_out(
            self, db, congregation, staff):
        from app.models import OutboxMessage

        response = staff.post(
            "/messages/email/",
            data={
                "audience": "everyone",
                "subject": ADVENT,
                "body": "Advent is here, and Week 1 of our devotional is ready.",
                "also_push": "on",
            },
            headers=H,
            follow_redirects=True,
        )

        assert response.status_code == 200
        queued = db.session.scalars(db.select(OutboxMessage)).all()
        assert ({m.to_email for m in queued}
                == {person.email for person in congregation})

    def test_the_queued_row_carries_a_tag_that_fits(
            self, db, reachable, staff):
        """The one that proves `collapse_tag` is actually wired in.

        Asserted in Python against the row, not left to the database. SQLite
        ignores VARCHAR widths, so the engine the tests run on would happily
        store the 92 character tag that Postgres refused. A test that waited
        for the database to complain would pass here and fail in a church.
        """
        staff.post(
            "/messages/email/",
            data={
                "audience": "everyone",
                "subject": ADVENT,
                "body": "Advent is here.",
                "also_push": "on",
            },
            headers=H,
            follow_redirects=True,
        )

        rows = db.session.scalars(db.select(PushQueueItem)).all()
        assert rows, "nothing was queued, so this proves nothing"
        for row in rows:
            assert len(row.tag or "") <= TAG_LIMIT, row.tag
            assert len(row.dedupe_key or "") <= 200, row.dedupe_key

    def test_a_bad_push_row_cannot_take_the_email_down(
            self, db, congregation, staff, monkeypatch):
        """The defect underneath the defect.

        `notify` has always wrapped the push enqueue in a try/except with a
        comment promising that push having a bad afternoon never costs
        somebody their email. The promise did not hold. `enqueue` adds a row
        without flushing, so an invalid row raises nothing there: it waits in
        the session and goes off at the next autoflush, which is a SELECT
        inside the next recipient's email queue(). The exception surfaces in
        the email path, far from that handler, and rolls back everything.

        That is exactly how one oversized tag cost a church three hundred
        Advent emails. So this does not test the tag. It poisons the push row
        directly and asserts the email still goes out, which is the property
        that makes the next mistake of this shape survivable."""
        from app.models import OutboxMessage
        import app.notify as notify_module

        def poisoned(**kwargs):
            """A row the database will refuse, added the way enqueue adds
            one: into the session, without a flush."""
            from app.models import Church

            church = db.session.scalar(
                db.select(Church).where(Church.slug == "journey"))
            # NOT NULL rather than an over-long tag, because SQLite ignores
            # VARCHAR widths and would accept the row the production database
            # refused. Both engines enforce NOT NULL, so this reproduces the
            # shape of the failure on either one: a row the database will not
            # take, sitting in the session, waiting for an autoflush.
            db.session.add(PushQueueItem(
                church_id=church.id,
                person_id=None,
                category="announcement",
                title="x",
                body="x",
                url="/",
            ))
            return None

        monkeypatch.setattr(notify_module, "enqueue", poisoned)

        response = staff.post(
            "/messages/email/",
            data={
                "audience": "everyone",
                "subject": ADVENT,
                "body": "Advent is here.",
                "also_push": "on",
            },
            headers=H,
            follow_redirects=True,
        )

        assert response.status_code == 200
        queued = db.session.scalars(db.select(OutboxMessage)).all()
        assert ({m.to_email for m in queued}
                == {person.email for person in congregation}), (
            "a push row the database refused took the email down with it")
