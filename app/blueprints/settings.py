"""Settings, support, and the audit surface.

Staff only, all of it. Branding changes what every member sees, and the audit
log is a record of who did what, which is not a thing to hand a volunteer.
"""

from __future__ import annotations

import re

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from app.accounts import send_set_password
from app.audit import record
from app.brand import assert_accent_readable
from app.content import (ANDROID, METRICS, PEOPLE, SETTINGS,
                         SMS_SETTINGS)
from app.extensions import db
from app.mail.health import email_health, explain
from app.notify_catalogue import GROUPS as notify_groups
from app.notify_catalogue import every_event
from app.push.coverage import FIXABLE, NO_RECORD, audience_state
from app.push.health import push_health
from app.models import AuditEvent, Church, PasswordResetToken, Person, User
from app.models.base import utcnow
from app.models.audit import ROLE_CHANGED
from app.models.password_reset import LIFETIME_MINUTES
from app.models.user import ROLES
from app.models.audit import ACTIONS, BRAND_CHANGED, RETENTION_DAYS
from app.labels import SIZES as LABEL_SIZES
from app.labeltoken import sign_sample
from app.markup import render as render_markup
from app.security import min_role
from app.timeutil import COMMON_TIMEZONES, is_valid_timezone, zone_for

bp = Blueprint("settings", __name__, url_prefix="/settings")


# Every row on the settings screen, in the order they appear. A row opens in
# place, so these are not addresses; they are what ?open= accepts and what a
# redirect passes back so staff land on the row they just used.
ROWS = (
    "brand", "accounts", "automations", "signup", "giving", "ccli",
    "announcements", "pastoral", "guests", "kiosk", "email", "push", "sends",
    # Beside the other recipient lists rather than down with the diagnostics:
    # it is a question about who hears from the church, not about whether the
    # plumbing works.
    "digest",
    # Next to push, because both are about the app on somebody's phone
    # rather than about the website.
    "android",
    # Beside the other sending channels. Unlike them, this row decides
    # whether a public page will accept a sign-up at all, so it carries a
    # pill that says so rather than sitting silently incomplete.
    "text-messages",
    "audit", "support",
)


def _sms_counts(church_id: int) -> dict:
    """What the two programmes hold, for the settings row.

    Per programme since 2026-12-10, because the two are separate agreements
    and a single total would hide the case that matters: plenty of people
    on reminders and nobody on invitations means the promotional box is not
    being ticked, which is worth knowing before a campaign goes out against
    a list that does not exist.

    `retired` counts rows taken under the old single checkbox. They are not
    consent for either programme and nothing will send against them, so the
    number is shown to tell staff how many people need asking again.
    """
    from app.models import PROGRAM_LEGACY_BUNDLED, PROGRAMS, SmsConsent

    def count(**where):
        return db.session.scalar(
            db.select(db.func.count(SmsConsent.id)).where(
                SmsConsent.church_id == church_id, *where.pop("clauses"))
        ) or 0

    out = {"live": {}, "revoked": 0, "retired": 0}
    for program in PROGRAMS:
        out["live"][program] = count(clauses=[
            SmsConsent.program == program,
            SmsConsent.revoked_at.is_(None),
        ])
    out["revoked"] = count(clauses=[SmsConsent.revoked_at.is_not(None)])
    out["retired"] = count(clauses=[
        SmsConsent.program == PROGRAM_LEGACY_BUNDLED,
        SmsConsent.revoked_at.is_(None),
    ])
    out["any"] = bool(sum(out["live"].values()) or out["revoked"])
    return out


def _back(row: str):
    """Back to settings with one row open and scrolled to."""
    return redirect(url_for("settings.index", open=row, _anchor=row))


def _back_from(row: str):
    """Back to wherever the form was submitted from.

    The account controls live in two places now: the settings row they were
    built for, and the Snapshot card on somebody's profile, which is where
    staff already are when that person asks why they cannot sign in. One set
    of routes serves both. Two would be two places for the last-staff guard
    and the audit entry to drift apart, and the one that drifted would be the
    one nobody was looking at.

    A person id, not a URL. A `next=` parameter on a form that switches
    logins on and off is an open redirect with the worst possible blast
    radius, and an id can only ever name a row in this church.
    """
    person_id = request.form.get("person", type=int)
    if person_id:
        from app.models import Person

        person = Person.get_for_church(g.church.id, person_id)
        if person is not None:
            return redirect(url_for("people.detail", person_id=person.id,
                                    _anchor="account"))
    return _back(row)


