"""Deleting a resource permanently.

**One rule carries this whole feature: has anybody read it.**

`archive` already existed and its docstring said why there was no delete:
a resource people worked through holds the record of what they read, and the
DOS keeps no other copy. That reasoning did not stop being true when delete
was asked for, so the delete is scoped to the other kind of resource, the
half-built draft nobody ever saw.

`TestItRefusesWhatSomebodyHasRead` is the class that matters. Everything else
here is confirmation mechanics, which are recoverable if wrong. That one is
the difference between clearing out old drafts and quietly rewriting a
member's discipleship history to say it never happened.
"""

from __future__ import annotations

import pytest

from app.content import RESOURCES
from app.models import (
    STATUS_ARCHIVED,
    STATUS_PUBLISHED,
    AuditEvent,
    Church,
    Person,
    Resource,
    ResourceSession,
    ResourceTag,
    SessionCompletion,
)
from app.models.audit import RESOURCE_DELETED
from tests.conftest import JOURNEY_HOST

H = {"Host": JOURNEY_HOST}


def journey(db):
    return db.session.scalar(db.select(Church).where(Church.slug == "journey"))


@pytest.fixture
def plan(db):
    """A resource with sessions and a tag, so a delete has things to cascade
    to and the test can prove they went with it."""
    church = journey(db)
    resource = Resource(church_id=church.id, title="Known: a five day plan",
                        summary="Five short readings.", kind="reading_plan")
    db.session.add(resource)
    db.session.flush()
    for i in range(1, 6):
        db.session.add(ResourceSession(
            church_id=church.id, resource_id=resource.id, position=i,
            title=f"Day {i}", passage_ref=f"Psalm 139:{i}",
            body=f"Read this on day {i}."))
    db.session.add(ResourceTag(church_id=church.id, resource_id=resource.id,
                               kind="theme", value="identity"))
    db.session.commit()
    return resource


def a_reader(db, resource, first="Alicia"):
    """Somebody who has read the first session of it."""
    church = journey(db)
    person = Person(church_id=church.id, first_name=first,
                    last_name="Romero", stage="member")
    db.session.add(person)
    db.session.flush()
    session = resource.sessions[0]
    db.session.add(SessionCompletion(
        church_id=church.id, person_id=person.id,
        resource_id=resource.id, session_id=session.id))
    db.session.commit()
    return person


def delete(client, resource, title=None):
    return client.post(
        f"/resources/{resource.id}/delete/", headers=H,
        data={"confirm_title": resource.title if title is None else title},
        follow_redirects=True,
    )


def resource_rows(db):
    return db.session.scalars(db.select(Resource)).all()


