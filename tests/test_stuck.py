"""Increment 3: the stuck engine, next steps, and the contact log.

The engine is the part worth testing hardest, because it is the one feature
here that can be wrong without ever raising an error. A flag that fires on
everyone and a flag that never fires both look like working software.
"""

from datetime import date, timedelta

import pytest

from app.models import (
    STATUS_DONE,
    STATUS_OPEN,
    Church,
    ContactLog,
    NextStep,
    Person,
    PersonEvent,
    User,
)
from app.models.base import utcnow
from app.stages import CONTACT_WINDOW_DAYS
from tests.conftest import JOURNEY_HOST, PASSWORD

STAFF = "pastor@journeychurchsemo.com"


def add_person(db, slug, first, last, stage, days_in_stage, days_since_contact=None):
    church = db.session.scalar(db.select(Church).where(Church.slug == slug))
    person = Person(
        church_id=church.id,
        first_name=first,
        last_name=last,
        stage=stage,
        stage_since=utcnow() - timedelta(days=days_in_stage),
        last_contact_at=(
            None if days_since_contact is None
            else utcnow() - timedelta(days=days_since_contact)
        ),
    )
    db.session.add(person)
    db.session.commit()
    return person


class TestTheFeatureIsSwitchedOff:
    """What the product actually does today.

    Everything else in this file runs against `stuck_on`. This class is the
    only one reading the live configuration, so if somebody turns the feature
    back on these are the tests that fail and tell them to update this file
    rather than the engine quietly disagreeing with the screens.
    """

    def test_no_stage_flags_anybody(self):
        from app.stages import FLAGGING_STAGES, STAGES

        assert FLAGGING_STAGES == ()
        for stage in STAGES:
            assert stage.stuck_after is None, stage.code

    def test_the_switch_agrees(self):
        from app.stages import stuck_enabled

        assert stuck_enabled is False

    def test_nobody_is_stuck_however_long_they_have_been_there(self, db):
        """The property, against the live policy. A Visitor of five years
        with no contact ever is the most flaggable row there is."""
        person = add_person(db, "journey", "Very", "Old", "visitor", 2000, None)

        assert not person.is_stuck
        assert person.stuck_reason is None

    def test_the_cli_says_the_feature_is_off(self, app, db):
        """`flask stuck` printed "Nobody is stuck at The Journey. Everyone
        past their stage's expected time has been contacted within 21 days",
        which describes the rule that was replaced and reads as a clean bill
        of health for a church nobody has checked."""
        add_person(db, "journey", "Very", "Old", "visitor", 2000, None)

        result = app.test_cli_runner().invoke(
            args=["stuck", "--church", "journey"])

        assert result.exit_code == 0
        assert "switched off" in result.output
        assert "Nobody is stuck" not in result.output

    def test_the_query_returns_nothing(self, db):
        from app.models import Church

        add_person(db, "journey", "Very", "Old", "visitor", 2000, None)
        add_person(db, "journey", "Quiet", "Member", "member", 2000, None)
        church = db.session.scalar(
            db.select(Church).where(Church.slug == "journey"))

        assert db.session.scalars(Person.stuck(church.id)).all() == []

    def test_the_page_is_gone(self, staff):
        """A bookmark should say the feature is not here, not show an empty
        list that reads as a church where nobody needs following up."""
        response = staff.get("/people/stuck/", headers={"Host": JOURNEY_HOST})

        assert response.status_code == 404