@bp.get("/")
@login_required
@min_role("staff")
def index():  # noqa: C901
    action = (request.args.get("action") or "").strip() or None
    if action and action not in ACTIONS:
        action = None

    # Checked against the list rather than echoed, so nothing a visitor puts
    # in the query string reaches the markup.
    open_row = (request.args.get("open") or "").strip()
    if open_row not in ROWS:
        open_row = None
    if action and open_row is None:
        # Arriving with a filter but no row named: they came from the filter
        # on the log, so open it.
        open_row = "audit"

    accounts = db.session.scalars(User.for_church(g.church.id)).all()

    return render_template(
        "settings/index.html",
        open_row=open_row,
        church=g.church,
        content=SETTINGS,
        # Its own dictionary, because the digest row's wording is shared
        # with the metrics screen and the email itself. One copy of
        # "Metrics digest" across all three.
        metrics=METRICS,
        android=ANDROID,
        sms=SMS_SETTINGS,
        sms_counts=_sms_counts(g.church.id),
        timezones=COMMON_TIMEZONES,
        # What the church actually runs on. A blank column is not "None"
        # on screen, it is the fallback the rest of the app already uses.
        current_timezone=str(zone_for(g.church)),
        events=db.session.scalars(
            AuditEvent.recent(g.church.id, action=action)
        ).all(),
        actions=ACTIONS,
        active_action=action,
        audit_count=AuditEvent.count_since(g.church.id, 30),
        retention_days=RETENTION_DAYS,
        active="settings",
        users=accounts,
        roles=ROLES,
        # Whether each account is in the audience when the church sends
        # something, keyed by account id. Computed here rather than called
        # from the template so the roster lookups happen once per account and
        # are visible to anybody reading this function.
        audience={user.id: audience_state(user) for user in accounts},
        audience_fixable=FIXABLE,
        email=email_health(g.church.id),
        push=push_health(g.church.id),
        # The formatting guide, rendered through the function the emails
        # themselves go through. A hand-written sample on a settings screen
        # is a sample that drifts the first time the grammar changes, and
        # the drift is invisible until a church is reading the wrong thing.
        format_sample=SETTINGS["format_sample"],
        format_rendered=render_markup(SETTINGS["format_sample"]),
        # What is supposed to send, so a gap can be reported as a specific
        # row on a screen rather than "notifications are flaky".
        sends=notify_groups,
        sends_count=len(every_event()),
        sends_pushing=sum(1 for event in every_event() if event.pushes),
        kiosk_account=kiosk_account_for(g.church.id),
        kiosk_links=live_setup_links(g.church.id),
        label_sizes=LABEL_SIZES,
        # Opens outside the app, like the sample tag, so the token is the
        # credential rather than the session cookie.
        alignment_url=url_for(
            "kids.alignment_tag_pdf",
            token=sign_sample(church_id=g.church.id),
        ),
        # Shown once, on the redirect that created it, and never again. It is
        # held in the session rather than the database for the same reason a
        # reset token is hashed: a link that can be read back later is a
        # standing key to the tablet.
        new_kiosk_link=_take_flashed_link(),
    )


# ---------------------------------------------------------------------------
# The check-in tablet
# ---------------------------------------------------------------------------

def kiosk_account_for(church_id: int):
    return db.session.scalar(
        db.select(User).where(
            User.church_id == church_id,
            User.is_kiosk.is_(True),
            User.is_active_account.is_(True),
        )
    )


def live_setup_links(church_id: int) -> list:
    from app.models.kiosk import KioskSetupToken

    return db.session.scalars(
        db.select(KioskSetupToken)
        .where(
            KioskSetupToken.church_id == church_id,
            KioskSetupToken.consumed_at.is_(None),
        )
        .order_by(KioskSetupToken.created_at.desc())
    ).all()


def _take_flashed_link() -> str | None:
    from flask import session as http_session

    return http_session.pop("_kiosk_link", None)


@bp.post("/kiosk/")
@login_required
@min_role("staff")
def create_kiosk_account():
    """Make the account a check-in tablet signs in as.

    One per church. The password is random and nobody is ever shown it,
    because nobody is meant to type it: tablets are set up with a one-time
    link instead. A password that is never used is not a password anybody
    writes on the back of an iPad case.
    """
    import secrets

    existing = kiosk_account_for(g.church.id)
    if existing is not None:
        flash(SETTINGS["kiosk_exists"], "error")
        return _back("kiosk")

    user = User(
        church_id=g.church.id,
        # A real address shape so nothing downstream has to special-case it,
        # at a domain nobody can receive mail on. This account must never be
        # emailable: a password reset link for the lobby tablet, sent to an
        # inbox, is the hole the whole design is avoiding.
        email=f"kiosk@{g.church.slug}.kiosk.invalid",
        name=SETTINGS["kiosk_account_name"].format(church=g.church.name),
        # Clears the existing guards on the check-in screens. app/kiosk.py
        # takes everything else away again.
        role="leader",
        is_kiosk=True,
    )
    user.set_password(secrets.token_urlsafe(32))
    user.mark_verified()
    user.accept_community()
    db.session.add(user)

    record(
        ROLE_CHANGED,
        "A check-in kiosk account was created",
        actor=current_user,
        subject_type="user",
        subject_label=user.name,
        detail="Can reach the check-in screens and nothing else.",
    )
    db.session.commit()

    flash(SETTINGS["kiosk_created"], "notice")
    return _back("kiosk")


@bp.post("/kiosk/link/")
@login_required
@min_role("staff")
def create_kiosk_link():
    """A one-time link that signs one tablet in."""
    from flask import session as http_session

    from app.models.kiosk import KioskSetupToken

    user = kiosk_account_for(g.church.id)
    if user is None:
        flash(SETTINGS["kiosk_none"], "error")
        return _back("kiosk")

    _, raw = KioskSetupToken.issue(user, label=request.form.get("label"))
    db.session.commit()

    http_session["_kiosk_link"] = url_for(
        "kids.kiosk_setup", token=raw, _external=True,
        _scheme="https" if request.is_secure else "http",
    )
    flash(SETTINGS["kiosk_link_made"], "notice")
    return _back("kiosk")