class TestItRefusesWhatSomebodyHasRead:
    """The guard. `archive` exists because of exactly this, and the delete
    must not be a way around it."""

    def test_one_reader_is_enough_to_stop_it(self, staff, db, plan):
        a_reader(db, plan)

        response = delete(staff, plan)

        assert plan in resource_rows(db)
        assert RESOURCES["delete_has_readers"].format(count=1).encode() \
            in response.data

    def test_their_record_of_reading_it_survives(self, staff, db, plan):
        """What the guard is protecting. The completion rows cascade, so
        without it the only record that somebody read this would go with
        the resource."""
        a_reader(db, plan)

        delete(staff, plan)

        assert db.session.scalar(
            db.select(db.func.count(SessionCompletion.id))) == 1

    def test_it_refuses_even_with_the_title_typed_correctly(
            self, staff, db, plan):
        """The confirmation is about meaning it, not about permission. No
        amount of typing turns somebody's reading history into a draft."""
        a_reader(db, plan)

        delete(staff, plan, title=plan.title)

        assert plan in resource_rows(db)

    def test_it_refuses_even_when_archived(self, staff, db, plan):
        """Archiving is the answer for a resource people have read, not a
        step on the way to deleting it."""
        a_reader(db, plan)
        plan.status = STATUS_ARCHIVED
        db.session.commit()

        delete(staff, plan)

        assert plan in resource_rows(db)

    def test_the_check_is_on_the_post_not_just_the_page(
            self, staff, db, plan):
        """The button is hidden when somebody has read it, but a hidden
        button is not a rule. Somebody can be part way through a session
        while a leader has the page open, so the count is read again when
        the form arrives."""
        page = staff.get(f"/resources/{plan.id}/", headers=H).data.decode()
        assert "confirm_title" in page, "the form should be offered first"

        a_reader(db, plan)
        delete(staff, plan)

        assert plan in resource_rows(db)

    def test_it_counts_people_not_sessions_read(self, staff, db, plan):
        """One person who read four days is one person.

        A mutation counting completion rows rather than distinct readers
        escaped, because no test had anybody read more than one session.
        It still blocked the delete, so nothing unsafe happened, but the
        page would have told a leader that four people had read a plan one
        person opened, which is the number they decide by.
        """
        church = journey(db)
        person = a_reader(db, plan)
        for session in plan.sessions[1:4]:
            db.session.add(SessionCompletion(
                church_id=church.id, person_id=person.id,
                resource_id=plan.id, session_id=session.id))
        db.session.commit()

        assert SessionCompletion.count_for_resource(church.id, plan.id) == 1

        page = staff.get(f"/resources/{plan.id}/", headers=H).data.decode()
        assert RESOURCES["delete_blocked_one"] in page
        assert RESOURCES["delete_blocked"].format(count=4) not in page

    def test_a_reader_of_a_different_resource_does_not_block_it(
            self, staff, db, plan):
        """The count is per resource. Counting church-wide would make the
        first completion anywhere freeze every draft in the church."""
        church = journey(db)
        other = Resource(church_id=church.id, title="Another plan",
                         kind="reading_plan")
        db.session.add(other)
        db.session.flush()
        db.session.add(ResourceSession(
            church_id=church.id, resource_id=other.id, position=1,
            title="Day 1"))
        db.session.commit()
        a_reader(db, other)

        delete(staff, plan)

        assert plan not in resource_rows(db)
        assert other in resource_rows(db)

    def test_another_churchs_reader_does_not_block_it(self, staff, db, plan):
        """Multi-tenant from day one. Two churches can hold resources with
        the same ids, and one church's reading must not decide the other's
        deletes in either direction."""
        other_church = Church(name="Second Church", slug="second")
        db.session.add(other_church)
        db.session.flush()
        person = Person(church_id=other_church.id, first_name="Someone",
                        last_name="Else", stage="member")
        db.session.add(person)
        db.session.flush()
        db.session.add(SessionCompletion(
            church_id=other_church.id, person_id=person.id,
            resource_id=plan.id, session_id=plan.sessions[0].id))
        db.session.commit()

        delete(staff, plan)

        assert plan not in resource_rows(db)


class TestItDeletesWhatNobodyRead:
    """The half-built drafts this exists for."""

    def test_the_resource_goes(self, staff, db, plan):
        response = delete(staff, plan)

        assert plan not in resource_rows(db)
        assert RESOURCES["deleted"].format(title="Known: a five day plan") \
            .encode() in response.data

    def test_its_sessions_go_with_it(self, staff, db, plan):
        delete(staff, plan)

        assert db.session.scalars(db.select(ResourceSession)).all() == []

    def test_its_tags_go_with_it(self, staff, db, plan):
        """Through the cascade rather than by hand, which is worth a test
        because an orphaned tag would keep the deleted plan showing in the
        theme filters."""
        delete(staff, plan)

        assert db.session.scalars(db.select(ResourceTag)).all() == []

    def test_a_published_one_can_still_go(self, staff, db, plan):
        """A plan that is live but that nobody has opened is still only a
        draft in every sense that matters. Forcing archive first would be
        ceremony, since archiving it and deleting it look identical to a
        member either way."""
        plan.status = STATUS_PUBLISHED
        db.session.commit()

        delete(staff, plan)

        assert plan not in resource_rows(db)

    def test_an_archived_one_can_go(self, staff, db, plan):
        """The common case. This is where old resources pile up."""
        plan.status = STATUS_ARCHIVED
        db.session.commit()

        delete(staff, plan)

        assert plan not in resource_rows(db)

    def test_it_leaves_the_rest_of_the_library_alone(self, staff, db, plan):
        church = journey(db)
        keeper = Resource(church_id=church.id, title="Keep me",
                          kind="reading_plan")
        db.session.add(keeper)
        db.session.commit()

        delete(staff, plan)

        assert keeper in resource_rows(db)