@pytest.mark.usefixtures("stuck_on")
class TestWhatCountsAsStuck:
    """Which conditions apply is a property of the stage.

    Reworked 2026-12-07. The rule used to be one AND for everybody: past the
    stage's expected days, and no contact inside the window. That meant a
    Visitor who had been a Visitor for two months dropped off the list the
    moment anybody rang them, even though the call had not moved them, and it
    meant no Member could ever be flagged at all.

    Now each stage carries its own policy:

      * Visitor flags on time alone, after 30 days.
      * Member flags after 30 days and only while contact has lapsed.
      * Volunteer, Disciple and Leader never flag.

    The member half needs the silence condition or the list cannot empty: a
    Member only stops being a Member by becoming a Volunteer, so time alone
    would pin every non-serving member to the list forever. Journey has 54
    people; a stage-only rule across all stages once flagged 39 of them.
    """

    def test_a_visitor_past_thirty_days_is_stuck(self, db):
        person = add_person(db, "journey", "Stuck", "Guest", "visitor", 60, None)
        assert person.is_stuck

    def test_a_visitor_is_stuck_even_if_somebody_rang_them_yesterday(self, db):
        """The change. A conversation that did not move them is not a reason
        to stop looking at them, and under the old rule it was."""
        person = add_person(db, "journey", "Talked", "To", "visitor", 60, 1)
        assert not person.is_out_of_contact
        assert person.is_stuck

    def test_a_new_visitor_is_not_stuck(self, db):
        person = add_person(db, "journey", "New", "Guest", "visitor", 5, None)
        assert person.is_out_of_contact
        assert not person.is_stuck

    def test_a_member_nobody_has_spoken_to_is_stuck(self, db):
        """The other half of the change. Members could not be flagged at
        all before."""
        person = add_person(db, "journey", "Quiet", "Member", "member", 400, None)
        assert person.is_stuck

    def test_a_member_who_is_being_pastored_is_not_stuck(self, db):
        """The protection that has to survive the rework. Sitting at Member
        is where the church wants people, so time in stage alone is not a
        problem and a logged conversation clears the flag."""
        person = add_person(db, "journey", "Faithful", "Member", "member", 1200, 3)
        assert person.is_overdue_in_stage
        assert not person.is_stuck

    def test_a_member_inside_thirty_days_is_not_stuck(self, db):
        """Silence alone does not flag a Member. Somebody who joined three
        weeks ago and has not had a call yet is not a failure."""
        person = add_person(db, "journey", "Brand", "New", "member", 20, None)
        assert person.is_out_of_contact
        assert not person.is_stuck

    def test_the_stages_past_member_never_flag(self, db, stuck_on):
        """Somebody volunteering, in a group, or leading is not somebody
        staff need to chase, however long they have been there and however
        long since anybody logged a conversation."""
        never = [s for s in stuck_on.by_code.values() if s.stuck_after is None]
        assert never, "the policy flags every stage, so this proves nothing"
        for stage in never:
            person = add_person(
                db, "journey", "Long", "Timer", stage.code, 5000, None)
            assert not person.is_stuck, stage.code

    def test_every_flagging_stage_can_flag(self, db, stuck_on):
        """Walks the policy rather than naming stages, so adding one to the
        rail cannot leave it silently unexercised.

        A loop rather than a parametrize because the policy now comes from a
        fixture, and parametrize is resolved at collection time, before any
        fixture has run."""
        assert stuck_on.flagging, "nothing to exercise"
        for stage in stuck_on.flagging:
            person = add_person(
                db, "journey", "T", stage.code.title(), stage.code,
                stage.stuck_after + 5, None,
            )
            assert person.is_stuck, stage.code

    def test_the_boundary_is_strictly_past_the_threshold(self, db, stuck_on):
        """Read off the stage rather than typed in, so retiming a stage
        cannot leave this passing against a number nobody uses."""
        assert stuck_on.flagging, "nothing to exercise"
        for stage in stuck_on.flagging:
            days = stage.stuck_after
            exactly = add_person(
                db, "journey", "Exactly", "OnIt", stage.code, days, None)
            assert not exactly.is_stuck, stage.code
            one_more = add_person(
                db, "journey", "One", "Over", stage.code, days + 1, None)
            assert one_more.is_stuck, stage.code

    def test_the_contact_window_boundary_applies_to_members(self, db):
        inside = add_person(
            db, "journey", "Just", "Inside", "member", 400, CONTACT_WINDOW_DAYS
        )
        assert not inside.is_stuck
        outside = add_person(
            db, "journey", "Just", "Outside", "member", 400, CONTACT_WINDOW_DAYS + 1
        )
        assert outside.is_stuck

    def test_the_contact_window_does_not_apply_to_visitors(self, db):
        """The same two people, one stage down, both stuck. If this ever
        starts matching the member case above, the silence condition has
        leaked back out of its branch and across the whole clause."""
        inside = add_person(
            db, "journey", "Vis", "Inside", "visitor", 60, CONTACT_WINDOW_DAYS
        )
        outside = add_person(
            db, "journey", "Vis", "Outside", "visitor", 60, CONTACT_WINDOW_DAYS + 1
        )
        assert inside.is_stuck
        assert outside.is_stuck