@bp.post("/kiosk/revoke/")
@login_required
@min_role("staff")
def revoke_kiosk():
    """Sign every tablet out, now.

    Bumping the session version is what makes this immediate: every cookie
    minted for this account stops resolving on the next request, wherever the
    tablet is. Outstanding setup links are retired in the same move, so a link
    somebody sent in a group chat last week cannot put a tablet back.
    """
    from app.models.kiosk import KioskSetupToken

    user = kiosk_account_for(g.church.id)
    if user is None:
        flash(SETTINGS["kiosk_none"], "error")
        return _back("kiosk")

    retired = KioskSetupToken.invalidate_all_for(user)
    user.session_version = (user.session_version or 1) + 1

    record(
        ROLE_CHANGED,
        "Every check-in tablet was signed out",
        actor=current_user,
        subject_type="user",
        subject_id=user.id,
        subject_label=user.name,
        detail=f"{retired} unused setup links were retired at the same time.",
    )
    db.session.commit()

    flash(SETTINGS["kiosk_revoked"], "notice")
    return _back("kiosk")


@bp.post("/kiosk/label/")
@login_required
@min_role("staff")
def save_label_size():
    from app.labels import BY_CODE

    code = (request.form.get("label_size") or "").strip().lower()
    if code not in BY_CODE:
        abort(400)

    g.church.kids_label_size = code
    db.session.commit()

    flash(SETTINGS["kiosk_label_saved"].format(label=BY_CODE[code].label), "notice")
    return _back("kiosk")


@bp.post("/kiosk/nudge/")
@login_required
@min_role("staff")
def save_tag_nudge():
    """Move the printed tag, in millimetres.

    Clamped rather than rejected. Somebody reading a number off the test
    label and typing 40 has misread it, and the useful response is a tag
    that still prints with the nudge pinned at the limit, not a form error
    on a Sunday morning.
    """
    church = g.church
    limit = type(church).NUDGE_LIMIT_MM

    def reading(field: str) -> float:
        raw = (request.form.get(field) or "0").strip().replace(",", ".")
        try:
            value = float(raw or 0)
        except ValueError:
            return 0.0
        return max(-limit, min(limit, value))

    church.kids_tag_nudge_x = reading("nudge_x")
    church.kids_tag_nudge_y = reading("nudge_y")
    db.session.commit()

    if church.kids_tag_nudge_x or church.kids_tag_nudge_y:
        flash(
            SETTINGS["kiosk_nudge_saved"].format(
                x=f"{church.kids_tag_nudge_x:g}", y=f"{church.kids_tag_nudge_y:g}"),
            "notice",
        )
    else:
        flash(SETTINGS["kiosk_nudge_cleared"], "notice")
    return _back("kiosk")


@bp.post("/brand/")
@login_required
@min_role("staff")
def save_brand():
    church = g.church
    changes = []

    name = (request.form.get("name") or "").strip()
    if name and name != church.name:
        changes.append(f"name {church.name} to {name}")
        church.name = name[:120]

    # `in request.form` rather than `.get(...) or None`. A field the browser
    # did not send is not the same as a field somebody cleared, and treating
    # them alike wipes a value and records a change nobody made.
    if "app_name" in request.form:
        app_name = request.form["app_name"].strip() or None
        if app_name != church.app_name:
            changes.append("app name")
            church.app_name = app_name

    if "custom_domain" in request.form:
        # This is the field that actually routes. Getting it wrong shows a
        # "no church here" page at that address, so it is validated rather
        # than accepted and left to fail silently.
        host = Church.normalize_host(request.form["custom_domain"])
        if host and not Church.host_looks_valid(host):
            flash(
                SETTINGS["custom_domain_bad"].format(value=request.form["custom_domain"]),
                "error",
            )
            return _back("brand")

        if host != (church.custom_domain or ""):
            taken = Church.by_custom_domain(host) if host else None
            if taken is not None and taken.id != church.id:
                flash(SETTINGS["custom_domain_taken"].format(value=host), "error")
                return _back("brand")

            changes.append(f"web address to {host or 'none'}")
            church.custom_domain = host or None
            if host:
                flash(SETTINGS["custom_domain_set"].format(value=host), "notice")

    if "app_domain" in request.form:
        app_domain = request.form["app_domain"].strip() or None
        if app_domain != church.app_domain:
            changes.append("app domain")
            church.app_domain = app_domain

    timezone = (request.form.get("timezone") or "").strip()
    if timezone and timezone != church.timezone:
        if not is_valid_timezone(timezone):
            flash(SETTINGS["timezone_rejected"].format(value=timezone), "error")
            return _back("brand")
        changes.append(f"timezone to {timezone}")
        church.timezone = timezone

    accent = (request.form.get("accent_hex") or "").strip()
    if accent and accent != church.accent_hex:
        try:
            # The guard written in increment 0, finally wired to a form. A
            # pastor pasting a pale yellow is stopped here rather than
            # discovered by a volunteer squinting at a button in a lobby.
            assert_accent_readable(accent)
        except ValueError as exc:
            flash(SETTINGS["accent_rejected"].format(reason=str(exc)), "error")
            return _back("brand")
        changes.append(f"colour to {accent}")
        church.accent_hex = accent

    if changes:
        record(
            BRAND_CHANGED,
            "Branding changed",
            actor=current_user,
            subject_type="church",
            subject_id=church.id,
            subject_label=church.name,
            detail="Changed: " + ", ".join(changes),
        )
    db.session.commit()

    flash(SETTINGS["brand_saved"], "notice")
    return _back("brand")


