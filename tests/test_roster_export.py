"""The roster as a CSV file.

Three things here are worth more than the rest, because each one is a way
the file can be wrong while looking right:

- `TestItRoundTrips`. The first eight columns are the importer's, so export,
  edit in a spreadsheet, re-import is a supported workflow. The export and
  the importer live in different modules and nothing else would notice them
  drifting apart.
- `TestASpreadsheetCannotBeTrickedByIt`. A cell beginning `=` runs as a
  formula when somebody opens the file, and connect cards mean a visitor can
  put text into this export.
- `TestWhatItLeavesOut`. Archived people, and other churches' people.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta, timezone

import pytest

from app.content import PEOPLE
from app.models import AuditEvent, Church, Household, Person
from app.models.audit import ROSTER_EXPORTED
from app.roster_export import (
    COLUMNS,
    IMPORT_COLUMNS,
    guard,
    strip_formula_guard,
)
from tests.conftest import JOURNEY_HOST

H = {"Host": JOURNEY_HOST}


def journey(db):
    return db.session.scalar(db.select(Church).where(Church.slug == "journey"))


def add(db, church, first, last, **kwargs):
    person = Person(church_id=church.id, first_name=first, last_name=last,
                    stage=kwargs.pop("stage", "member"), **kwargs)
    db.session.add(person)
    db.session.commit()
    return person


def rows(response):
    """The file as a reader will parse it, header included."""
    text = response.data.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text)))


def dicts(response):
    text = response.data.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def fetch(client, **params):
    return client.get("/people/export.csv", headers=H, query_string=params)


class TestTheFileItself:
    def test_it_downloads_rather_than_renders(self, staff, db):
        response = fetch(staff)

        assert response.status_code == 200
        assert response.mimetype == "text/csv"
        assert "attachment;" in response.headers["Content-Disposition"]

    def test_the_filename_carries_the_church_and_the_date(self, staff, db):
        """The second export of the day otherwise lands as "roster (1).csv"
        and nobody can tell which Sunday it was."""
        disposition = fetch(staff).headers["Content-Disposition"]

        assert "The Journey" in disposition
        assert date.today().isoformat() in disposition
        assert disposition.endswith('.csv"')

    def test_a_filtered_export_says_so_in_the_filename(self, staff, db):
        disposition = fetch(staff, stage="visitor").headers["Content-Disposition"]

        assert "Visitor" in disposition

    def test_it_is_not_cached(self, staff, db):
        """Every email, phone and address in the church, in one response."""
        headers = fetch(staff).headers

        assert "no-store" in headers["Cache-Control"]
        assert "private" in headers["Cache-Control"]

    def test_it_starts_with_a_byte_order_mark(self, staff, db):
        """Without it, Excel on Windows reads the file as the system
        codepage and a roster with one accented surname opens full of
        mojibake, which looks like the church's data is broken."""
        assert fetch(staff).data.startswith(b"\xef\xbb\xbf")

    def test_an_accented_name_survives_the_round_trip(self, staff, db):
        add(db, journey(db), "Begoña", "Ibáñez")

        names = [r["last_name"] for r in dicts(fetch(staff))]

        assert "Ibáñez" in names

    def test_the_lines_end_the_way_a_spreadsheet_expects(self, staff, db):
        r"""RFC 4180 says \r\n. Left to Python's default the file opens as
        one long row for about half the people who will open it."""
        body = fetch(staff).data

        assert b"\r\n" in body
        assert b"\n" not in body.replace(b"\r\n", b"")

    def test_an_empty_roster_still_has_its_header(self, staff, db):
        """A church on its first Sunday. A zero byte file reads as a broken
        button rather than an empty roster."""
        for person in db.session.scalars(db.select(Person)).all():
            db.session.delete(person)
        db.session.commit()

        parsed = rows(fetch(staff))

        assert parsed[0] == list(COLUMNS)
        assert len(parsed) == 1