@pytest.mark.usefixtures("stuck_on")
class TestThePolicyItself:
    """The numbers the engine tests run under, pinned.

    Every other test here reads the threshold off the stage, which is right:
    retiming a stage should extend those tests rather than break them. The
    cost is that none of them notices if the number itself changes, so this
    is the one place that names it.

    These numbers are `WAS_LIVE`, not the live policy, which flags nobody and
    is pinned by `TestTheFeatureIsSwitchedOff`. They are what the engine is
    proven against and the shape the replacement has to beat, so changing
    them is a decision about the test bed, not about the product."""

    def test_a_visitor_flags_after_thirty_days_on_time_alone(self, stuck_on):
        visitor = stuck_on.by_code["visitor"]

        assert visitor.stuck_after == 30
        assert visitor.stuck_needs_silence is False

    def test_a_member_flags_after_thirty_days_and_only_while_quiet(
        self, stuck_on
    ):
        member = stuck_on.by_code["member"]

        assert member.stuck_after == 30
        assert member.stuck_needs_silence is True

    def test_nothing_past_member_flags_at_all(self, stuck_on):
        for code in ("volunteer", "disciple", "leader"):
            assert stuck_on.by_code[code].stuck_after is None, code


@pytest.mark.usefixtures("stuck_on")
class TestChildrenAreNeverStuck:
    """A five year old is not somebody staff failed to follow up with.

    Parents add their own children from the app, so without this every
    family that signs up puts its kids on the follow-up list a few weeks
    later. The SQL and the property both have to exclude them, or they
    disagree and the dashboard count stops matching the list.
    """

    def test_the_property_says_no(self, db):
        child = add_person(db, "journey", "Small", "Child", "visitor", 5000, None)
        child.is_child = True
        db.session.commit()

        assert not child.is_stuck

    def test_the_query_agrees(self, db):
        child = add_person(db, "journey", "Small", "Child", "visitor", 5000, None)
        child.is_child = True
        db.session.commit()

        listed = {p.id for p in db.session.scalars(Person.stuck(child.church_id))}

        assert child.id not in listed

    def test_a_child_on_a_member_record_is_also_excluded(self, db):
        """Children inherit their family's stage, so they turn up on Member
        rows too, and Member is newly able to flag."""
        child = add_person(db, "journey", "Small", "Child", "member", 5000, None)
        child.is_child = True
        db.session.commit()

        assert not child.is_stuck


@pytest.mark.usefixtures("stuck_on")
class TestWhyTheyAreListed:
    """The reason has to name the condition that actually flagged them."""

    def test_a_visitor_reason_does_not_mention_contact(self, db):
        """Quoting contact history at a pastor reads as the reason they are
        listed, and sends somebody to log a call that will not clear it."""
        person = add_person(db, "journey", "Vis", "Itor", "visitor", 60, 1)

        assert person.stuck_reason == "60 days as a Visitor"

    def test_a_member_reason_names_the_silence(self, db):
        person = add_person(db, "journey", "Mem", "Ber", "member", 400, 30)

        assert person.stuck_reason == "400 days as a Member, no contact in 30 days"

    def test_a_member_never_contacted_says_so(self, db):
        person = add_person(db, "journey", "Mem", "Ber", "member", 400, None)

        assert person.stuck_reason == "400 days as a Member, never contacted"

    def test_somebody_who_is_not_stuck_has_no_reason(self, db):
        person = add_person(db, "journey", "Fine", "Member", "member", 400, 2)

        assert person.stuck_reason is None


