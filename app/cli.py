"""Command line entry points.

`seed-tenants` is the proof that adding a church is a row. It is idempotent,
so running it twice updates rather than duplicates.

`build-error-pages` writes the static 500 page from the brand tokens. The
served file has to be database free, but its colors should still originate in
`app/brand.py` rather than being pasted into HTML by hand. Generating it keeps
one source of truth without making the error path depend on a query.
"""

from __future__ import annotations

from pathlib import Path

import click
from flask import current_app

from app.brand import PALETTES, assert_accent_readable, brand_css_vars, palette_for
from app.content import ERRORS
from app.extensions import db
from app.models import Church, User
from app.models.user import ROLES

# The tenants shipped with the repo. A new client is a new entry here, or a
# single `flask add-church` call. Neither is a migration.
SEED_TENANTS = [
    {
        "slug": "journey",
        "name": "The Journey Church",
        "city": "Jackson, MO",
        "palette_key": "journey",
        "timezone": "America/Chicago",
        "accent_hex": "#485B38",
        "logo_reversed_path": "img/journey-logo-white.png",
        "app_name": "The Journey Church",
        "app_domain": "app.thejourneychurchsemo.com",
        "giving_admin_url": "https://auth.tithely.com/login",
        "custom_domain": None,
    },
    {
        "slug": "riverbend",
        "name": "Riverbend Fellowship",
        "city": "Aurora, IL",
        "palette_key": "between-sundays",
        "timezone": "America/Chicago",
        "accent_hex": None,
        "logo_reversed_path": None,
        "app_name": "Riverbend Church",
        "app_domain": "app.riverbendchurch.org",
        "custom_domain": None,
    },
]


def _upsert(data: dict) -> tuple[Church, bool]:
    slug = Church.validate_slug(data["slug"])
    if data.get("accent_hex"):
        assert_accent_readable(data["accent_hex"])

    church = db.session.scalar(db.select(Church).where(Church.slug == slug))
    created = church is None
    if created:
        church = Church(slug=slug)
        db.session.add(church)

    for key, value in data.items():
        if key == "slug":
            continue
        setattr(church, key, value)
    return church, created


def register_cli(app) -> None:

    @app.cli.command("init-db")
    def init_db():
        """Create every table. Use migrations in production, this for a fresh start."""
        db.create_all()
        click.echo("Tables created.")

    @app.cli.command("seed-tenants")
    def seed_tenants():
        """Insert or update the churches defined in SEED_TENANTS."""
        for data in SEED_TENANTS:
            church, created = _upsert(data)
            click.echo(f"{'Created' if created else 'Updated'}  {church.slug:12} {church.name}")
        db.session.commit()
        click.echo(f"\n{len(SEED_TENANTS)} churches on file. Adding one more is a row.")

    @app.cli.command("add-church")
    @click.option("--slug", required=True, help="Subdomain label, lowercase.")
    @click.option("--name", required=True)
    @click.option("--city", default=None)
    @click.option("--palette", "palette_key", default="between-sundays",
                  type=click.Choice(sorted(PALETTES)))
    @click.option("--accent", "accent_hex", default=None, help="Hex, must reach 4.5:1 on white.")
    def add_church(slug, name, city, palette_key, accent_hex):
        """Add one church. No migration, no deploy, no branch."""
        church, created = _upsert(
            {
                "slug": slug,
                "name": name,
                "city": city,
                "palette_key": palette_key,
                "accent_hex": accent_hex,
            }
        )
        db.session.commit()
        click.echo(f"{'Created' if created else 'Updated'} {church.slug}: {church.name}")

    @app.cli.command("list-churches")
    def list_churches():
        for church in db.session.scalars(db.select(Church).order_by(Church.slug)):
            click.echo(
                f"{church.slug:12} {church.name:26} "
                f"{church.palette_key:16} {church.accent_hex or '-'}"
            )

    @app.cli.command("build-error-pages")
    @click.option("--palette", "palette_key", default="journey",
                  type=click.Choice(sorted(PALETTES)))
    def build_error_pages(palette_key):
        """Write app/static/500.html from the brand tokens.

        The served page must not touch the database, so it cannot read a
        church row at request time. Generating it here keeps brand.py as the
        single source of the colors without adding a query to the error path.
        """
        palette = PALETTES[palette_key]

        class _Stub:
            palette_key = None
            accent_hex = None
            logo_reversed_path = None

        stub = _Stub()
        stub.palette_key = palette_key
        css = brand_css_vars(stub)

        html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{ERRORS['500_title']}</title>
<!--
  Generated by `flask build-error-pages`. Do not edit by hand.
  This page is served as a static file with no template inheritance, no
  context processor, and no database session, because the most common cause
  of a 500 is the database being unreachable.
-->
<style>
:root{{ {css} }}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0}}
body{{
  font-family:{palette.font_body};
  background:var(--bone);color:var(--ink);
  min-height:100vh;display:grid;place-items:center;padding:30px;
}}
.card{{
  background:var(--white);border:1px solid var(--line-soft);
  border-radius:var(--r-lg);box-shadow:var(--shadow-md);
  padding:34px;max-width:460px;
}}
h1{{
  font-family:{palette.font_display};
  font-size:20px;font-weight:600;letter-spacing:-.02em;margin:0 0 10px;
}}
p{{font-size:13.5px;line-height:1.6;color:var(--muted);margin:0 0 20px}}
a{{
  display:inline-block;background:var(--accent);color:#fff;
  font-size:13px;font-weight:500;text-decoration:none;
  padding:9px 15px;border-radius:10px;
}}
</style>
</head>
<body>
  <div class="card">
    <h1>{ERRORS['500_title']}</h1>
    <p>{ERRORS['500_body']}</p>
    <a href="/">Go back</a>
  </div>