class TestItRoundTrips:
    """Export, edit in a spreadsheet, re-import.

    The promise this file exists for. A church that has to fix 200 phone
    numbers does it in Excel rather than 200 times in a browser, and the
    only thing holding that together is that these columns match the ones
    `flask import-people` reads.
    """

    def test_the_first_columns_are_the_importers_in_its_order(self):
        """Pinned by name and position. The importer takes columns by name
        so a reorder would not fail loudly, it would just stop being a
        round trip, and nobody would notice until a church tried it."""
        assert IMPORT_COLUMNS == (
            "first_name", "last_name", "email", "phone", "stage",
            "household", "first_seen_on", "last_contact_on",
        )
        assert COLUMNS[:len(IMPORT_COLUMNS)] == IMPORT_COLUMNS

    def test_the_importer_still_reads_every_one_of_them(self):
        """Reads the importer's source rather than trusting the list above.

        The two live in different modules, so the failure mode is somebody
        renaming a column in `flask import-people` and this file silently
        producing something that no longer imports.
        """
        import pathlib

        source = pathlib.Path("app/cli.py").read_text()
        start = source.index("def import_people")
        body = source[start:start + 6000]

        for column in IMPORT_COLUMNS:
            assert f'"{column}"' in body, column

    def test_a_date_goes_out_in_the_form_the_importer_parses(self, staff, db):
        add(db, journey(db), "Camila", "Reyes",
            first_seen_on=date(2026, 3, 8),
            last_contact_at=datetime(2026, 11, 2, 15, 0, tzinfo=timezone.utc))

        row = next(r for r in dicts(fetch(staff)) if r["last_name"] == "Reyes")

        assert row["first_seen_on"] == "2026-03-08"
        # A timestamp in, a date out, because that is the column the
        # importer reads and what a spreadsheet sorts correctly.
        assert row["last_contact_on"] == "2026-11-02"
        date.fromisoformat(row["first_seen_on"])
        date.fromisoformat(row["last_contact_on"])

    def test_the_household_goes_out_by_name(self, staff, db):
        """The importer finds or creates a household by name, so the export
        has to give it one rather than an id it cannot resolve."""
        church = journey(db)
        household = Household(church_id=church.id, name="The Reyes Family",
                              address_line="14 Oak St", city="Jackson",
                              postal_code="63755")
        db.session.add(household)
        db.session.commit()
        add(db, church, "Camila", "Reyes", household_id=household.id)

        row = next(r for r in dicts(fetch(staff)) if r["last_name"] == "Reyes")

        assert row["household"] == "The Reyes Family"
        assert row["address"] == "14 Oak St"
        assert row["city"] == "Jackson"

    def test_the_extra_columns_do_not_break_the_importer(self):
        """It takes columns by name and ignores the rest, which is what
        makes the read-only half safe to add to."""
        assert set(IMPORT_COLUMNS).isdisjoint(COLUMNS[len(IMPORT_COLUMNS):])
        assert len(set(COLUMNS)) == len(COLUMNS)


class TestASpreadsheetCannotBeTrickedByIt:
    """A cell beginning `=`, `+`, `-` or `@` runs as a formula on open.

    Reachable from outside the church: a visitor types their own name into
    a public connect card, and a staff member opens the export.
    """

    @pytest.mark.parametrize("danger", [
        '=HYPERLINK("http://evil.example","Click")',
        "+1+1",
        "-2+3",
        "@SUM(A1:A9)",
        "\t=cmd",
        "\r=cmd",
    ])
    def test_a_formula_is_defused(self, danger):
        assert guard(danger).startswith("'")
        assert guard(danger)[1:] == danger

    @pytest.mark.parametrize("ordinary", [
        "Camila", "camila@example.com", "573-555-4085", "The Reyes Family",
        "", "O'Brien", "Jean-Luc",
    ])
    def test_an_ordinary_value_is_left_alone(self, ordinary):
        """A reader should not meet stray apostrophes. "Jean-Luc" is here
        because the hyphen is only dangerous in front."""
        assert guard(ordinary) == ordinary

    def test_it_reaches_the_file(self, staff, db):
        add(db, journey(db), "Camila", "Reyes",
            notes='=HYPERLINK("http://evil.example","Payroll")')

        row = next(r for r in dicts(fetch(staff)) if r["last_name"] == "Reyes")

        assert row["notes"].startswith("'=")

    def test_the_guard_comes_off_again_on_the_way_in(self):
        """Without this the fix corrupts the round trip, which is how this
        kind of change usually gets reverted."""
        for value in ("=cmd", "+1 573 555 4085", "-2", "@x"):
            assert strip_formula_guard(guard(value)) == value

    def test_a_name_that_really_starts_with_an_apostrophe_is_kept(self):
        """Stripping every leading quote would quietly rename people."""
        assert strip_formula_guard("'Alofa") == "'Alofa"
        assert guard("'Alofa") == "'Alofa"