@bp.post("/signup/")
@login_required
@min_role("staff")
def toggle_signup():
    """Open or close self-registration.

    Staff only, and audited, because it changes who can see the church's
    announcements.
    """
    church = g.church
    church.allow_self_signup = not church.allow_self_signup

    record(
        BRAND_CHANGED,
        "Self-registration turned "
        + ("on" if church.allow_self_signup else "off"),
        actor=current_user,
        subject_type="church",
        subject_id=church.id,
        subject_label=church.name,
    )
    db.session.commit()

    flash(
        SETTINGS["signup_changed_on"] if church.allow_self_signup
        else SETTINGS["signup_changed_off"],
        "notice",
    )
    return _back("signup")


@bp.post("/automations/")
@login_required
@min_role("staff")
def toggle_automations():
    """Whether the system writes to people on its own.

    Off is a real choice, not a lesser one: a church that would rather send
    a note somebody actually typed is making a decision about how it wants
    to sound, and the welcome series is what it is switching off to do that.

    Pauses rather than cancels. Everybody part-way through a series stays
    where they are, so this is reversible and nobody has to be certain
    before pressing it. See `Church.automations_on`.
    """
    church = g.church
    church.automations_on = not church.automations_on

    record(
        BRAND_CHANGED,
        "Automatic follow-up emails turned "
        + ("on" if church.automations_on else "off"),
        actor=current_user,
        subject_type="church",
        subject_id=church.id,
        subject_label=church.name,
    )
    db.session.commit()

    flash(
        SETTINGS["automations_changed_on"] if church.automations_on
        else SETTINGS["automations_changed_off"],
        "notice",
    )
    return _back("automations")


@bp.post("/pastoral/")
@login_required
@min_role("staff")
def save_pastoral_recipients():
    """Change who is emailed when somebody asks for pastoral support.

    Audited like every other change to who can see what. This one decides who
    finds out that a person in the church has asked for help, which is as
    sensitive as a role change and is treated the same way.
    """
    church = g.church
    before = church.pastoral_recipients

    church.pastoral_alert_emails = (request.form.get("emails") or "").strip() or None
    after = church.pastoral_recipients

    if after != before:
        record(
            BRAND_CHANGED,
            "Pastoral alerts now go to "
            + (f"{len(after)} named addresses" if after else "all active staff"),
            actor=current_user,
            subject_type="church",
            subject_id=church.id,
            subject_label=church.name,
            # The addresses themselves, so the log answers "who could see
            # that somebody asked for help last March".
            detail=", ".join(after) if after else "every active staff account",
        )
    db.session.commit()

    flash(
        SETTINGS["pastoral_saved"].format(count=len(after)) if after
        else SETTINGS["pastoral_saved_staff"],
        "notice",
    )
    return _back("pastoral")


@bp.post("/guests/")
@login_required
@min_role("staff")
def save_guest_recipients():
    """Who hears that a connect card came in, and who sets up a login.

    Audited for the same reason the pastoral list is. Both decide who reads
    something a person outside the church handed over about themselves, and
    the second one routes it to an address that may not be at this church at
    all, which is exactly the setting somebody should be able to look up a
    year later.
    """
    church = g.church
    before = (church.guest_recipients, church.account_request_recipients)

    church.guest_alert_emails = (request.form.get("emails") or "").strip() or None
    church.account_request_email = (
        request.form.get("account_email") or "").strip().lower() or None

    after = (church.guest_recipients, church.account_request_recipients)

    if after != before:
        alerts, accounts = after
        record(
            BRAND_CHANGED,
            "Connect card alerts now go to "
            + (f"{len(alerts)} named addresses" if alerts else "all active staff"),
            actor=current_user,
            subject_type="church",
            subject_id=church.id,
            subject_label=church.name,
            detail=(
                "cards: "
                + (", ".join(alerts) if alerts else "every active staff account")
                + " | account requests: " + ", ".join(accounts)
            ),
        )
    db.session.commit()

    flash(SETTINGS["guests_saved"], "notice")
    return _back("guests")


@bp.post("/digest/")
@login_required
@min_role("staff")
def save_digest_recipients():
    """Who gets the metrics digest.

    Audited like the other recipient lists. This one routes a summary of a
    church's whole week to an address that may not be at that church, which
    is exactly the setting somebody should be able to look up a year later
    and see who changed.
    """
    church = g.church
    before = church.digest_recipients

    typed = (request.form.get("emails") or "").strip()
    church.digest_emails = typed or None
    after = church.digest_recipients

    # What the parser threw away, said out loud. Every other recipient list
    # drops a line without an `@` silently and falls back to all active
    # staff, so the mail still arrives and the typo is a detail. This list
    # falls back to nobody: a mistyped address here means the digest never
    # sends and nothing on any screen says why. So the dropped lines get
    # named, and the good ones are still saved.
    # Tested against the parser's own rule, a missing `@`, rather than
    # against what survived. A duplicate address is also dropped, and
    # telling somebody that their own address does not look like an email
    # address because they typed it twice would be worse than saying nothing.
    dropped = [
        line.strip() for line in typed.replace(",", "\n").splitlines()
        if line.strip() and "@" not in line
    ]
    for line in dropped:
        flash(METRICS["settings_bad_email"].format(value=line), "error")

    if after != before:
        record(
            BRAND_CHANGED,
            "Metrics digest now goes to "
            + (f"{len(after)} addresses" if after else "nobody"),
            actor=current_user,
            subject_type="church",
            subject_id=church.id,
            subject_label=church.name,
            detail=", ".join(after) if after else "not sent",
        )
    db.session.commit()
    flash(METRICS["settings_saved"] if after else METRICS["settings_none"], "notice")
    return _back("digest")