</body>
</html>
"""
        target = Path(current_app.static_folder) / "500.html"
        target.write_text(html, encoding="utf-8")
        click.echo(f"Wrote {target} using the {palette_key} palette.")

        unconfigured = html.replace(
            f"<title>{ERRORS['500_title']}</title>",
            f"<title>{ERRORS['unconfigured_title']}</title>",
        ).replace(
            f"<h1>{ERRORS['500_title']}</h1>",
            f"<h1>{ERRORS['unconfigured_title']}</h1>",
        ).replace(
            f"<p>{ERRORS['500_body']}</p>",
            f"<p>{ERRORS['unconfigured_body']}</p>"
            f"<p>{ERRORS['unconfigured_fix']}</p>",
        ).replace('<a href="/">Go back</a>', "")

        target = Path(current_app.static_folder) / "unconfigured.html"
        target.write_text(unconfigured, encoding="utf-8")
        click.echo(f"Wrote {target}.")

    @app.cli.command("check-contrast")
    def check_contrast():
        """Report the contrast of every palette against white text."""
        from app.brand import contrast

        for key, p in PALETTES.items():
            accent = contrast(p.green, "#FFFFFF")
            mark = "pass" if accent >= 4.5 else "FAIL"
            click.echo(f"{key:16} accent {p.green} on white {accent:5.2f}:1  {mark}")
            click.echo(f"{'':16} gold   {p.gold} on white {contrast(p.gold, '#FFFFFF'):5.2f}:1  never carries text")
            click.echo(f"{'':16} chrome {p.deep} on white {contrast(p.deep, '#FFFFFF'):5.2f}:1")

    # -- users --------------------------------------------------------------

    @app.cli.command("create-user")
    @click.option("--church", "church_slug", required=True)
    @click.option("--email", required=True)
    @click.option("--name", required=True)
    @click.option("--role", default="member", type=click.Choice(ROLES))
    @click.password_option("--password", confirmation_prompt=True)
    def create_user(church_slug, email, name, role, password):
        """Create a login. Passwords are prompted, never passed as an argument.

        A password on the command line lands in shell history and in the
        process list, where any other user on the machine can read it.
        """
        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        email = email.strip().lower()
        if User.by_email(church.id, email) is not None:
            raise click.ClickException(
                f"{email} already has an account at {church.name}. "
                f"Use `flask set-password` to change it."
            )

        user = User(church_id=church.id, email=email, name=name, role=role)
        # A staff member typing an address vouches for it.
        user.mark_verified()
        try:
            user.set_password(password)
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc

        db.session.add(user)
        db.session.flush()

        # A login with no pastoral record shows an empty member app. Linking
        # on the way in avoids that for the common case where the church
        # already has the person on the roster under the same address.
        linked = user.link_person_by_email()
        db.session.commit()

        click.echo(f"Created {role} {email} at {church.name}.")
        if linked:
            click.echo(f"  Linked to the roster record for {user.person.full_name}.")
        else:
            click.echo(
                "  No roster record with that address. Run `flask link-users` "
                "after importing, or link by hand."
            )

    @app.cli.command("set-password")
    @click.option("--church", "church_slug", required=True)
    @click.option("--email", required=True)
    @click.password_option("--password", confirmation_prompt=True)
    def set_password(church_slug, email, password):
        """Reset one user's password.

        This is how a password gets reset until increment 4 ships the outbox
        and self-serve reset by email becomes possible.
        """
        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        user = User.by_email(church.id, email)
        if user is None:
            raise click.ClickException(f"No account for {email} at {church.name}.")

        try:
            user.set_password(password)
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc

        db.session.commit()
        click.echo(f"Password reset for {email}. The lockout counter is cleared.")

    @app.cli.command("list-users")
    @click.option("--church", "church_slug", default=None)
    def list_users(church_slug):
        query = db.select(User).join(Church).order_by(Church.slug, User.role, User.email)
        if church_slug:
            query = query.where(Church.slug == church_slug)
        for user in db.session.scalars(query):
            state = "active" if user.is_active_account else "deactivated"
            lock = " LOCKED" if user.is_locked else ""
            last = user.last_login_at.strftime("%Y-%m-%d") if user.last_login_at else "never"
            click.echo(
                f"{user.church.slug:12} {user.role:8} {user.email:36} "
                f"{state:12} last login {last}{lock}"
            )

    @app.cli.command("unlock-user")
    @click.option("--church", "church_slug", required=True)
    @click.option("--email", required=True)
    def unlock_user(church_slug, email):
        """Clear a lockout without changing the password."""
        church = Church.by_slug(church_slug)
        user = User.by_email(church.id, email) if church else None
        if user is None:
            raise click.ClickException(f"No account for {email} at {church_slug}.")
        user.failed_login_count = 0
        user.locked_until = None
        db.session.commit()
        click.echo(f"Unlocked {email}.")

    @app.cli.command("set-domain")
    @click.option("--church", "church_slug", required=True)
    @click.option("--domain", required=True,
                  help="Bare host, no scheme and no path. e.g. app.example.org")
    def set_domain(church_slug, domain):
        """Point a hostname at a church.

        Until a platform domain exists there are no tenant subdomains to read,
        so production reaches a church by exact host. This is what makes the
        Render URL resolve to Journey instead of returning 404.
        """
        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        host = domain.strip().lower()
        for bad in ("http://", "https://", "/"):
            if bad in host:
                raise click.ClickException(
                    f"{domain!r} is not a bare host. Drop the scheme and any path."
                )

        taken = Church.by_custom_domain(host)
        if taken is not None and taken.id != church.id:
            raise click.ClickException(
                f"{host} already points at {taken.name}. One host, one church."
            )

        church.custom_domain = host
        db.session.commit()
        click.echo(f"{host} now resolves to {church.name}.")

    @app.cli.command("routing-check")
    def routing_check():
        """Show exactly which hosts resolve to a church, and which do not."""
        platform = app.config.get("PLATFORM_DOMAIN") or ""
        churches = list(db.session.scalars(db.select(Church).order_by(Church.slug)))

        click.echo(f"PLATFORM_DOMAIN: {platform or '(not set)'}")
        click.echo(f"Query override:  {'on' if app.config.get('ALLOW_TENANT_QUERY_OVERRIDE') else 'off'}")
        click.echo("")

        reachable = 0
        for church in churches:
            hosts = []
            if church.custom_domain:
                hosts.append(church.custom_domain)
            if platform:
                hosts.append(f"{church.slug}.{platform}")
            if hosts:
                reachable += 1
            click.echo(f"{church.slug:12} {' , '.join(hosts) or 'NO HOST RESOLVES TO THIS CHURCH'}")

        if reachable == 0:
            click.echo("")
            click.echo(
                "Nothing is reachable. Every request will 404. Fix with either:\n"
                "  flask set-domain --church journey --domain <your-host>\n"
                "or by setting PLATFORM_DOMAIN and adding wildcard DNS."
            )

    # -- people -------------------------------------------------------------

    @app.cli.command("import-people")
    @click.option("--church", "church_slug", required=True)
    @click.option("--file", "path", required=True, type=click.Path(exists=True))
    @click.option("--dry-run", is_flag=True, help="Report what would happen, write nothing.")
    def import_people(church_slug, path, dry_run):
        """Import a roster from CSV.

        Expected columns, header row required:
          first_name, last_name, email, phone, stage, household, first_seen_on
        Optional:
          last_contact_on

        `last_contact_on` matters more than it looks. Without it every imported
        person reads as never contacted, and on day one the stuck engine flags
        most of the roster. A church migrating off Planning Center has this
        date; bring it across.

        Every row is validated before a single row is written. A file with one
        bad stage value fails entirely rather than importing 340 people and
        leaving a church to work out which 12 are missing.
        """
        import csv
        from datetime import date as _date
        from datetime import datetime, time, timezone

        from app.models import KIND_IMPORTED, Household, Person, PersonEvent
        from app.stages import FIRST_STAGE, STAGE_CODES

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        with open(path, newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))

        if not rows:
            raise click.ClickException("That file has no rows.")

        problems, staged = [], []
        seen_emails = set()

        # Undo the spreadsheet guard the export writes. Without this, a
        # phone number exported as "'+1 573 555 4085" comes back in with a
        # leading apostrophe, so export, edit, re-import quietly corrupts
        # every field that needed guarding. See app/roster_export.py.
        from app.roster_export import strip_formula_guard

        def cell(row, key):
            return strip_formula_guard((row.get(key) or "").strip())

        for line, row in enumerate(rows, start=2):
            first = cell(row, "first_name")
            last = cell(row, "last_name")
            if not first or not last:
                problems.append(f"line {line}: needs both a first and last name")
                continue

            stage = (cell(row, "stage") or FIRST_STAGE).lower()
            if stage not in STAGE_CODES:
                problems.append(
                    f"line {line}: {stage!r} is not a stage. "
                    f"Use one of: {', '.join(STAGE_CODES)}"
                )
                continue

            email = cell(row, "email").lower() or None
            if email:
                if email in seen_emails:
                    problems.append(f"line {line}: {email} appears twice in this file")
                    continue
                seen_emails.add(email)

            first_seen = None
            raw_date = cell(row, "first_seen_on")
            if raw_date:
                try:
                    first_seen = _date.fromisoformat(raw_date)
                except ValueError:
                    problems.append(f"line {line}: {raw_date!r} is not a date, use YYYY-MM-DD")
                    continue

            last_contact = None
            raw_contact = cell(row, "last_contact_on")
            if raw_contact:
                try:
                    last_contact = _date.fromisoformat(raw_contact)
                except ValueError:
                    problems.append(
                        f"line {line}: {raw_contact!r} is not a date, use YYYY-MM-DD"
                    )
                    continue

            staged.append(
                {
                    "first_name": first,
                    "last_name": last,
                    "email": email,
                    "phone": cell(row, "phone") or None,
                    "stage": stage,
                    "household": cell(row, "household") or None,
                    "first_seen_on": first_seen,
                    "last_contact_on": last_contact,
                }
            )

        if problems:
            click.echo(f"{len(problems)} problems. Nothing was written.\n")
            for problem in problems[:25]:
                click.echo(f"  {problem}")
            if len(problems) > 25:
                click.echo(f"  ... and {len(problems) - 25} more")
            raise click.ClickException("Fix the file and run it again.")

        created = updated = 0
        for record in staged:
            household = None
            if record["household"]:
                household = Household.find_or_create(church.id, record["household"])
                db.session.flush()

            existing = None
            if record["email"]:
                # `.first()` rather than `.scalar()`: an address may be held by
                # two people in a household, and raising in the middle of an
                # import over something that normal is the wrong behavior.
                existing = db.session.scalars(
                    db.select(Person).where(
                        Person.church_id == church.id,
                        Person.email == record["email"],
                    )
                ).first()

            if existing is not None:
                existing.first_name = record["first_name"]
                existing.last_name = record["last_name"]
                existing.phone = record["phone"] or existing.phone
                if household is not None:
                    existing.household_id = household.id
                if record["last_contact_on"]:
                    imported_contact = datetime.combine(
                        record["last_contact_on"], time(12, 0), tzinfo=timezone.utc
                    )
                    # Only ever forward, so a re-import with stale dates cannot
                    # make someone look less recently contacted than they are.
                    if (
                        existing.last_contact_at is None
                        or imported_contact > existing.last_contact_at
                    ):
                        existing.last_contact_at = imported_contact
                updated += 1
                continue

            # An imported roster carries no stage history, so first_seen_on is
            # the best available proxy for when someone entered the stage they
            # are in now. Defaulting to the import timestamp instead would tell
            # every pastor that all 54 of their people arrived this morning,
            # and would make increment 3's stuck engine blind for months.
            stage_since = None
            if record["first_seen_on"]:
                stage_since = datetime.combine(
                    record["first_seen_on"], time(12, 0), tzinfo=timezone.utc
                )

            person = Person(
                church_id=church.id,
                first_name=record["first_name"],
                last_name=record["last_name"],
                email=record["email"],
                phone=record["phone"],
                stage=record["stage"],
                first_seen_on=record["first_seen_on"],
                household_id=household.id if household is not None else None,
                **({"stage_since": stage_since} if stage_since else {}),
                **(
                    {
                        "last_contact_at": datetime.combine(
                            record["last_contact_on"], time(12, 0), tzinfo=timezone.utc
                        )
                    }
                    if record["last_contact_on"]
                    else {}
                ),
            )
            db.session.add(person)
            db.session.flush()
            PersonEvent.record(
                person, KIND_IMPORTED, f"Imported at {person.stage_label}"
            )
            created += 1

        if dry_run:
            db.session.rollback()
            click.echo(f"Dry run. Would create {created} and update {updated}. Nothing written.")
            return

        db.session.commit()
        click.echo(f"Created {created}, updated {updated}, at {church.name}.")

    @app.cli.command("people-summary")
    @click.option("--church", "church_slug", required=True)
    def people_summary(church_slug):
        """Stage counts for one church, the same numbers the rail shows."""
        from app.models import Person
        from app.stages import stages_for

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        counts = Person.stage_counts(church.id)
        total = Person.total_for_church(church.id)
        click.echo(f"{church.name}: {total} people\n")
        for stage in stages_for(church):
            count = counts.get(stage.code, 0)
            share = f"{count / total * 100:4.1f}%" if total else "   -"
            click.echo(f"  {stage.label:11} {count:4}  {share}")

    # -- increment 3 --------------------------------------------------------

    @app.cli.command("stuck")
    @click.option("--church", "church_slug", required=True)
    def stuck(church_slug):
        """Who is stuck, and why. The same answer the dashboard shows."""
        from app.models import Person
        from app.stages import CONTACT_WINDOW_DAYS, stuck_enabled

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        if not stuck_enabled:
            # Switched off 2026-12-09. Without this the command printed
            # "Nobody is stuck", which is both a description of the old rule
            # and a clean bill of health for a church nobody has checked.
            click.echo(
                "The stuck list is switched off. No stage carries a "
                "`stuck_after` in app/stages.py, so nobody is flagged and "
                "this command has nothing to report."
            )
            return

        people = db.session.scalars(Person.stuck(church.id)).all()
        if not people:
            click.echo(
                f"Nobody is stuck at {church.name}. Everyone past their stage's "
                f"expected time has been contacted within {CONTACT_WINDOW_DAYS} days."
            )
            return

        click.echo(f"{len(people)} flagged at {church.name}\n")
        for person in people:
            owner = person.owner_name or "no owner"
            click.echo(f"  {person.full_name:26} {person.stuck_reason}  ({owner})")

    @app.cli.command("recompute-contact")
    @click.option("--church", "church_slug", default=None)
    def recompute_contact(church_slug):
        """Rebuild person.last_contact_at from the contact log.

        The column is denormalized so the stuck query stays a range scan
        instead of a join and a group by. Denormalized data drifts, so the
        rebuild path exists and is cheap. Run it after any bulk import or
        direct database edit.
        """
        from sqlalchemy import func as sa_func

        from app.models import ContactLog, Person

        query = db.select(Person)
        if church_slug:
            church = Church.by_slug(church_slug)
            if church is None:
                raise click.ClickException(f"No church with slug {church_slug!r}.")
            query = query.where(Person.church_id == church.id)

        changed = 0
        for person in db.session.scalars(query):
            latest = db.session.scalar(
                db.select(sa_func.max(ContactLog.occurred_at)).where(
                    ContactLog.church_id == person.church_id,
                    ContactLog.person_id == person.id,
                )
            )
            if person.last_contact_at != latest:
                person.last_contact_at = latest
                changed += 1

        db.session.commit()
        click.echo(f"Rebuilt {changed} rows from the contact log.")

    # -- increment 4 --------------------------------------------------------

    @app.cli.command("send-outbox")
    @click.option("--church", "church_slug", default=None)
    @click.option("--limit", default=None, type=int)
    def send_outbox(church_slug, limit):
        """Send what is queued. This is the worker.

        Run it on a schedule. On Render that is a Cron Job hitting the same
        image, not a thread inside the web service: a thread dies with the
        process and takes the queue's progress with it.
        """
        from app.mail import send_pending

        church_id = None
        if church_slug:
            church = Church.by_slug(church_slug)
            if church is None:
                raise click.ClickException(f"No church with slug {church_slug!r}.")
            church_id = church.id

        counts = send_pending(
            limit=limit or current_app.config.get("OUTBOX_BATCH_SIZE", 50),
            church_id=church_id,
        )
        click.echo(
            f"sent {counts['sent']}, "
            f"opted out {counts['suppressed']}, "
            f"retrying {counts['retrying']}, "
            f"failed {counts['failed']}"
        )

    @app.cli.command("send-push-queue")
    @click.option("--church", "church_slug", default=None)
    @click.option("--limit", default=None, type=int)
    def send_push_queue(church_slug, limit):
        """Send the notifications that are waiting.

        The push half of `send-outbox`. Both are run by `worker-loop` every
        couple of seconds and by `worker-tick` every five minutes, and
        claiming is atomic, so the two can overlap safely.
        """
        from app.push.queue import send_queued

        church_id = None
        if church_slug:
            church = Church.by_slug(church_slug)
            if church is None:
                raise click.ClickException(f"No church with slug {church_slug!r}.")
            church_id = church.id

        counts = send_queued(
            limit=limit or current_app.config.get("PUSH_BATCH_SIZE", 100),
            church_id=church_id,
        )
        click.echo(
            f"sent {counts['sent']}, "
            f"opted out {counts['suppressed']}, "
            f"too old {counts['expired']}, "
            f"retrying {counts['retrying']}, "
            f"failed {counts['failed']}"
        )

    @app.cli.command("purge-push-queue")
    @click.option("--days", default=3, type=int)
    def purge_push_queue(days):
        """Delete finished notifications older than `days`.

        A work queue, not a record. What went out on Sunday is on the
        person's phone; the outbox is the thing a church may need in March.
        """
        from app.push.queue import purge

        click.echo(f"removed {purge(older_than_days=days)} finished notifications")

    @app.cli.command("worker-loop")
    @click.option("--seconds", default=2.0, type=float,
                  help="How long to wait between passes when there is nothing to do.")
    @click.option("--housekeeping-minutes", default=5, type=int)
    @click.option("--max-passes", default=0, type=int,
                  help="Stop after this many passes. 0 means never, which is "
                       "what the Render worker runs. Anything else is a test.")
    def worker_loop(seconds, housekeeping_minutes, max_passes):
        """Send both queues continuously. Never exits.

        **Why this exists.** The cron job runs every five minutes, which is
        fine for email and useless for a notification: a phone buzzing five
        minutes after somebody posted is not a notification, it is an
        interruption about something already read. Until this existed, push
        was sent inside the web request instead, which made posting slow
        enough that people pressed send repeatedly and a room filled with
        duplicates.

        **The cron job stays.** This loop is the fast path, not the only
        path. If it crashes, gets stuck on a hung socket, or is still
        building after a deploy, `worker-tick` still drains both queues
        within five minutes. Claiming is atomic, so the two never send the
        same row twice. A free safety net for a service that now has a single
        point of failure it did not have before.

        Housekeeping, the purges and the claim release, runs on its own timer
        rather than every pass: those are five minute jobs and running them
        twice a second would be a database load with no purpose.
        """
        import time

        from app.mail import send_pending
        from app.push.queue import release_claims as release_push
        from app.push.queue import send_queued

        mail_batch = current_app.config.get("OUTBOX_BATCH_SIZE", 50)
        push_batch = current_app.config.get("PUSH_BATCH_SIZE", 100)

        click.echo(
            f"worker-loop started: every {seconds}s, "
            f"housekeeping every {housekeeping_minutes}m"
        )

        passes = 0
        last_housekeeping = 0.0

        while True:
            passes += 1
            did_work = 0

            # Each queue in its own try. A push provider refusing everything
            # must never be the reason email stops going out, which is the
            # failure `worker-tick` was restructured to prevent and would be
            # just as bad here.
            try:
                counts = send_queued(limit=push_batch)
                did_work += counts["sent"] + counts["failed"] + counts["expired"]
            except Exception:
                db.session.rollback()
                current_app.logger.exception("worker-loop: push pass failed")

            try:
                counts = send_pending(limit=mail_batch)
                did_work += counts["sent"] + counts["failed"]
            except Exception:
                db.session.rollback()
                current_app.logger.exception("worker-loop: mail pass failed")

            now = time.monotonic()
            if now - last_housekeeping >= housekeeping_minutes * 60:
                last_housekeeping = now
                try:
                    release_push(minutes=15)
                except Exception:
                    db.session.rollback()
                    current_app.logger.exception("worker-loop: housekeeping failed")

            # A session held open across a loop that runs for weeks is a
            # connection that eventually goes stale and a transaction that
            # never sees anybody else's writes.
            db.session.remove()

            if max_passes and passes >= max_passes:
                click.echo(f"worker-loop stopped after {passes} passes")
                return

            if not did_work:
                time.sleep(seconds)

    @app.cli.command("outbox-status")
    @click.option("--church", "church_slug", default=None)
    def outbox_status(church_slug):
        """What is in the outbox, by status."""
        from sqlalchemy import func as sa_func

        from app.models import OutboxMessage

        query = db.select(
            OutboxMessage.status, sa_func.count(OutboxMessage.id)
        ).group_by(OutboxMessage.status)
        if church_slug:
            church = Church.by_slug(church_slug)
            if church is None:
                raise click.ClickException(f"No church with slug {church_slug!r}.")
            query = query.where(OutboxMessage.church_id == church.id)

        rows = db.session.execute(query).all()
        if not rows:
            click.echo("The outbox is empty.")
            return
        for status, count in sorted(rows):
            click.echo(f"  {status:12} {count}")

        stuck = db.session.scalars(
            db.select(OutboxMessage).where(OutboxMessage.status == "failed").limit(5)
        ).all()
        if stuck:
            click.echo("\nGave up on these. They are kept, not deleted:")
            for message in stuck:
                click.echo(f"  {message.to_email:34} {(message.last_error or '')[:70]}")

    @app.cli.command("worker-tick")
    def worker_tick():
        """Everything the five minute job does, where no step can stop another.

        This used to be six commands joined with &&, which meant a failure in
        the first one (sequences) silently stopped every email, including
        sign-up confirmations. Each step now runs in its own try, sending
        always runs, and the job still exits non-zero if anything failed so
        Render shows it red.
        """
        import sys
        import traceback

        steps = (
            ("run-sequences", ["run-sequences"]),
            # Before send-outbox, so a digest built this tick goes out on the
            # same tick rather than five minutes later. Safe to run every
            # five minutes all Monday: each message carries a dedupe key of
            # church, period and address, so the first one queues and the
            # rest are refused by the outbox.
            ("send-digests", ["send-digests"]),
            ("release-claims", ["release-claims", "--minutes", "15"]),
            ("send-outbox", ["send-outbox"]),
            # The safety net under `worker-loop`. If the continuous worker is
            # down, stuck, or mid-deploy, notifications still go out within
            # five minutes instead of not at all. Claiming is atomic, so the
            # two senders never collide.
            ("send-push-queue", ["send-push-queue"]),
            ("purge-reset-tokens", ["purge-reset-tokens"]),
            ("purge-audit", ["purge-audit"]),
            ("purge-push", ["purge-push"]),
            ("purge-push-queue", ["purge-push-queue"]),
        )
        failed = []
        for name, args in steps:
            command = app.cli.get_command(click.get_current_context(), args[0])
            try:
                with command.make_context(name, list(args[1:])) as ctx:
                    command.invoke(ctx)
            except SystemExit as exc:
                if exc.code in (0, None):
                    continue
                db.session.rollback()
                failed.append(name)
                click.echo(f"[{name}] FAILED (exit {exc.code})", err=True)
            except Exception:
                db.session.rollback()
                failed.append(name)
                click.echo(f"[{name}] FAILED", err=True)
                traceback.print_exc()
        if failed:
            click.echo(f"worker-tick finished with failures: {', '.join(failed)}", err=True)
            sys.exit(1)
        click.echo("worker-tick finished")

    @app.cli.command("release-claims")
    @click.option("--minutes", default=15, help="Older than this many minutes.")
    def release_claims(minutes):
        """Return rows claimed by a worker that died before finishing.

        A crash between claiming and sending leaves a row stamped with a token
        and no worker to act on it. Without this it sits queued forever and
        nobody is told.
        """
        from datetime import timedelta

        from app.models import STATUS_QUEUED, OutboxMessage
        from app.models.base import utcnow

        cutoff = utcnow() - timedelta(minutes=minutes)
        released = db.session.execute(
            db.update(OutboxMessage)
            .where(
                OutboxMessage.status == STATUS_QUEUED,
                OutboxMessage.claim_token.is_not(None),
                OutboxMessage.claimed_at < cutoff,
            )
            .values(claim_token=None, claimed_at=None)
        ).rowcount
        db.session.commit()
        click.echo(f"Released {released} abandoned claims.")


    # -- increment 5 --------------------------------------------------------

    @app.cli.command("link-users")
    @click.option("--church", "church_slug", default=None)
    @click.option("--dry-run", is_flag=True)
    def link_users(church_slug, dry_run):
        """Attach logins to roster records by matching email address."""
        from app.models import User

        query = db.select(User).where(User.person_id.is_(None))
        if church_slug:
            church = Church.by_slug(church_slug)
            if church is None:
                raise click.ClickException(f"No church with slug {church_slug!r}.")
            query = query.where(User.church_id == church.id)

        linked, unmatched = 0, []
        for user in db.session.scalars(query):
            if user.link_person_by_email():
                linked += 1
            else:
                unmatched.append(user.email)

        if dry_run:
            db.session.rollback()
            click.echo(f"Dry run. Would link {linked}. Nothing written.")
        else:
            db.session.commit()
            click.echo(f"Linked {linked} logins to roster records.")

        if unmatched:
            click.echo(f"\nNo roster record for {len(unmatched)}:")
            for email in unmatched[:15]:
                click.echo(f"  {email}")

    @app.cli.command("assign-pins")
    @click.option("--church", "church_slug", required=True)
    def assign_pins(church_slug):
        """Give every household without one a check-in PIN."""
        from app.models import Household

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        households = db.session.scalars(
            db.select(Household).where(
                Household.church_id == church.id,
                Household.checkin_pin.is_(None),
            )
        ).all()

        for household in households:
            household.ensure_checkin_pin()
        db.session.commit()

        total = db.session.scalar(
            db.select(db.func.count(Household.id)).where(
                Household.church_id == church.id
            )
        )
        click.echo(f"Assigned {len(households)} PINs. {total} households on file.")

    @app.cli.command("rotate-pin")
    @click.option("--church", "church_slug", required=True)
    @click.option("--household", "household_name", required=True)
    def rotate_pin(church_slug, household_name):
        """Rotate one household's PIN. For custody situations."""
        from app.models import Household

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        household = db.session.scalar(
            db.select(Household).where(
                Household.church_id == church.id,
                Household.name == household_name,
            )
        )
        if household is None:
            raise click.ClickException(f"No household named {household_name!r}.")

        household.regenerate_checkin_pin()
        db.session.commit()
        click.echo(f"{household.name} now has a new check-in PIN.")

    @app.cli.command("purge-reset-tokens")
    @click.option("--days", default=7, help="Delete tokens older than this.")
    def purge_reset_tokens(days):
        """Delete spent and expired reset tokens.

        They are hashed, so keeping them is not dangerous, but a table that
        only grows is a table nobody notices until it is a problem. Add this to
        the outbox cron if you want it automatic.
        """
        from app.models import PasswordResetToken

        from app.models import EmailVerificationToken

        removed = PasswordResetToken.purge_expired(older_than_days=days)
        removed += EmailVerificationToken.purge_expired(older_than_days=days)
        db.session.commit()
        click.echo(f"Removed {removed} tokens older than {days} days.")


    @app.cli.command("set-timezone")
    @click.option("--church", "church_slug", required=True)
    @click.option("--timezone", "tz_name", required=True,
                  help="IANA name, e.g. America/Chicago.")
    def set_timezone(church_slug, tz_name):
        """Set the zone meeting times are read in.

        A wrong value here is silent: nothing errors, and a group turns up an
        hour late. Onboarding should set it deliberately.
        """
        from app.timeutil import COMMON_TIMEZONES, is_valid_timezone

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        if not is_valid_timezone(tz_name):
            raise click.ClickException(
                f"{tz_name!r} is not a timezone. Common ones: "
                + ", ".join(COMMON_TIMEZONES)
            )

        church.timezone = tz_name
        db.session.commit()
        click.echo(f"{church.name} now reads meeting times in {tz_name}.")

    # -- increment 13 -------------------------------------------------------

    @app.cli.command("import-gifts")
    @click.option("--church", "church_slug", required=True)
    @click.option("--file", "path", required=True, type=click.Path(exists=True))
    @click.option("--dry-run", is_flag=True)
    def import_gifts(church_slug, path, dry_run):
        """Import a giving CSV export into the read-only mirror.

        This is the fallback for Tithely API access being request-based with no
        published turnaround, and it is not a lesser path: it writes to exactly
        the same tables the sync will, so approval upgrades the plumbing
        without changing anything downstream.

        Columns, header row required:
          transaction_id, donor_name, donor_email, amount, fund, method, date

        Re-importing the same file changes nothing. Rows are keyed on
        transaction_id, so a church that exports overlapping date ranges does
        not double its own totals.
        """
        import csv
        from datetime import date as _date

        from app.matching import match_donor
        from app.models import ExternalGift
        from app.models.giving_mirror import (
            MATCH_MATCHED,
            MATCH_UNMATCHED,
            PROVIDER_TITHELY,
        )

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        with open(path, newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
        if not rows:
            raise click.ClickException("That file has no rows.")

        problems, staged = [], []
        for line, row in enumerate(rows, start=2):
            txn = (row.get("transaction_id") or "").strip()
            if not txn:
                problems.append(f"line {line}: no transaction_id, so it cannot be deduped")
                continue

            raw_amount = (row.get("amount") or "").strip().replace("$", "").replace(",", "")
            try:
                # Parsed as a decimal string and multiplied, never through a
                # float. 19.99 is not representable in binary floating point
                # and a church's totals should not drift by a cent a year.
                whole, _, frac = raw_amount.partition(".")
                cents = int(whole or 0) * 100 + int((frac + "00")[:2] or 0)
            except ValueError:
                problems.append(f"line {line}: {raw_amount!r} is not an amount")
                continue
            if cents <= 0:
                problems.append(f"line {line}: amount must be more than zero")
                continue

            try:
                received = _date.fromisoformat((row.get("date") or "").strip())
            except ValueError:
                problems.append(f"line {line}: date must be YYYY-MM-DD")
                continue

            staged.append({
                "provider_txn_id": txn[:120],
                "donor_name": (row.get("donor_name") or "").strip() or None,
                "donor_email": (row.get("donor_email") or "").strip().lower() or None,
                "amount_cents": cents,
                "fund_name": (row.get("fund") or "").strip() or None,
                "method": (row.get("method") or "").strip() or None,
                "received_on": received,
            })

        if problems:
            click.echo(f"{len(problems)} problems. Nothing was written.\n")
            for problem in problems[:25]:
                click.echo(f"  {problem}")
            raise click.ClickException("Fix the file and run it again.")

        created = updated = auto = 0
        for record in staged:
            existing = db.session.scalar(
                db.select(ExternalGift).where(
                    ExternalGift.church_id == church.id,
                    ExternalGift.provider == PROVIDER_TITHELY,
                    ExternalGift.provider_txn_id == record["provider_txn_id"],
                )
            )
            if existing is not None:
                # The provider owns the ledger, so its numbers win. The match a
                # human made is ours and is left alone.
                existing.amount_cents = record["amount_cents"]
                existing.received_on = record["received_on"]
                existing.fund_name = record["fund_name"]
                updated += 1
                continue

            gift = ExternalGift(
                church_id=church.id,
                provider=PROVIDER_TITHELY,
                match_status=MATCH_UNMATCHED,
                **record,
            )
            result = match_donor(
                church.id, email=record["donor_email"], name=record["donor_name"]
            )
            if result.is_auto:
                gift.person_id = result.person.id
                gift.match_status = MATCH_MATCHED
                auto += 1

            db.session.add(gift)
            created += 1

        if dry_run:
            db.session.rollback()
            click.echo(
                f"Dry run. Would create {created}, update {updated}, "
                f"auto-match {auto}. Nothing written."
            )
            return

        db.session.commit()
        click.echo(
            f"Created {created}, updated {updated}, matched {auto} automatically."
        )
        click.echo(
            f"{ExternalGift.unmatched_count(church.id)} gifts need a human. "
            f"See Giving, gifts we could not match."
        )

    @app.cli.command("match-gifts")
    @click.option("--church", "church_slug", required=True)
    def match_gifts(church_slug):
        """Retry matching after a roster import filled in email addresses."""
        from app.matching import match_donor
        from app.models import ExternalGift
        from app.models.giving_mirror import MATCH_MATCHED

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        matched = 0
        for gift in db.session.scalars(ExternalGift.unmatched(church.id, limit=5000)):
            result = match_donor(
                church.id, email=gift.donor_email, name=gift.donor_name
            )
            if result.is_auto:
                gift.person_id = result.person.id
                gift.match_status = MATCH_MATCHED
                matched += 1

        db.session.commit()
        click.echo(
            f"Matched {matched}. "
            f"{ExternalGift.unmatched_count(church.id)} still need a human."
        )

    @app.cli.command("giving-stopped")
    @click.option("--church", "church_slug", required=True)
    def giving_stopped(church_slug):
        """Who had a standing gift and has gone quiet."""
        from app.models import ExternalRecurringGift

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        stopped = list(db.session.scalars(ExternalRecurringGift.stopped(church.id)))
        if not stopped:
            click.echo(f"Nobody at {church.name} who gives regularly has gone quiet.")
            return

        click.echo(f"{len(stopped)} stopped at {church.name}\n")
        for recurring in stopped:
            who = recurring.person.full_name if recurring.person else (
                recurring.donor_name or "not matched to anyone"
            )
            click.echo(f"  {who:26} {recurring.stopped_reason}")

    # -- increment 14 -------------------------------------------------------

    @app.cli.command("send-digests")
    @click.option("--church", "church_slug", default=None)
    @click.option("--date", "on_date", default=None,
                  help="Pretend it is this date (YYYY-MM-DD), for testing.")
    def send_digests(church_slug, on_date):
        """Queue the metrics digest for any church that is owed one today.

        Owed means Monday for the week just finished, or the 1st for the
        month just finished. Both on a Monday the 1st.

        Safe to run as often as the worker ticks. Nothing here asks whether
        a digest has already gone: each message carries a dedupe key of
        church, period and address, and the outbox refuses a repeat, so
        running this twelve times on a Monday sends one email.
        """
        from datetime import date as date_type

        from app import digest

        church_id = None
        if church_slug:
            church = Church.by_slug(church_slug)
            if church is None:
                raise click.ClickException(f"No church with slug {church_slug!r}.")
            church_id = church.id

        today = date_type.fromisoformat(on_date) if on_date else None
        results = digest.run(today=today, church_id=church_id)

        queued = sum(len(result.queued) for result in results)
        skipped = sum(len(result.skipped) for result in results)
        if not results:
            click.echo("No digests due today.")
            return
        for result in results:
            click.echo(f"  {result.window.kind:6} {result.window.label}: "
                       f"{len(result.queued)} queued, {len(result.skipped)} skipped")
        click.echo(f"{queued} queued, {skipped} skipped.")

    @app.cli.command("run-sequences")
    @click.option("--church", "church_slug", default=None)
    @click.option("--limit", default=200)
    def run_sequences(church_slug, limit):
        """Send the sequence steps that have fallen due.

        Queues into the outbox rather than sending, so the same worker run
        cannot be slowed or broken by the mail provider. `send-outbox` does
        the sending.
        """
        from app.automation import run_due

        church_id = None
        if church_slug:
            church = Church.by_slug(church_slug)
            if church is None:
                raise click.ClickException(f"No church with slug {church_slug!r}.")
            church_id = church.id

        counts = run_due(church_id=church_id, limit=limit)
        click.echo(
            f"queued {counts['sent']}, stopped {counts['stopped']}, "
            f"completed {counts['completed']}, skipped {counts['skipped']}"
        )

    @app.cli.command("sequence-status")
    @click.option("--church", "church_slug", required=True)
    def sequence_status(church_slug):
        """What is running and why things ended."""
        from sqlalchemy import func as sa_func

        from app.models import SequenceEnrollment

        church = Church.by_slug(church_slug)
        if church is None:
            raise click.ClickException(f"No church with slug {church_slug!r}.")

        rows = db.session.execute(
            db.select(
                SequenceEnrollment.sequence_code,
                SequenceEnrollment.status,
                sa_func.count(SequenceEnrollment.id),
            )
            .where(SequenceEnrollment.church_id == church.id)
            .group_by(SequenceEnrollment.sequence_code, SequenceEnrollment.status)
        ).all()

        if not rows:
            click.echo(f"Nothing enrolled at {church.name}.")
            return

        for code, status, count in sorted(rows):
            click.echo(f"  {code:24} {status:11} {count}")

        stopped = SequenceEnrollment.stopped_by_contact_count(church.id)
        click.echo(f"\n{stopped} stopped because a person made contact.")


    @app.cli.command("purge-audit")
    @click.option("--days", default=None, type=int)
    def purge_audit(days):
        """Drop audit entries past the retention window.

        Long enough to answer a question about last season, short enough that
        the table is not a liability nobody manages.
        """
        from app.models.audit import RETENTION_DAYS, AuditEvent

        removed = AuditEvent.purge_old(older_than_days=days or RETENTION_DAYS)
        db.session.commit()
        click.echo(f"Removed {removed} audit entries.")

    # -- increment 8 --------------------------------------------------------

    @app.cli.command("import-bible")
    @click.option("--file", "path", required=True, type=click.Path(exists=True))
    def import_bible(path):
        """Load World English Bible text.

        The WEB is public domain, which is why it can be stored at all. Do not
        point this at a licensed translation: `bible_verse` has no translation
        column precisely so there is nowhere for one to accumulate.

        Expects JSON: a list of {book, chapter, verse, text}.
        """
        import json as _json

        from app.bible.reference import normalize_book
        from app.models import BibleVerse

        with open(path, encoding="utf-8") as handle:
            rows = _json.load(handle)

        problems, staged = [], []
        for index, row in enumerate(rows, start=1):
            book = normalize_book(row.get("book"))
            if book is None:
                problems.append(f"row {index}: {row.get('book')!r} is not a book")
                continue
            text = (row.get("text") or "").strip()
            if not text:
                problems.append(f"row {index}: no text")
                continue
            staged.append((book, int(row["chapter"]), int(row["verse"]), text))

        if problems:
            click.echo(f"{len(problems)} problems. Nothing was written.\n")
            for problem in problems[:20]:
                click.echo(f"  {problem}")
            raise click.ClickException("Fix the file and run it again.")

        created = updated = 0
        for book, chapter, verse, text in staged:
            existing = db.session.scalar(
                db.select(BibleVerse).where(
                    BibleVerse.book == book,
                    BibleVerse.chapter == chapter,
                    BibleVerse.verse == verse,
                )
            )
            if existing is not None:
                existing.text = text
                updated += 1
            else:
                db.session.add(
                    BibleVerse(book=book, chapter=chapter, verse=verse, text=text)
                )
                created += 1

        db.session.commit()
        click.echo(f"Created {created}, updated {updated}.")
        click.echo(f"{BibleVerse.verse_count()} verses loaded across "
                   f"{len(BibleVerse.loaded_books())} books.")

    @app.cli.command("bible-status")
    def bible_status():
        """What scripture is available, and to whom."""
        from app.models import BibleVerse

        count = BibleVerse.verse_count()
        books = BibleVerse.loaded_books()
        click.echo(f"World English Bible: {count} verses, {len(books)} books.")
        if books:
            click.echo("  " + ", ".join(books))
        if count == 0:
            click.echo(
                "\nNothing loaded. Run `flask import-bible --file <web.json>`. "
                "Until then a reading plan shows its reference without the text."
            )


    @app.cli.command("purge-push")
    def purge_push():
        """Delete push subscriptions nobody is behind.

        A browser reinstall, a cleared site, or a phone reset leaves an
        endpoint that answers 410 forever. Retrying those means the worker
        eventually spends its time talking to nothing.
        """
        from app.models import PushSubscription

        removed = PushSubscription.purge_dead()
        db.session.commit()
        click.echo(f"Removed {removed} dead push subscriptions.")

    @app.cli.command("vapid-keys")
    def vapid_keys():
        """Generate a VAPID key pair.

        One pair covers every church: VAPID identifies this application to the
        push services, not the tenant. Rotating it invalidates every
        subscription everywhere, so it belongs in config and in a deploy.
        """
        import base64

        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        private = ec.generate_private_key(ec.SECP256R1())
        raw_private = private.private_numbers().private_value.to_bytes(32, "big")
        raw_public = private.public_key().public_bytes(
            serialization.Encoding.X962,
            serialization.PublicFormat.UncompressedPoint,
        )

        def b64(data):
            return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

        click.echo("Set these on the web service and the cron job.\n")
        click.echo(f"VAPID_PUBLIC_KEY={b64(raw_public)}")
        click.echo(f"VAPID_PRIVATE_KEY={b64(raw_private)}")
        click.echo("\nThe private key is a secret. Set it with sync: false.")


    @app.cli.command("db-status")
    def db_status():
        """Where the database is, and where the code expects it to be.

        One line, so it is quick to read in a shell and quick to paste when
        something is wrong.
        """
        from app.blueprints.health import migration_state

        state = migration_state()
        if state.get("error"):
            click.echo(f"Could not read the migration history: {state['error']}")
            return

        click.echo(f"database: {state.get('applied') or 'not tracked by migrations'}")
        click.echo(f"code:     {state['expected']}")
        if state["pending"] is None:
            click.echo(
                "This database was built directly rather than migrated, so "
                "there is nothing to compare."
            )
        elif state["pending"]:
            click.echo("PENDING. Run `flask db upgrade`.")
        else:
            click.echo("Up to date.")