class TestTypingTheTitle:
    def test_the_wrong_title_deletes_nothing(self, staff, db, plan):
        response = delete(staff, plan, title="something else")

        assert plan in resource_rows(db)
        assert RESOURCES["delete_wrong_title"].encode() in response.data

    def test_an_empty_box_deletes_nothing(self, staff, db, plan):
        response = delete(staff, plan, title="")

        assert plan in resource_rows(db)
        assert RESOURCES["delete_wrong_title"].encode() in response.data

    def test_case_and_surrounding_space_are_forgiven(self, staff, db, plan):
        """Somebody retyping a title off the screen is confirming that they
        mean it, not sitting a spelling test. A trailing space from a copy
        and paste should not send them round again."""
        delete(staff, plan, title="  known: A FIVE DAY PLAN  ")

        assert plan not in resource_rows(db)

    def test_part_of_the_title_is_not_enough(self, staff, db, plan):
        """"Known" is not "Known: a five day plan".

        A mutation accepting any leading part of the title escaped every
        other test here, because they all typed either the whole thing or
        something unrelated. A prefix is the realistic typo: somebody starts
        typing, their hand slips to Enter, and the plan is gone.
        """
        for prefix in ("K", "Known", "Known: a five"):
            delete(staff, plan, title=prefix)
            assert plan in resource_rows(db), prefix

    def test_more_than_the_title_is_not_enough(self, staff, db, plan):
        delete(staff, plan, title=plan.title + " please")

        assert plan in resource_rows(db)

    def test_a_near_miss_is_not_forgiven(self, staff, db, plan):
        """The point of typing it is to catch the wrong tab open. "Known: a
        five day plan" and "Known: a four day plan" are what that looks
        like."""
        delete(staff, plan, title="Known: a four day plan")

        assert plan in resource_rows(db)


class TestWhoCanDoIt:
    def test_a_member_cannot(self, member, db, plan):
        response = member.post(f"/resources/{plan.id}/delete/", headers=H,
                               data={"confirm_title": plan.title})

        assert response.status_code in (302, 403)
        assert plan in resource_rows(db)

    def test_a_signed_out_visitor_cannot(self, client, db, plan):
        response = client.post(f"/resources/{plan.id}/delete/", headers=H,
                               data={"confirm_title": plan.title})

        assert response.status_code in (302, 401)
        assert plan in resource_rows(db)

    def test_another_churchs_resource_is_not_found(self, staff, db):
        """Not refused, not found. A leader at one church should not be
        able to learn that a resource id exists somewhere else."""
        other = Church(name="Second Church", slug="second")
        db.session.add(other)
        db.session.flush()
        theirs = Resource(church_id=other.id, title="Theirs",
                          kind="reading_plan")
        db.session.add(theirs)
        db.session.commit()

        response = staff.post(f"/resources/{theirs.id}/delete/", headers=H,
                              data={"confirm_title": "Theirs"})

        assert response.status_code == 404
        assert theirs in resource_rows(db)

    def test_a_resource_that_does_not_exist_is_a_404(self, staff):
        response = staff.post("/resources/98765/delete/", headers=H,
                              data={"confirm_title": "Anything"})

        assert response.status_code == 404