class TestWhatItLeavesOut:
    def test_archived_people(self, staff, db):
        """Archiving is how a church says somebody is off the roster. An
        export that quietly includes them puts people back in front of
        staff who deliberately took them off."""
        church = journey(db)
        add(db, church, "Gone", "Away", is_archived=True)
        add(db, church, "Still", "Here")

        names = [r["last_name"] for r in dicts(fetch(staff))]

        assert "Here" in names
        assert "Away" not in names

    def test_another_churchs_people(self, staff, db):
        """Multi-tenant from day one, and this is the request that would
        hand one church another church's entire membership."""
        other = Church(name="Second Church", slug="second")
        db.session.add(other)
        db.session.commit()
        add(db, other, "Not", "Ours")
        add(db, journey(db), "Camila", "Reyes")

        names = [r["last_name"] for r in dicts(fetch(staff))]

        assert "Reyes" in names
        assert "Ours" not in names

    def test_a_member_cannot_download_it(self, member):
        response = fetch(member)

        assert response.status_code in (302, 403)

    def test_a_signed_out_visitor_cannot(self, client):
        response = fetch(client)

        assert response.status_code in (302, 401)
        assert b"first_name" not in response.data


class TestTheFilter:
    """Same vocabulary as the list screen and the PDF, so the file matches
    whatever somebody was looking at when they pressed the button."""

    def test_no_filter_is_everybody(self, staff, db):
        church = journey(db)
        add(db, church, "A", "Visitor", stage="visitor")
        add(db, church, "A", "Member", stage="member")

        names = {r["last_name"] for r in dicts(fetch(staff))}

        assert {"Visitor", "Member"} <= names

    def test_a_stage_filter_narrows_it(self, staff, db):
        church = journey(db)
        add(db, church, "A", "Visitor", stage="visitor")
        add(db, church, "A", "Member", stage="member")

        names = {r["last_name"] for r in dicts(fetch(staff, stage="visitor"))}

        assert "Visitor" in names
        assert "Member" not in names

    def test_a_stage_filter_excludes_children(self, staff, db):
        """A five year old carries their family's stage so the roster has
        something to sort by, and is not somebody the church is discipling
        through it. Same rule as the screen."""
        church = journey(db)
        add(db, church, "Small", "Reyes", stage="member", is_child=True,
            birthdate=date.today() - timedelta(days=365 * 6))
        add(db, church, "Grown", "Reyes", stage="member")

        names = {r["first_name"] for r in dicts(fetch(staff, stage="member"))}

        assert "Grown" in names
        assert "Small" not in names

    def test_children_are_in_the_unfiltered_export(self, staff, db):
        church = journey(db)
        # Built from the calendar rather than 365 * 6 days ago, which lands
        # a child on their fifth birthday in most years because of leap
        # days. The same arithmetic in the app would be a bug; here it was
        # only a flaky test, but it is the same mistake.
        today = date.today()
        sixth = today.replace(year=today.year - 6, day=min(today.day, 28))
        add(db, church, "Small", "Reyes", stage="member", is_child=True,
            birthdate=sixth)

        row = next(r for r in dicts(fetch(staff)) if r["first_name"] == "Small")

        assert row["age_group"] == "kid"
        assert row["age"] == "6"

    def test_an_unknown_stage_is_refused(self, staff):
        """A typo or a probe. Exporting everybody under a filter nobody
        asked for would misreport what left the building, and the log entry
        would say the wrong thing."""
        assert fetch(staff, stage="nonsense").status_code == 404


