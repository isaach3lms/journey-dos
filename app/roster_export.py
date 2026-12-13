"""The roster as a CSV file.

**The columns are in two halves and the order matters.**

The first eight are exactly the columns `flask import-people` reads, in the
order it documents them. That makes export, edit in a spreadsheet, and
re-import a real workflow rather than a coincidence: a church that needs to
fix 200 phone numbers does it in Excel instead of 200 times in a browser.
`TestItRoundTrips` holds that promise, because the importer and this file
are in different modules and nothing else would notice them drifting apart.

The rest are there to be read, not re-imported. The importer takes its
columns by name and ignores the others, so adding one here is safe; moving
one of the first eight is not.

**Why anything is escaped at all.** A spreadsheet treats a cell beginning
`=`, `+`, `-` or `@` as a formula, so a note reading
`=HYPERLINK("http://...","Click")` runs when a staff member opens the file.
Church data is typed in by people, some of it by visitors on a public connect
card, so this is reachable from outside. Values like that get an apostrophe
in front, which Excel shows as text and `strip_formula_guard` removes on the
way back in. Without that second half the guard would corrupt the round trip,
which is how this kind of fix usually gets reverted.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime

from app.ages import group_for

# A leading one of these makes a spreadsheet evaluate the cell. Tab and
# carriage return are here because Excel strips leading whitespace before
# deciding, so " =cmd" is still a formula.
FORMULA_LEADERS = ("=", "+", "-", "@", "\t", "\r")

GUARD = "'"

# The importer's columns, in its order. Changing this list breaks the round
# trip, so change `flask import-people` in the same commit or not at all.
IMPORT_COLUMNS = (
    "first_name",
    "last_name",
    "email",
    "phone",
    "stage",
    "household",
    "first_seen_on",
    "last_contact_on",
)

# Read-only columns. The importer ignores these by name, so they are free to
# move, and they are what a church actually asks the export for: who is in
# which group, who owns them, who has gone quiet.
EXTRA_COLUMNS = (
    "stage_label",
    "days_in_stage",
    "age_group",
    "birthdate",
    "age",
    "owner",
    "address",
    "city",
    "postal_code",
    "email_opted_out",
    "regular_giver",
    "regular_volunteer",
    "background_check_on",
    "first_recorded_on",
    "notes",
)

COLUMNS = IMPORT_COLUMNS + EXTRA_COLUMNS


def guard(value: str) -> str:
    """Make a cell safe to open in a spreadsheet.

    Only prefixes what would otherwise be evaluated, so the common case is
    untouched and a reader does not meet stray apostrophes. A phone number
    written "+1 573 555 4085" does get one, because Excel evaluates it either
    way and a number silently turned into arithmetic is worse than a visible
    quote mark.
    """
    if value.startswith(FORMULA_LEADERS):
        return GUARD + value
    return value


def strip_formula_guard(value: str) -> str:
    """Undo `guard` on the way back in.

    Removes a leading apostrophe only when what follows would have needed
    guarding. A surname that genuinely starts with an apostrophe keeps it,
    because stripping every leading quote would quietly rename people.
    """
    if value.startswith(GUARD) and value[1:].startswith(FORMULA_LEADERS):
        return value[1:]
    return value


def _text(value) -> str:
    """One rule for turning anything into a cell.

    Dates go out ISO, because that is what the importer parses and what a
    spreadsheet sorts correctly. Booleans go out as yes and no rather than
    True and False: this file is read by a church administrator far more
    often than by a program.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def row_for(person) -> list[str]:
    """One person, in `COLUMNS` order."""
    household = person.household
    values = {
        "first_name": person.first_name,
        "last_name": person.last_name,
        "email": person.email,
        "phone": person.phone,
        "stage": person.stage,
        "household": household.name if household else None,
        "first_seen_on": person.first_seen_on,
        # Named `last_contact_on` rather than `last_contact_at`, because
        # that is what the importer reads and it is a date once exported.
        "last_contact_on": person.last_contact_at,
        "stage_label": person.stage_label,
        "days_in_stage": person.days_in_stage,
        "age_group": group_for(person),
        "birthdate": person.birthdate,
        "age": person.age,
        "owner": person.owner_name,
        "address": household.address_line if household else None,
        "city": household.city if household else None,
        "postal_code": household.postal_code if household else None,
        # Whether they asked the church to stop emailing. Exported because a
        # church pulling a list to mail from has to be able to see it, and a
        # file that omits it is a file that gets mailed to everybody.
        "email_opted_out": person.email_opt_out_at is not None,
        "regular_giver": person.is_regular_giver,
        "regular_volunteer": person.is_regular_volunteer,
        "background_check_on": person.background_check_ordered_on,
        "first_recorded_on": person.created_at,
        "notes": person.notes,
    }
    return [guard(_text(values[column])) for column in COLUMNS]


def write_csv(people) -> str:
    r"""The whole file as text.

    `\r\n` line endings, which is what RFC 4180 specifies and what Excel on
    Windows expects. This is already Python's default, so the argument is
    stating a requirement rather than changing behaviour: it is here so that
    nobody tidies it to `"\n"` on the grounds that bare newlines look
    cleaner. A mutation removing the argument escaped the suite, which is
    exactly right, and the docstring used to claim otherwise.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(COLUMNS)
    for person in people:
        writer.writerow(row_for(person))
    return buffer.getvalue()


def as_bytes(people) -> bytes:
    """The file as Excel will read it.

    UTF-8 with a byte order mark. Without it Excel on Windows reads the file
    as the system codepage and a roster with a single accented surname opens
    full of mojibake, which looks like the church's data is broken. The
    importer already opens files as `utf-8-sig`, so the mark round trips.
    """
    return write_csv(people).encode("utf-8-sig")


def filename_for(church_name: str, label: str | None = None) -> str:
    """A filename that survives a Downloads folder.

    Carries the church, the filter and the date, because the second export
    of the day otherwise lands as "roster (1).csv" and nobody can tell which
    Sunday it was or whether it was the Visitors or everybody.
    """
    parts = [church_name, "roster"]
    if label:
        parts.insert(1, label)
    stem = " ".join(p for p in parts if p)
    safe = "".join(c for c in stem if c.isalnum() or c in " -_").strip()
    return f"{safe or 'roster'} {date.today().isoformat()}.csv"
