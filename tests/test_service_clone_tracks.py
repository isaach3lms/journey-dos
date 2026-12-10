"""Cloning a service that has more than two strands.

**The incident.** 2026-12-07. Cloning a Sunday onto a date in January
returned "Something broke on our end" every time, for every service the
church had. The date was a red herring; so was January.

`Service.next_track_position` read `self.tracks`. `add_track` builds a row
with `service_id=...` and flushes it rather than appending it to that
collection, so the relationship never changed. Two calls inside one request
read the same stale list, returned the same number, and the second insert
died on the (service_id, position) unique index.

`copy_plan` makes exactly those calls. A copy starts with its main strand, so
a source with two strands needed one new one and worked, and a source with
three needed two and did not. Every test in `test_service_clone.py` used a
single-strand fixture, so thirty of them passed against a feature that was
broken for anybody who had added a Kids plan and a Prayer plan.

**The lesson worth keeping.** The bug was one call deep in a helper and only
appeared on the second call within a request. A fixture that builds the
smallest possible subject cannot see it. These tests build the shape a church
actually has.
"""

from datetime import datetime, timezone

import pytest

from app.models import (Church, Service, ServiceItem, ServiceNeed, ServiceType,
                        Team, TeamPosition)
from app.models.service import ServiceTypeNeed, add_track
from tests.conftest import JOURNEY_HOST

H = {"Host": JOURNEY_HOST}
DECEMBER = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
JANUARY = "2027-01-03"


def journey(db):
    church = db.session.scalar(db.select(Church).where(Church.slug == "journey"))
    church.timezone = "America/Chicago"
    return church


def sunday(db, church, kind=None, name="Sunday 9:00"):
    service = Service(church_id=church.id, name=name,
                      service_type_id=kind.id if kind else None,
                      starts_at=DECEMBER)
    db.session.add(service)
    db.session.commit()
    return service


def clone(staff, service, date=JANUARY, time="09:00"):
    return staff.post(f"/services/{service.id}/clone/",
                      data={"date": date, "time": time},
                      headers=H, follow_redirects=False)


def the_copy(db):
    return db.session.scalars(
        db.select(Service).where(
            Service.starts_at > datetime(2027, 1, 1, tzinfo=timezone.utc))
    ).one()


class TestHowManyStrandsItHas:
    """Walked one at a time, because the failure started at the second new
    strand and a test that only ever creates one cannot see it."""

    @pytest.mark.parametrize("extra", [0, 1, 2, 3, 6])
    def test_a_service_with_any_number_of_strands_clones(self, db, staff, extra):
        church = journey(db)
        service = sunday(db, church)
        for n in range(extra):
            add_track(service, None, name=f"Strand {n}")
            db.session.commit()

        response = clone(staff, service)

        assert response.status_code in (302, 303), (
            f"{extra} extra strands returned {response.status_code}")

    def test_every_strand_lands_on_the_copy(self, db, staff):
        church = journey(db)
        service = sunday(db, church)
        for name in ("Kids", "Prayer", "Youth"):
            add_track(service, None, name=name)
            db.session.commit()

        clone(staff, service)

        names = {(t.name or "") for t in the_copy(db).tracks}
        assert {"Kids", "Prayer", "Youth"} <= names

    def test_their_positions_are_distinct(self, db, staff):
        """The unique index the 500 came from, asserted as the property it
        protects rather than waiting for a database to complain. SQLite in
        these tests does enforce this one, but saying it here names what
        went wrong."""
        church = journey(db)
        service = sunday(db, church)
        for name in ("Kids", "Prayer", "Youth"):
            add_track(service, None, name=name)
            db.session.commit()

        clone(staff, service)

        positions = [t.position for t in the_copy(db).tracks]
        assert len(positions) == len(set(positions)), positions


class TestTwoTracksInOneRequest:
    """The helper, directly. `copy_plan` is one caller; anything else that
    adds two strands before committing would have hit the same thing."""

    def test_positions_do_not_collide(self, db):
        church = journey(db)
        service = sunday(db, church)

        first = add_track(service, None, name="One")
        second = add_track(service, None, name="Two")
        db.session.commit()

        assert first.position != second.position

    def test_a_third_in_the_same_request_still_does_not(self, db):
        church = journey(db)
        service = sunday(db, church)

        made = [add_track(service, None, name=f"S{n}") for n in range(3)]
        db.session.commit()

        positions = [t.position for t in made]
        assert len(set(positions)) == 3, positions