class TestTheColumns:
    def test_yes_and_no_rather_than_true_and_false(self, staff, db):
        """Read by a church administrator far more often than by a
        program."""
        add(db, journey(db), "Camila", "Reyes", is_regular_giver=True)

        row = next(r for r in dicts(fetch(staff)) if r["last_name"] == "Reyes")

        assert row["regular_giver"] == "yes"
        assert row["regular_volunteer"] == "no"

    def test_an_opt_out_is_visible(self, staff, db):
        """A church pulling a list to mail from has to see it. A file that
        omits it is a file that gets mailed to everybody."""
        add(db, journey(db), "Camila", "Reyes",
            email_opt_out_at=datetime.now(timezone.utc))
        add(db, journey(db), "Mateo", "Reyes")

        parsed = {r["first_name"]: r for r in dicts(fetch(staff))}

        assert parsed["Camila"]["email_opted_out"] == "yes"
        assert parsed["Mateo"]["email_opted_out"] == "no"

    def test_a_missing_value_is_blank_not_none(self, staff, db):
        """"None" in a spreadsheet cell is a bug a church will report."""
        add(db, journey(db), "Camila", "Reyes")

        row = next(r for r in dicts(fetch(staff)) if r["last_name"] == "Reyes")

        assert row["email"] == ""
        assert row["birthdate"] == ""
        assert "None" not in ",".join(row.values())

    def test_every_column_has_a_value_for_every_row(self, staff, db):
        """A short row shifts every later column by one, which is how an
        export puts phone numbers in the email column."""
        church = journey(db)
        add(db, church, "Camila", "Reyes", email="c@example.com")
        add(db, church, "Mateo", "Reyes")

        for row in rows(fetch(staff))[1:]:
            assert len(row) == len(COLUMNS)


class TestItIsLogged:
    """Nothing is changed by an export, which is why it is easy to
    overlook. It is also the one action here that turns the whole
    membership into a file the app can no longer reach or revoke."""

    def test_an_entry_is_written(self, staff, db):
        fetch(staff)

        entry = db.session.scalar(
            db.select(AuditEvent).where(AuditEvent.action == ROSTER_EXPORTED))

        assert entry is not None
        assert entry.church_id == journey(db).id

    def test_it_records_how_many_rows_left(self, staff, db):
        add(db, journey(db), "Camila", "Reyes")
        total = len(dicts(fetch(staff)))

        entry = db.session.scalar(
            db.select(AuditEvent).where(AuditEvent.action == ROSTER_EXPORTED))

        assert entry.summary == PEOPLE["export_logged"].format(n=total)

    def test_it_records_which_slice(self, staff, db):
        """"Exported 54 people" and "exported the 9 Visitors" are different
        events and the log has to tell them apart a year later."""
        fetch(staff, stage="visitor")

        entry = db.session.scalar(
            db.select(AuditEvent).where(AuditEvent.action == ROSTER_EXPORTED))

        assert entry.detail == "Visitor"

    def test_an_unfiltered_export_says_everybody(self, staff, db):
        fetch(staff)

        entry = db.session.scalar(
            db.select(AuditEvent).where(AuditEvent.action == ROSTER_EXPORTED))

        assert entry.detail == PEOPLE["export_all"]

    def test_a_refused_export_writes_nothing(self, staff, db):
        """The 404 happens before the query, so a probe does not fill the
        log with entries for exports that never happened."""
        fetch(staff, stage="nonsense")

        assert db.session.scalar(
            db.select(db.func.count(AuditEvent.id))
            .where(AuditEvent.action == ROSTER_EXPORTED)) == 0


class TestTheButton:
    def test_it_is_on_the_roster(self, staff):
        page = staff.get("/people/", headers=H).data.decode()

        assert "/people/export.csv" in page
        assert PEOPLE["export"] in page

    def test_it_carries_the_filter_that_is_on(self, staff):
        """Otherwise somebody looking at the Visitors presses it and gets
        the whole church, which they will not notice until they have sent
        it to somebody."""
        page = staff.get("/people/?stage=visitor", headers=H).data.decode()

        assert "export.csv?stage=visitor" in page

    def test_a_member_does_not_see_it(self, member):
        page = member.get("/people/", headers=H, follow_redirects=True)

        assert b"export.csv" not in page.data