@bp.post("/digest/send/")
@login_required
@min_role("staff")
def send_digest_now():
    """Send this week's digest now, rather than waiting until Monday.

    Here because the first question anybody has about a scheduled report is
    "what does it look like", and the honest answer is the real email in
    their own inbox rather than a preview on a screen.

    It uses the same dedupe key as the scheduled run, which has a
    consequence worth knowing: send it now for a period and Monday's run
    will not send it again. That is the right way round. A second copy of
    the same week's numbers is worse than an early one.
    """
    from app import digest
    from app.metrics import week_window

    church = g.church
    if not church.digest_recipients:
        flash(METRICS["settings_nobody_to_send_to"], "error")
        return _back("digest")

    result = digest.send(church, week_window(church), actor=current_user)
    db.session.commit()

    if result.any_queued:
        flash(METRICS["settings_sent_now"].format(
            recipients=", ".join(result.queued)), "notice")
    else:
        # Everybody was deduped, which means it has already gone for this
        # week. Said plainly rather than reported as a success.
        flash(METRICS["settings_sent_already"], "notice")
    return _back("digest")


@bp.post("/android/")
@login_required
@min_role("staff")
def save_android_app():
    """The package name and signing fingerprints for the Play Store app.

    Staff only and audited. Getting these wrong does not break the website,
    it breaks the installed app quietly: it keeps working but opens inside a
    Chrome tab with the address bar showing, and nothing anywhere explains
    why. A record of who last changed them is the only way to work backwards
    from "the app looks different this week".
    """
    church = g.church
    before = (church.android_package, church.android_certificates)

    church.android_package = (request.form.get("package") or "").strip() or None
    typed = (request.form.get("fingerprints") or "").strip()
    church.android_fingerprints = typed or None
    after = (church.android_package, church.android_certificates)

    # The parser keeps only 32 hex bytes. Anything else is named rather than
    # dropped in silence, because a fingerprint with a character missing
    # looks exactly like a fingerprint to a human reading the box.
    import re

    kept = set(church.android_certificates)
    for chunk in re.split(r"[\s,]+", typed):
        candidate = chunk.strip()
        if not candidate:
            continue
        tidy = candidate.upper().replace(":", "")
        if re.fullmatch(r"[0-9A-F]{64}", tidy) and ":".join(
            tidy[i:i + 2] for i in range(0, 64, 2)
        ) in kept:
            continue
        flash(ANDROID["bad_fingerprint"].format(value=candidate), "error")

    if after != before:
        record(
            BRAND_CHANGED,
            "Android app settings changed",
            actor=current_user,
            subject_type="church",
            subject_id=church.id,
            subject_label=church.name,
            detail=(
                f"{church.android_package or 'no package'}, "
                f"{len(church.android_certificates)} fingerprint(s)"
            ),
        )
    db.session.commit()
    flash(
        ANDROID["saved"] if church.has_android_app else ANDROID["incomplete"],
        "notice" if church.has_android_app else "error",
    )
    return _back("android")


@bp.post("/kids-codes/")
@login_required
@min_role("staff")
def toggle_phone_checkin():
    """Switch kids codes between generated and phone derived.

    Staff only and audited, like every other switch that changes who can do
    what. This one more than most: turning it on makes the pickup code
    permanent and knowable, which is the control that decides who leaves with
    a child. See app/phonecode.py.
    """
    church = g.church
    church.phone_checkin = not church.phone_checkin

    record(
        BRAND_CHANGED,
        "Kids codes switched to "
        + ("the parent's phone digits" if church.phone_checkin
           else "generated codes"),
        actor=current_user,
        subject_type="church",
        subject_id=church.id,
        subject_label=church.name,
    )
    db.session.commit()

    flash(
        SETTINGS["kidscode_changed_on"] if church.phone_checkin
        else SETTINGS["kidscode_changed_off"],
        "notice",
    )
    return _back("kidscodes")


@bp.post("/kids-codes/tell-families/")
@login_required
@min_role("staff")
def tell_families_codes_changed():
    """Email every household whose code changed.

    Queued, not sent from here: the outbox is what handles retries and
    unsubscribes, and a staff member clicking a button should not be waiting
    on a mail provider. The `kids_checkin` category means it still reaches
    somebody who unsubscribed from everything else, because a family who
    cannot check their children in on Sunday is not a marketing problem.

    One email per adult with an address, not one per household, because two
    parents both need to know and only one of them may read the family's
    shared inbox.
    """
    from app.mail.outbox import NotQueued, queue
    from app.models import Household, Person

    households = db.session.scalars(
        db.select(Household).where(Household.church_id == g.church.id)
    ).all()

    sent = 0
    for household in households:
        code = household.kiosk_code(g.church)
        if not code:
            continue
        for person in household.members:
            if person.is_child or person.is_archived or not person.email:
                continue
            try:
                queue(
                    church_id=g.church.id,
                    category="kids_checkin",
                    subject=SETTINGS["kidscode_email_subject"].format(
                        church=g.church.name),
                    body_text=SETTINGS["kidscode_email_body"].format(
                        name=person.first_name, church=g.church.name, code=code),
                    person=person,
                )
                sent += 1
            except NotQueued:
                continue

    db.session.commit()
    flash(
        SETTINGS["kidscode_told_one"] if sent == 1
        else SETTINGS["kidscode_told"].format(count=sent),
        "notice",
    )
    return _back("kidscodes")