class TestWhereTheRolesComeFrom:
    """The clone form promises "the roles this service needs"."""

    def _vocals(self, db, church):
        team = Team(church_id=church.id, name="Band")
        db.session.add(team)
        db.session.flush()
        position = TeamPosition(church_id=church.id, team_id=team.id,
                                name="Vocals")
        db.session.add(position)
        db.session.flush()
        return position

    def test_a_new_strand_takes_the_sources_roles_not_the_types(self, db, staff):
        """This Sunday wanted four vocalists and the type's default is one.
        The copy used to say one, because the strand was created from the
        type first and `copy_plan` only fills a strand that has no roles
        yet."""
        church = journey(db)
        kind = ServiceType(church_id=church.id, name="Sunday Morning")
        db.session.add(kind)
        db.session.flush()
        position = self._vocals(db, church)
        db.session.add(ServiceTypeNeed(church_id=church.id,
                                       service_type_id=kind.id,
                                       position_id=position.id, wanted=1))
        service = sunday(db, church, kind)

        kids = add_track(service, kind, name="Kids")
        db.session.commit()
        for need in list(kids.needs):
            db.session.delete(need)
        db.session.flush()
        db.session.add(ServiceNeed(church_id=church.id, service_id=service.id,
                                   track_id=kids.id, position_id=position.id,
                                   position_name="Vocals", wanted=4))
        db.session.commit()

        clone(staff, service)

        copied = the_copy(db).track_named("Kids")
        assert [n.wanted for n in copied.needs] == [4]

    def test_a_new_strand_does_not_inherit_the_types_running_order(
            self, db, staff):
        """A clone copies the Sunday, not the type. The type's items used to
        be created and then deleted a moment later, which was waste rather
        than a bug, but anything the delete missed would have been wrong."""
        from app.models import ServiceTemplateItem

        church = journey(db)
        kind = ServiceType(church_id=church.id, name="Sunday Morning")
        db.session.add(kind)
        db.session.flush()
        db.session.add(ServiceTemplateItem(
            church_id=church.id, service_type_id=kind.id, position=1,
            kind="element", title="From The Type", minutes=5))
        service = sunday(db, church, kind)

        kids = add_track(service, kind, name="Kids", fill=False)
        db.session.flush()
        db.session.add(ServiceItem(church_id=church.id, service_id=service.id,
                                   track_id=kids.id, position=1,
                                   kind="element", title="From The Sunday",
                                   minutes=3))
        db.session.commit()

        clone(staff, service)

        titles = [i.title for i in the_copy(db).track_named("Kids").items]
        assert titles == ["From The Sunday"]


class TestTheSiblingHelpers:
    """The same shape, swept after the incident.

    `next_track_position` was not the only helper reading a relationship to
    pick the next number. `ServiceTrack.next_position` and
    `Resource.next_position` (tested in test_resources.py) did the same, over
    collections whose rows are also built with a foreign key rather than
    appended, and both are guarded by a unique index.

    Neither was a live bug, because each is called once per request. Both are
    one bulk-add route away from being the December 7 outage again, so they
    now query the database. These tests are what stops the next person
    putting the collection read back.
    """

    def test_two_item_positions_in_one_request_do_not_collide(self, db):
        church = journey(db)
        service = sunday(db, church)
        track = add_track(service, None, name="Main", fill=False)
        db.session.flush()

        first = track.next_position()
        db.session.add(ServiceItem(
            church_id=church.id, service_id=service.id, track_id=track.id,
            position=first, kind="element", title="One", minutes=5))
        db.session.flush()

        assert track.next_position() == first + 1

    def test_adding_two_lines_back_to_back_survives(self, db):
        """What a bulk-add route would do. Reading the collection made the
        second insert die on the (track_id, position) unique index, which is
        exactly how cloning failed."""
        church = journey(db)
        service = sunday(db, church)
        track = add_track(service, None, name="Main", fill=False)
        db.session.flush()

        for title in ("One", "Two", "Three"):
            db.session.add(ServiceItem(
                church_id=church.id, service_id=service.id, track_id=track.id,
                position=track.next_position(), kind="element", title=title,
                minutes=5))
            db.session.flush()
        db.session.commit()

        assert [i.position for i in track.items] == [1, 2, 3]
        assert [i.title for i in track.items] == ["One", "Two", "Three"]

    def test_each_strand_numbers_from_its_own_lines(self, db):
        """The Kids plan starts at 1, not at wherever the main service ended.

        Added because a mutation swapping the track filter for a church-wide
        one escaped: no test had two strands carrying lines, so a helper that
        ignored the strand entirely looked correct. It would not crash, which
        is worse. The Kids plan's first line would land at position 9 behind
        a main service with eight, leaving gaps that every reorder then has
        to clean up.
        """
        church = journey(db)
        service = sunday(db, church)
        main = add_track(service, None, name="Main", fill=False)
        kids = add_track(service, None, name="Kids", fill=False)
        db.session.flush()

        for title in ("One", "Two", "Three"):
            db.session.add(ServiceItem(
                church_id=church.id, service_id=service.id, track_id=main.id,
                position=main.next_position(), kind="element", title=title,
                minutes=5))
            db.session.flush()
        db.session.commit()

        assert main.next_position() == 4
        assert kids.next_position() == 1