class TestItIsLogged:
    """There is no undo and no copy, so the log entry is the only remaining
    description of what was there."""

    def test_an_entry_is_written(self, staff, db, plan):
        delete(staff, plan)

        entry = db.session.scalar(
            db.select(AuditEvent).where(AuditEvent.action == RESOURCE_DELETED))

        assert entry is not None
        assert entry.subject_label == "Known: a five day plan"

    def test_it_says_what_went_with_it(self, staff, db, plan):
        """Nobody can look the resource up afterwards to find out it had
        five sessions."""
        delete(staff, plan)

        entry = db.session.scalar(
            db.select(AuditEvent).where(AuditEvent.action == RESOURCE_DELETED))

        assert "5 sessions" in entry.detail
        assert "Reading plan" in entry.detail

    def test_a_refused_delete_logs_nothing(self, staff, db, plan):
        """A mistyped title is not an event. Logging it would bury the real
        deletions among typos."""
        a_reader(db, plan)
        delete(staff, plan)
        delete(staff, plan, title="wrong")

        assert db.session.scalar(
            db.select(db.func.count(AuditEvent.id))
            .where(AuditEvent.action == RESOURCE_DELETED)) == 0


class TestWhatThePageShows:
    """The rule is printed rather than discovered by pressing something that
    then refuses."""

    def test_the_form_is_offered_when_nobody_has_read_it(self, staff, plan):
        page = staff.get(f"/resources/{plan.id}/", headers=H).data.decode()

        assert RESOURCES["delete_heading"] in page
        assert 'name="confirm_title"' in page
        assert RESOURCES["delete_explain"] in page

    def test_the_reason_replaces_the_form_when_somebody_has(
            self, staff, db, plan):
        a_reader(db, plan)

        page = staff.get(f"/resources/{plan.id}/", headers=H).data.decode()

        assert 'name="confirm_title"' not in page
        assert RESOURCES["delete_blocked_one"] in page

    def test_it_counts_the_readers_in_the_reason(self, staff, db, plan):
        a_reader(db, plan, first="Alicia")
        a_reader(db, plan, first="Mateo")

        page = staff.get(f"/resources/{plan.id}/", headers=H).data.decode()

        assert RESOURCES["delete_blocked"].format(count=2) in page

    def test_the_title_is_not_sitting_in_the_box_to_copy(self, staff, plan):
        """A field you can copy from confirms that you can read, not that
        you meant it."""
        page = staff.get(f"/resources/{plan.id}/", headers=H).data.decode()
        field = page[page.index('name="confirm_title"') - 200:
                     page.index('name="confirm_title"') + 200]

        assert "placeholder" not in field
        assert plan.title not in field

    def test_it_is_folded_away(self, staff, plan):
        """Every other control on this page is reversible. This one should
        not be one tab press from the archive button."""
        page = staff.get(f"/resources/{plan.id}/", headers=H).data.decode()

        assert '<details class="dangerzone"' in page

    def test_the_archived_list_links_to_it(self, staff, db, plan):
        """Where old resources actually pile up."""
        plan.status = STATUS_ARCHIVED
        db.session.commit()

        page = staff.get("/resources/", headers=H).data.decode()

        assert f"/resources/{plan.id}/#delete" in page

    def test_the_archived_list_hides_the_link_when_it_was_read(
            self, staff, db, plan):
        a_reader(db, plan)
        plan.status = STATUS_ARCHIVED
        db.session.commit()

        page = staff.get("/resources/", headers=H).data.decode()

        assert f"/resources/{plan.id}/#delete" not in page

    def test_a_member_never_sees_the_control(self, member, db, plan):
        response = member.get(f"/resources/{plan.id}/", headers=H,
                              follow_redirects=True)

        assert b"confirm_title" not in response.data