@bp.post("/announcements/")
@login_required
@min_role("staff")
def toggle_member_announcements():
    """Let members post church-wide announcements, or stop them.

    One switch, audited, so a church can turn it off in a bad week without a
    deploy and turn it back on after.
    """
    church = g.church
    church.members_can_announce = not church.members_can_announce
    record(
        BRAND_CHANGED,
        "Member announcements turned " + ("on" if church.members_can_announce else "off"),
        actor=current_user,
        subject_type="church",
        subject_id=church.id,
        subject_label=church.name,
    )
    db.session.commit()
    flash(
        SETTINGS["announce_changed_on"] if church.members_can_announce
        else SETTINGS["announce_changed_off"],
        "notice",
    )
    return _back("announcements")


@bp.post("/ccli/")
@login_required
@min_role("staff")
def save_ccli():
    """The church's CCLI license number. Blank removes it."""
    raw = (request.form.get("ccli_license_number") or "").strip()
    digits = re.sub(r"[\s#-]", "", raw)
    if digits and not re.fullmatch(r"\d{4,10}", digits):
        flash(SETTINGS["ccli_bad"], "error")
        return _back("ccli")

    church = g.church
    church.ccli_license_number = digits or None
    record(
        BRAND_CHANGED,
        f"CCLI license number set to {digits}" if digits else "CCLI license number removed",
        actor=current_user,
        subject_type="church",
        subject_id=church.id,
        subject_label=church.name,
    )
    db.session.commit()
    flash(SETTINGS["ccli_saved"] if digits else SETTINGS["ccli_cleared"], "notice")
    return _back("ccli")


# ---------------------------------------------------------------------------
# Accounts
#
# Staff only. These decide who can see the roster, the giving, and this page.
# ---------------------------------------------------------------------------

@bp.post("/accounts/")
@login_required
@min_role("staff")
def create_account():
    from app.models import Person

    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    role = (request.form.get("role") or "member").strip()

    # Posted from somebody's profile, where the name and the address are
    # already on screen and the roster record is the whole point of pressing
    # the button. Read here rather than trusted: the form says which record
    # it came from, the server says whether that record is this church's.
    person = None
    person_id = request.form.get("person", type=int)
    if person_id:
        person = Person.get_for_church(g.church.id, person_id)
        if person is None:
            abort(404)

    if not name or not email:
        flash(SETTINGS["accounts_name_required"], "error")
        return _back_from("accounts")
    if role not in ROLES:
        abort(400)

    if User.by_email(g.church.id, email) is not None:
        flash(SETTINGS["accounts_exists"].format(email=email), "error")
        return _back_from("accounts")

    # A second login against one roster record. Nothing stops it at the
    # database, because `person_id` was added to a table that already had
    # rows in it, so the guard is here: two logins on one person is two
    # inboxes for one member's notifications and no way to tell which is
    # theirs.
    if person is not None and User.for_person(g.church.id, person.id) is not None:
        flash(PEOPLE["account_already"].format(name=person.full_name), "error")
        return _back_from("accounts")

    user = User(
        church_id=g.church.id, email=email, name=name[:120], role=role
    )
    # A staff member typing an address vouches for it more strongly than a
    # click in an inbox, so the account is verified on creation.
    user.mark_verified()
    user.set_unusable_password()
    db.session.add(user)
    db.session.flush()

    # Linked to the record staff were looking at, not re-matched by address.
    # `link_person_by_email` refuses an address two people share, which is a
    # household, so creating an account from a profile would silently leave
    # it attached to nobody on the exact screen that named who it was for.
    if person is not None:
        user.person_id = person.id
    else:
        user.link_person_by_email()
    send_set_password(user, current_user)

    record(
        ROLE_CHANGED,
        f"{user.name} was given a {role} account",
        actor=current_user,
        subject_type="user", subject_id=user.id, subject_label=user.name,
    )
    db.session.commit()

    flash(SETTINGS["accounts_created"].format(name=user.name), "notice")
    return _back_from("accounts")


@bp.post("/accounts/<int:user_id>/role/")
@login_required
@min_role("staff")
def change_role(user_id: int):
    user = User.get_for_church(g.church.id, user_id)
    if user is None:
        abort(404)

    role = (request.form.get("role") or "").strip()
    if role not in ROLES:
        abort(400)

    if user.id == current_user.id:
        # Changing your own access from this screen is how somebody demotes
        # themselves out of the screen they are standing on.
        flash(SETTINGS["account_self"], "error")
        return _back_from("accounts")

    if (
        user.role == "staff"
        and role != "staff"
        and User.active_staff_count(g.church.id, excluding=user.id) == 0
    ):
        flash(SETTINGS["account_last_staff"], "error")
        return _back_from("accounts")

    previous, user.role = user.role, role
    record(
        ROLE_CHANGED,
        f"{user.name} changed from {previous} to {role}",
        actor=current_user,
        subject_type="user", subject_id=user.id, subject_label=user.name,
    )
    db.session.commit()

    flash(SETTINGS["role_changed"].format(name=user.name, role=role), "notice")
    return _back_from("accounts")