@pytest.mark.usefixtures("stuck_on")
class TestTheQueryMatchesTheProperty:
    """The SQL and the Python must agree, or the dashboard lies."""

    def test_every_person_agrees(self, db):
        add_person(db, "journey", "A", "Stuck", "visitor", 60, None)
        add_person(db, "journey", "B", "Contacted", "visitor", 60, 3)
        add_person(db, "journey", "C", "Fresh", "visitor", 2, None)
        add_person(db, "journey", "D", "Member", "member", 2000, None)
        # A migrated ex-Attender: Visitor with a stage clock running since
        # long before the stage was retired, and nobody has called. This row
        # was an Attender far past a 90 day limit, which only meant anything
        # while there were two transitional stages with two limits. What it
        # covers now is the shape the retirement migration actually produces,
        # since that migration moves people across and leaves stage_since
        # alone on purpose.
        add_person(db, "journey", "E", "Longstanding", "visitor", 200, None)

        church = db.session.scalar(db.select(Church).where(Church.slug == "journey"))
        by_query = {p.id for p in db.session.scalars(Person.stuck(church.id))}
        by_property = {
            p.id
            for p in db.session.scalars(Person.for_church(church.id))
            if p.is_stuck
        }
        assert by_query == by_property

    def test_the_count_matches_the_list(self, db):
        for i in range(4):
            add_person(db, "journey", f"P{i}", "Stuck", "visitor", 60, None)
        church = db.session.scalar(db.select(Church).where(Church.slug == "journey"))
        assert Person.stuck_count(church.id) == len(
            db.session.scalars(Person.stuck(church.id)).all()
        )

    def test_archived_people_never_flag(self, db):
        person = add_person(db, "journey", "Gone", "Away", "visitor", 60, None)
        church = person.church_id
        assert Person.stuck_count(church) == 1
        person.is_archived = True
        db.session.commit()
        assert Person.stuck_count(church) == 0

    def test_the_flag_is_scoped_to_one_church(self, db):
        add_person(db, "journey", "J", "Stuck", "visitor", 60, None)
        add_person(db, "riverbend", "R", "Stuck", "visitor", 60, None)
        journey = db.session.scalar(db.select(Church).where(Church.slug == "journey"))
        riverbend = db.session.scalar(db.select(Church).where(Church.slug == "riverbend"))
        assert Person.stuck_count(journey.id) == 1
        assert Person.stuck_count(riverbend.id) == 1
        assert {p.first_name for p in db.session.scalars(Person.stuck(journey.id))} == {"J"}