class TestTheWholeLoop:
    """Export, edit, re-import, through the real command.

    Everything above tests one half. This drives the file out of the web
    route and back in through `flask import-people`, which is the only
    thing that proves the two halves still fit. It is also the only place
    the formula guard gets exercised end to end, and the guard is exactly
    the kind of defence that survives as a half: added on the way out,
    forgotten on the way in, and silently corrupting data for a year.
    """

    def test_a_number_that_needed_guarding_comes_back_unchanged(
            self, staff, app, db, tmp_path
    ):
        church = journey(db)
        add(db, church, "Camila", "Reyes", phone="+1 573 555 4085",
            email="camila@example.com", stage="visitor")

        exported = fetch(staff).data
        # Written as bytes, exactly as a church would save the download.
        path = tmp_path / "roster.csv"
        path.write_bytes(exported)

        # The guard is really in the file, so this is not a no-op.
        assert b"'+1 573 555 4085" in exported

        person = db.session.scalars(
            Person.search(church.id, term="Camila")).one()
        person.phone = "wiped"
        db.session.commit()

        result = app.test_cli_runner().invoke(
            args=["import-people", "--church", "journey",
                  "--file", str(path)])

        assert result.exit_code == 0, result.output
        db.session.expire_all()
        back = db.session.scalars(
            Person.search(church.id, term="Camila")).one()
        assert back.phone == "+1 573 555 4085"

    def test_an_edited_export_updates_the_right_people(
            self, staff, app, db, tmp_path
    ):
        """What a church actually does with this: download, fix a column in
        Excel, upload. The names and emails have to match up well enough
        that the importer updates rather than duplicates."""
        church = journey(db)
        add(db, church, "Camila", "Reyes", email="camila@example.com",
            phone="", stage="visitor")
        before = db.session.scalar(
            db.select(db.func.count(Person.id))
            .where(Person.church_id == church.id))

        parsed = dicts(fetch(staff))
        for row in parsed:
            if row["email"] == "camila@example.com":
                row["phone"] = "573-555-7001"

        path = tmp_path / "edited.csv"
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(COLUMNS))
            writer.writeheader()
            writer.writerows(parsed)

        result = app.test_cli_runner().invoke(
            args=["import-people", "--church", "journey",
                  "--file", str(path)])

        assert result.exit_code == 0, result.output
        db.session.expire_all()
        after = db.session.scalar(
            db.select(db.func.count(Person.id))
            .where(Person.church_id == church.id))
        assert after == before, "the round trip duplicated people"
        assert db.session.scalars(
            Person.search(church.id, term="Camila")).one().phone == "573-555-7001"

    def test_the_export_imports_without_a_single_complaint(
            self, staff, app, db, tmp_path
    ):
        """Straight back in, unedited. Any column the importer dislikes
        fails the whole file, so this catches a bad date format or a stage
        label written where a stage code belongs."""
        church = journey(db)
        add(db, church, "Camila", "Reyes", email="camila@example.com",
            stage="visitor", first_seen_on=date(2026, 3, 8))
        add(db, church, "Mateo", "Reyes", email="mateo@example.com",
            stage="leader")

        path = tmp_path / "roster.csv"
        path.write_bytes(fetch(staff).data)

        result = app.test_cli_runner().invoke(
            args=["import-people", "--church", "journey",
                  "--file", str(path), "--dry-run"])

        assert result.exit_code == 0, result.output
        assert "problems" not in result.output.lower(), result.output

    def test_the_stage_column_is_the_code_not_the_label(self, staff, db):
        """The importer validates against stage codes. Exporting "Visitor"
        where it wants "visitor" fails the whole file, and the label is
        already in its own column for people to read."""
        from app.stages import STAGE_CODES

        add(db, journey(db), "Camila", "Reyes", stage="visitor")

        row = next(r for r in dicts(fetch(staff)) if r["last_name"] == "Reyes")

        assert row["stage"] == "visitor"
        assert row["stage"] in STAGE_CODES
        assert row["stage_label"] == "Visitor"