@bp.post("/accounts/<int:user_id>/roster/")
@login_required
@min_role("staff")
def add_account_to_roster(user_id: int):
    """Put a login on the roster so the church can actually reach it.

    **Why a button exists at all.** Everything the church sends is addressed
    to a roster record. A login without one is in no audience and cannot be
    queued, by database constraint, so staff accounts created from an address
    nobody had added to the roster received none of the announcements the
    congregation got. Nothing said so, on any screen.

    The match is tried again first. An account reaches this state when the
    address was not on the roster at the time, and the record may well exist
    now, in which case linking to it is right and creating a second one would
    leave the church with two records for one person and notifications split
    between them.

    Approved on creation, deliberately. Approval is the question "does this
    person belong to this church yet", and a member of staff with a login who
    is standing in the settings screen has been answered. Leaving it pending
    would create the record and still send nothing, which is the same bug
    one step further along.
    """
    user = User.get_for_church(g.church.id, user_id)
    if user is None:
        abort(404)

    if audience_state(user) != NO_RECORD:
        # Already has a record. Whatever is wrong with it is fixed on that
        # person's own screen, not by making another one.
        return _back_from("accounts")

    if not user.link_person_by_email():
        person = Person(
            church_id=g.church.id,
            first_name=(user.name or user.email).split()[0][:80],
            last_name=" ".join((user.name or "").split()[1:])[:80] or "",
            email=user.email,
            stage="member",
            approved_at=utcnow(),
        )
        db.session.add(person)
        db.session.flush()
        user.person_id = person.id

    record(
        ROLE_CHANGED,
        f"{user.name} was added to the roster so they receive what the "
        f"church sends",
        actor=current_user,
        subject_type="user", subject_id=user.id, subject_label=user.name,
    )
    db.session.commit()

    flash(SETTINGS["audience_added"].format(name=user.name), "ok")
    return _back_from("accounts")


@bp.post("/accounts/<int:user_id>/toggle/")
@login_required
@min_role("staff")
def toggle_account(user_id: int):
    user = User.get_for_church(g.church.id, user_id)
    if user is None:
        abort(404)

    if user.id == current_user.id:
        flash(SETTINGS["account_self"], "error")
        return _back_from("accounts")

    if (
        user.is_active_account
        and user.role == "staff"
        and User.active_staff_count(g.church.id, excluding=user.id) == 0
    ):
        flash(SETTINGS["account_last_staff"], "error")
        return _back_from("accounts")

    user.is_active_account = not user.is_active_account
    if not user.is_active_account:
        # Switching an account off signs it out everywhere, for the same
        # reason a password reset does.
        user.session_version = (user.session_version or 1) + 1

    record(
        ROLE_CHANGED,
        f"{user.name} was switched "
        + ("back on" if user.is_active_account else "off"),
        actor=current_user,
        subject_type="user", subject_id=user.id, subject_label=user.name,
    )
    db.session.commit()

    flash(
        (SETTINGS["account_reactivated"] if user.is_active_account
         else SETTINGS["account_deactivated"]).format(name=user.name),
        "notice",
    )
    return _back_from("accounts")


@bp.post("/accounts/<int:user_id>/resend/")
@login_required
@min_role("staff")
def resend_invite(user_id: int):
    user = User.get_for_church(g.church.id, user_id)
    if user is None:
        abort(404)

    send_set_password(user, current_user)
    db.session.commit()

    flash(SETTINGS["account_resent"].format(email=user.email), "notice")
    return _back_from("accounts")


@bp.post("/accounts/<int:user_id>/temp-password/")
@login_required
@min_role("staff")
def temporary_password(user_id: int):
    """Hand somebody a password to use once.

    For a person whose email is dead, or who is standing in front of you. The
    system generates it; staff never choose one, because a password a staff
    member picks becomes a password two people know and is usually one the
    person already uses elsewhere.
    """
    from app.models.audit import PASSWORD_RESET

    user = User.get_for_church(g.church.id, user_id)
    if user is None:
        abort(404)

    if user.id == current_user.id:
        flash(SETTINGS["account_temp_self"], "error")
        return _back_from("accounts")

    raw = user.issue_temporary_password()

    # The password itself is deliberately not in the audit entry. The log is
    # designed to be read, kept, and exported; a working password in it is
    # worse than no log.
    record(
        PASSWORD_RESET,
        f"A temporary password was issued for {user.name}",
        actor=current_user,
        subject_type="user", subject_id=user.id, subject_label=user.name,
        detail="They must choose their own before they can use the app.",
    )
    db.session.commit()

    # Shown once, on this screen, and never again.
    flash(
        SETTINGS["account_temp_made"].format(name=user.name, password=raw),
        "notice",
    )
    return _back_from("accounts")