@pytest.mark.usefixtures("stuck_on")
class TestLoggingContactClearsTheFlag:
    """Log the call, watch the flag clear. On the stages where that is true.

    It is true on Member, where silence is what flagged them. It is not true
    on Visitor any more, and `test_it_does_not_clear_a_visitor` below is the
    other half of this class: a Visitor leaves the list by moving, not by
    being rung.
    """

    def test_end_to_end(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "member", 400, None)
        assert person.is_stuck

        staff.post(
            f"/people/{person.id}/contact/",
            data={"method": "call", "summary": "Called after service."},
            headers={"Host": JOURNEY_HOST},
        )
        db.session.refresh(person)
        assert not person.is_stuck
        assert person.days_since_contact == 0

    def test_it_does_not_clear_a_visitor(self, db, staff):
        """The consequence of dropping the contact condition on Visitor, kept
        here deliberately rather than discovered on a Sunday. Somebody who
        has been a Visitor for two months is still stuck after the call,
        because the call did not move them."""
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)

        staff.post(
            f"/people/{person.id}/contact/",
            data={"method": "call", "summary": "Called after service."},
            headers={"Host": JOURNEY_HOST},
        )
        db.session.refresh(person)

        assert person.days_since_contact == 0
        assert person.is_stuck

    def test_moving_a_visitor_on_clears_it(self, db, staff):
        """What does clear a Visitor, and therefore what the list is asking
        staff to do."""
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        assert person.is_stuck

        person.stage = "member"
        person.stage_since = utcnow()
        db.session.commit()

        assert not person.is_stuck

    def test_a_note_does_not_clear_the_flag(self, db, staff):
        """Writing that someone should be called is not calling them."""
        person = add_person(db, "journey", "Marcus", "Webb", "member", 400, None)
        staff.post(
            f"/people/{person.id}/note/",
            data={"body": "Should call Marcus this week."},
            headers={"Host": JOURNEY_HOST},
        )
        db.session.refresh(person)
        assert person.last_contact_at is None
        assert person.is_stuck

    def test_contact_lands_on_the_timeline_and_the_log(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        staff.post(
            f"/people/{person.id}/contact/",
            data={"method": "text", "summary": "Texted about the lunch."},
            headers={"Host": JOURNEY_HOST},
        )
        contacts = db.session.scalars(
            ContactLog.for_person(person.church_id, person.id)
        ).all()
        assert len(contacts) == 1
        assert contacts[0].method == "text"
        assert contacts[0].logged_by_name == "Pastor Reed"

        events = db.session.scalars(
            PersonEvent.for_person(person.church_id, person.id)
        ).all()
        assert any(e.kind == "contact" for e in events)

    def test_an_unknown_method_is_rejected(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        r = staff.post(
            f"/people/{person.id}/contact/",
            data={"method": "telepathy", "summary": "hi"},
            headers={"Host": JOURNEY_HOST},
        )
        assert r.status_code == 400
        db.session.refresh(person)
        assert person.is_stuck

    def test_an_empty_summary_logs_nothing(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        staff.post(
            f"/people/{person.id}/contact/",
            data={"method": "call", "summary": "  "},
            headers={"Host": JOURNEY_HOST},
        )
        db.session.refresh(person)
        assert person.last_contact_at is None

    def test_last_contact_only_moves_forward(self, db, staff):
        """Backfilling an old call must not make someone look freshly contacted."""
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, 2)
        recent = person.last_contact_at

        older = ContactLog(
            church_id=person.church_id,
            person_id=person.id,
            method="call",
            summary="An older call, entered late",
            occurred_at=utcnow() - timedelta(days=90),
        )
        db.session.add(older)
        db.session.commit()
        db.session.refresh(person)
        assert person.last_contact_at == recent

    def test_contact_cannot_be_logged_across_churches(self, db, staff):
        stranger = add_person(db, "riverbend", "Other", "Person", "visitor", 60, None)
        r = staff.post(
            f"/people/{stranger.id}/contact/",
            data={"method": "call", "summary": "should not land"},
            headers={"Host": JOURNEY_HOST},
        )
        assert r.status_code == 404
        db.session.refresh(stranger)
        assert stranger.last_contact_at is None


@pytest.mark.usefixtures("stuck_on")
class TestDenormalizedColumnStaysHonest:
    def test_recompute_rebuilds_from_the_log(self, app, db):
        person = add_person(db, "journey", "Drift", "Case", "visitor", 60, None)
        when = utcnow() - timedelta(days=4)
        db.session.add(
            ContactLog(
                church_id=person.church_id,
                person_id=person.id,
                method="call",
                summary="Logged directly, bypassing the route",
                occurred_at=when,
            )
        )
        db.session.commit()
        assert person.last_contact_at is None  # drifted

        result = app.test_cli_runner().invoke(
            args=["recompute-contact", "--church", "journey"]
        )
        assert result.exit_code == 0
        db.session.expire_all()
        rebuilt = Person.get_for_church(person.church_id, person.id)
        assert rebuilt.last_contact_at is not None
        assert abs((rebuilt.last_contact_at - when).total_seconds()) < 2

    def test_recompute_clears_a_value_with_no_log_behind_it(self, app, db):
        person = add_person(db, "journey", "Phantom", "Contact", "visitor", 60, 3)
        assert person.last_contact_at is not None

        app.test_cli_runner().invoke(args=["recompute-contact", "--church", "journey"])
        db.session.expire_all()
        rebuilt = Person.get_for_church(person.church_id, person.id)
        assert rebuilt.last_contact_at is None


@pytest.mark.usefixtures("stuck_on")
class TestNextSteps:
    def _staff_user(self, db):
        return db.session.scalar(
            db.select(User).where(User.email == STAFF, User.role == "staff")
        )

    def test_assigning_a_step_records_an_owner(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        owner = self._staff_user(db)

        staff.post(
            f"/people/{person.id}/step/",
            data={"title": "Invite to the lunch", "owner_user_id": owner.id,
                  "due_on": (date.today() + timedelta(days=7)).isoformat()},
            headers={"Host": JOURNEY_HOST},
        )
        steps = db.session.scalars(
            NextStep.open_for_person(person.church_id, person.id)
        ).all()
        assert len(steps) == 1
        assert steps[0].owner_name == "Pastor Reed"
        assert steps[0].status == STATUS_OPEN

    def test_a_step_can_be_left_unassigned(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        staff.post(
            f"/people/{person.id}/step/",
            data={"title": "Someone should invite him", "owner_user_id": ""},
            headers={"Host": JOURNEY_HOST},
        )
        step = db.session.scalars(
            NextStep.open_for_person(person.church_id, person.id)
        ).one()
        assert step.owner_user_id is None

    def test_an_owner_from_another_church_is_refused(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        foreign = db.session.scalar(
            db.select(User).where(User.name == "Other Pastor")
        )
        r = staff.post(
            f"/people/{person.id}/step/",
            data={"title": "x", "owner_user_id": foreign.id},
            headers={"Host": JOURNEY_HOST},
        )
        assert r.status_code == 400
        assert db.session.scalars(
            NextStep.open_for_person(person.church_id, person.id)
        ).all() == []

    def test_an_empty_title_assigns_nothing(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        staff.post(
            f"/people/{person.id}/step/",
            data={"title": "   "},
            headers={"Host": JOURNEY_HOST},
        )
        assert db.session.scalars(
            NextStep.open_for_person(person.church_id, person.id)
        ).all() == []

    def test_a_bad_date_is_refused(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        r = staff.post(
            f"/people/{person.id}/step/",
            data={"title": "x", "due_on": "next tuesday"},
            headers={"Host": JOURNEY_HOST},
        )
        assert r.status_code == 400

    def test_closing_a_step_takes_it_off_the_open_list(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        staff.post(
            f"/people/{person.id}/step/",
            data={"title": "Invite to the lunch"},
            headers={"Host": JOURNEY_HOST},
        )
        step = db.session.scalars(
            NextStep.open_for_person(person.church_id, person.id)
        ).one()

        staff.post(
            f"/people/{person.id}/step/{step.id}/close/",
            data={"status": STATUS_DONE},
            headers={"Host": JOURNEY_HOST},
        )
        db.session.refresh(step)
        assert step.status == STATUS_DONE
        assert step.completed_at is not None
        assert db.session.scalars(
            NextStep.open_for_person(person.church_id, person.id)
        ).all() == []

    def test_a_step_from_another_church_cannot_be_closed(self, db, staff):
        stranger = add_person(db, "riverbend", "Other", "Person", "visitor", 60, None)
        step = NextStep(
            church_id=stranger.church_id,
            person_id=stranger.id,
            title="Theirs, not ours",
        )
        db.session.add(step)
        db.session.commit()

        r = staff.post(
            f"/people/{stranger.id}/step/{step.id}/close/",
            data={"status": STATUS_DONE},
            headers={"Host": JOURNEY_HOST},
        )
        assert r.status_code == 404
        db.session.refresh(step)
        assert step.status == STATUS_OPEN

    def test_overdue_is_computed_from_the_due_date(self, db):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        past = NextStep(
            church_id=person.church_id, person_id=person.id, title="Late",
            due_on=date.today() - timedelta(days=3),
        )
        future = NextStep(
            church_id=person.church_id, person_id=person.id, title="Soon",
            due_on=date.today() + timedelta(days=3),
        )
        undated = NextStep(
            church_id=person.church_id, person_id=person.id, title="Someday"
        )
        db.session.add_all([past, future, undated])
        db.session.commit()

        assert past.is_overdue
        assert not future.is_overdue
        assert not undated.is_overdue

    def test_a_closed_step_is_never_overdue(self, db):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        step = NextStep(
            church_id=person.church_id, person_id=person.id, title="Late",
            due_on=date.today() - timedelta(days=10),
        )
        db.session.add(step)
        db.session.commit()
        assert step.is_overdue

        step.close()
        db.session.commit()
        assert not step.is_overdue


@pytest.mark.usefixtures("stuck_on")
class TestOwnership:
    def test_taking_ownership(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        owner = db.session.scalar(
            db.select(User).where(User.email == STAFF, User.role == "staff")
        )
        staff.post(
            f"/people/{person.id}/owner/",
            data={"owner_user_id": owner.id},
            headers={"Host": JOURNEY_HOST},
        )
        db.session.refresh(person)
        assert person.owner_name == "Pastor Reed"

    def test_releasing_ownership(self, db, staff):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        owner = db.session.scalar(
            db.select(User).where(User.email == STAFF, User.role == "staff")
        )
        person.owner_user_id, person.owner_name = owner.id, owner.name
        db.session.commit()

        staff.post(
            f"/people/{person.id}/owner/",
            data={"owner_user_id": ""},
            headers={"Host": JOURNEY_HOST},
        )
        db.session.refresh(person)
        assert person.owner_user_id is None

    def test_unowned_count(self, db):
        person = add_person(db, "journey", "Marcus", "Webb", "visitor", 60, None)
        add_person(db, "journey", "Dana", "Webb", "member", 400, 5)
        church = person.church_id
        assert Person.unowned_count(church) == 2

        owner = db.session.scalar(db.select(User).where(User.role == "staff"))
        person.owner_user_id = owner.id
        db.session.commit()
        assert Person.unowned_count(church) == 1


@pytest.mark.usefixtures("stuck_on")
class TestDashboard:
    def test_the_flagged_card_shows_stuck_people(self, db, staff):
        add_person(db, "journey", "Camila", "Reyes", "visitor", 60, None)
        r = staff.get("/", headers={"Host": JOURNEY_HOST})
        assert b"Camila" in r.data
        assert b"Needs a person" in r.data

    def test_the_card_says_so_when_nobody_is_stuck(self, db, staff):
        """A recently contacted Visitor used to be the empty case and is now
        stuck, because a call that does not move somebody is not a reason to
        stop looking at them. A pastored Member is the empty case now."""
        add_person(db, "journey", "Fine", "Person", "member", 400, 2)
        r = staff.get("/", headers={"Host": JOURNEY_HOST})
        assert b"Nobody is stuck" in r.data

    def test_members_never_see_the_flagged_card(self, db, member):
        add_person(db, "journey", "Camila", "Reyes", "visitor", 60, None)
        r = member.get("/", headers={"Host": JOURNEY_HOST})
        assert b"Needs a person" not in r.data

    def test_the_stuck_page_works_while_the_policy_is_on(self, db, staff):
        """The page the redesign will revive.

        Added because a mutation showed nothing exercised this route under a
        live policy: the only other route test here is the 403, which the
        decorator answers before the view body runs, so the 404 guard could
        have fired on everybody unnoticed.
        """
        add_person(db, "journey", "Camila", "Reyes", "visitor", 60, None)
        r = staff.get("/people/stuck/", headers={"Host": JOURNEY_HOST})

        assert r.status_code == 200
        assert b"Camila" in r.data

    def test_the_stuck_page_requires_a_leader(self, member):
        assert member.get("/people/stuck/", headers={"Host": JOURNEY_HOST}).status_code == 403

    def test_contacted_in_the_last_week(self, db):
        person = add_person(db, "journey", "Recent", "Contact", "member", 400, 3)
        add_person(db, "journey", "Old", "Contact", "member", 400, 40)
        assert Person.contacted_since(person.church_id, 7) == 1


@pytest.mark.usefixtures("stuck_on")
class TestTheBoundaryIsTheSameInBothPlaces:
    """The one-day window where the SQL and the property disagreed.

    `days_in_stage` truncates, so `days > 90` needs 91 whole days. The SQL
    asked for `stage_since < now - 90 days`, true from 90 days and one second.
    In between, the dashboard listed somebody the record said was fine and
    rendered "None" where the reason belonged.

    The original invariant test passed because every fixture sat far from the
    boundary. These sit on it.
    """

    def test_they_agree_across_the_whole_boundary(self, db, stuck_on):
        """Swept per transitional stage rather than for one named stage.

        This read STAGE_BY_CODE["attender"] until that stage was retired.
        Naming a stage was the mistake: the test is about any stage that can
        flag, and walking FLAGGING_STAGES means the next stage change extends
        the sweep instead of breaking it.
        """
        assert stuck_on.flagging, "nothing left that can flag"
        for stage in stuck_on.flagging:
            limit = stage.stuck_after
            for hours in range(limit * 24 - 6, limit * 24 + 54, 3):
                person = add_person(
                    db, "journey", f"H{stage.code}{hours}", "Boundary",
                    stage.code, 0, None
                )
                person.stage_since = utcnow() - timedelta(hours=hours)
                db.session.commit()

                church = person.church_id
                in_query = person.id in {
                    p.id for p in db.session.scalars(Person.stuck(church))
                }
                assert in_query == person.is_stuck, (
                    f"{stage.code} at {hours}h: query said {in_query}, "
                    f"property said {person.is_stuck}"
                )

    def test_they_agree_across_the_contact_window_boundary(self, db, stuck_on):
        """The same bug on the other side of the AND.

        Fixed for stage_since first, and this swept it up: Sam Hartley in the
        real roster sat exactly 21 days past contact, where the SQL said stuck
        and the property said fine.

        Swept on a stage that needs silence, because that is now the only
        place the contact window can decide anything. On Visitor it is not
        consulted at all, which `TestWhatCountsAsStuck` covers directly.
        """
        silent_stages = [
            s for s in stuck_on.flagging if s.stuck_needs_silence]
        assert silent_stages, "no stage consults the contact window any more"
        code = silent_stages[0].code
        for hours in range(CONTACT_WINDOW_DAYS * 24 - 6, CONTACT_WINDOW_DAYS * 24 + 54, 3):
            person = add_person(
                db, "journey", f"C{hours}", "Window", code,
                300, None
            )
            person.last_contact_at = utcnow() - timedelta(hours=hours)
            db.session.commit()

            church = person.church_id
            in_query = person.id in {
                p.id for p in db.session.scalars(Person.stuck(church))
            }
            assert in_query == person.is_stuck, (
                f"{hours}h since contact: query said {in_query}, "
                f"property said {person.is_stuck}"
            )

    def test_a_flagged_person_always_has_a_reason(self, db, stuck_on):
        """The card rendered "None" for anyone caught in the gap."""
        stage = stuck_on.flagging[0]
        limit = stage.stuck_after
        for hours in (limit * 24, limit * 24 + 1, limit * 24 + 25):
            person = add_person(
                db, "journey", f"R{hours}", "Reason", stage.code,
                0, None
            )
            person.stage_since = utcnow() - timedelta(hours=hours)
            db.session.commit()

        for person in db.session.scalars(Person.stuck(person.church_id)):
            assert person.stuck_reason is not None