@bp.post("/email/test/")
@login_required
@min_role("staff")
def email_test():
    """Send one email to the person pressing the button, right now.

    The answer on screen is the provider's own, so "domain not verified" or
    "invalid API key" shows up here instead of in a log nobody opens. It goes
    through the outbox like everything else, so a test that fails is visible
    in the list below with the same error.
    """
    from app.mail import NotQueued, queue, send_pending
    from app.models import OutboxMessage

    try:
        message = queue(
            church_id=g.church.id,
            category="account",
            subject=SETTINGS["email_test_subject"].format(church=g.church.name),
            body_text=SETTINGS["email_test_body"].format(
                name=current_user.name, church=g.church.name
            ),
            to_email=current_user.email,
            to_name=current_user.name,
            actor=current_user,
        )
    except NotQueued as exc:
        flash(SETTINGS["email_test_not_queued"].format(reason=exc), "error")
        return _back("email")

    db.session.commit()
    # Sent here rather than after the request, so the result can be shown.
    g.pop("_outbox_ready", None)
    message_id = message.id

    try:
        send_pending(limit=1, message_ids=[message_id])
    except Exception as exc:  # the provider, the network, or the key
        db.session.rollback()
        current_app.logger.exception("Test email failed")
        flash(SETTINGS["email_test_failed"].format(error=str(exc)[:300]), "error")
        return _back("email")

    sent = db.session.get(OutboxMessage, message_id)
    if sent.status == "sent":
        key = "email_test_sent" if sent.provider_message_id != "console" else "email_test_console"
        flash(SETTINGS[key].format(email=sent.to_email), "notice")
    else:
        why = explain(sent.last_error)
        text = SETTINGS["email_test_failed"].format(error=(sent.last_error or "")[:300])
        if why:
            text += " " + SETTINGS[f"email_why_{why}"]
        flash(text, "error")
    return _back("email")


RETRY_WINDOW_DAYS = 3


@bp.post("/email/retry/")
@login_required
@min_role("staff")
def email_retry():
    """Put recently failed email back in line and send it now.

    For the morning after a delivery problem is fixed: the people who signed
    up while it was broken should get their link without signing up again.
    Limited to three days, which is how long a confirmation link lasts; older
    mail is stale and resending it would confuse more than it helps.
    """
    from datetime import timedelta

    from app.mail import send_pending
    from app.models import OutboxMessage
    from app.models.base import utcnow

    cutoff = utcnow() - timedelta(days=RETRY_WINDOW_DAYS)
    stuck = db.session.scalars(
        db.select(OutboxMessage).where(
            OutboxMessage.church_id == g.church.id,
            OutboxMessage.status == "failed",
            OutboxMessage.queued_at >= cutoff,
        )
    ).all()
    if not stuck:
        flash(SETTINGS["email_retry_none"], "notice")
        return _back("email")

    ids = []
    for message in stuck:
        message.status = "queued"
        message.attempts = 0
        message.claim_token = None
        message.claimed_at = None
        ids.append(message.id)
    db.session.commit()

    try:
        counts = send_pending(limit=len(ids), message_ids=ids)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Retry send failed; left for the worker")
        counts = {"sent": 0, "failed": 0, "retrying": len(ids)}

    flash(
        SETTINGS["email_retry_done"].format(
            total=len(ids),
            sent=counts.get("sent", 0),
            failed=counts.get("failed", 0) + counts.get("retrying", 0),
        ),
        "notice" if counts.get("sent") == len(ids) else "error",
    )
    return _back("email")


@bp.get("/notification-service/")
@login_required
@min_role("staff")
def push_service():
    """What the notification service itself has, asked of the service.

    Separate from the settings page and from the member check screen, and
    deliberately a page somebody opens rather than a panel that loads with
    everything else. It makes two outbound requests, so putting it on the
    settings page would mean every settings load waits on a third party and
    breaks when that third party is slow.

    Staff only, because it reports how the church's push is configured.
    Read-only: see `app/push/diagnose.py`.
    """
    from app.push.diagnose import diagnose

    found = diagnose(
        current_app.config.get("ONESIGNAL_APP_ID") or "",
        current_app.config.get("ONESIGNAL_API_KEY") or "",
        current_user.push_external_id,
    )
    return render_template(
        "settings/push_service.html",
        church=g.church,
        content=SETTINGS,
        found=found,
        active="settings",
    )


@bp.post("/text-messages/")
@login_required
@min_role("staff")
def save_sms_contact():
    """The customer care contact a carrier requires on the opt-in page.

    Staff only and audited, for the same reason as the Android fields: these
    do not break anything visible, they decide whether the public opt-in page
    will take a sign-up at all. A church that finds its page closed needs to
    be able to see who last changed these and when.
    """
    church = g.church
    before = (church.sms_support_phone, church.sms_support_email)

    church.sms_support_phone = (
        request.form.get("sms_phone") or "").strip() or None
    church.sms_support_email = (
        request.form.get("sms_email") or "").strip().lower() or None
    after = (church.sms_support_phone, church.sms_support_email)

    if after != before:
        record(
            BRAND_CHANGED,
            "Text message contact changed",
            actor=current_user,
            subject_type="church",
            subject_id=church.id,
            subject_label=church.name,
            detail=(
                "opt-in page open" if church.sms_optin_ready
                else "opt-in page closed, a field is missing"
            ),
        )
    db.session.commit()
    flash(
        SMS_SETTINGS["saved"] if church.sms_optin_ready
        else SMS_SETTINGS["incomplete"],
        "notice" if church.sms_optin_ready else "error",
    )
    return _back("text-messages")
