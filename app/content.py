"""Every word the shell renders lives here, not in a template.

Copy edits never touch markup. A change to a nav label, a section heading, or
a placeholder line is a change to a Python list in this file.

`increment` on a nav item is the build increment that turns that item from a
placeholder into a working screen, per spec v3 section D.1. It is shown in the
UI on purpose: a pastor walking the shell should be able to see what is
finished and what is scheduled, rather than clicking into empty rooms.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.user import ROLES


@dataclass(frozen=True)
class NavItem:
    key: str
    label: str
    group: str
    increment: int
    icon: str
    # Which roles see this item at all. A member never renders a link to the
    # staff roster, so there is no link to guess at and no 403 to hit. The
    # route still checks the role; the nav is presentation, not enforcement.
    roles: frozenset = frozenset(ROLES)
    ready: bool = False


STAFF_ONLY = frozenset({"staff"})
STAFF_AND_LEADERS = frozenset({"staff", "leader"})
EVERYONE = frozenset(ROLES)


# Groups render in this order.
NAV_GROUPS = ["Lead", "Run", "Manage"]

# The menu button, which does two jobs at two widths. On a wide screen it
# narrows the sidebar to its icons and widens it again; on a phone it slides
# the whole thing in over the page. One button because it is one idea to the
# person pressing it: show me the menu, get it out of the way.
NAV_UI = {
    "menu": "Menu",
    "open_menu": "Open the menu",
    "close_menu": "Close the menu",
    "collapse": "Narrow the menu",
    "expand": "Widen the menu",
}

NAV_ITEMS: list[NavItem] = [
    NavItem("dashboard", "Dashboard", "Lead", 3, "dash", EVERYONE, ready=True),
    NavItem("people", "People", "Lead", 2, "people", STAFF_AND_LEADERS, ready=True),
    NavItem("groups", "Groups", "Lead", 9, "people", STAFF_AND_LEADERS, ready=True),
    NavItem("services", "Services", "Run", 10, "serv", STAFF_AND_LEADERS, ready=True),
    NavItem("kids", "Kids", "Run", 11, "kids", STAFF_AND_LEADERS, ready=True),
    NavItem("giving", "Giving", "Run", 7, "give", STAFF_ONLY, ready=True),
    NavItem("resources", "Resources", "Run", 6, "res", STAFF_AND_LEADERS, ready=True),
    NavItem("messages", "Messages", "Manage", 12, "msg", STAFF_AND_LEADERS, ready=True),
    NavItem("settings", "Settings", "Manage", 15, "set", STAFF_ONLY, ready=True),
]


# Where a nav item points once it is real. Items absent from this map fall
# through to the increment placeholder.
NAV_ENDPOINTS = {
    "dashboard": "shell.index",
    "people": "people.index",
    "resources": "resources.index",
    "giving": "giving.index",
    "groups": "groups.index",
    "services": "services.index",
    "kids": "kids.index",
    "messages": "messages.index",
    "settings": "settings.index",
}


def nav_for(user) -> list[NavItem]:
    """The navigation one user can see. Anonymous users see nothing."""
    if user is None or not getattr(user, "is_authenticated", False):
        return []
    return [item for item in NAV_ITEMS if user.role in item.roles]


INCREMENT_NAMES = {
    0: "Foundation and tenancy",
    1: "Identity and roles",
    2: "People, households, stages",
    3: "Stuck engine, next steps, contact log",
    4: "Outbox and notification preferences",
    5: "Member app shell",
    6: "Resources, reader, progress",
    7: "Tithely link out",
    8: "Bible, NIV via YouVersion with WEB fallback",
    9: "Groups",
    10: "Services, songs, teams",
    11: "Kids check in",
    12: "Messaging",
    13: "Tithely read only sync",
    14: "Sequences and automations",
    15: "Settings, support, audit surface",
}


# Icons, lifted verbatim from the approved interactive demo so the shell
# and the demo are visually identical. Stroke color is inherited, so these
# carry no brand information and do not violate the token rule.
ICONS: dict[str, str] = {
    # Markers beside a conversation in the messaging sidebar. SVG rather
    # than a glyph: a numeric HTML entity reads as a hex colour to the brand
    # guard in `test_brand.py`, and that guard is worth more than the two
    # characters it costs here.
    "chat_everyone": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.7" stroke-linecap="round"><path d="M4 9h16M4 15h16'
        'M10 3L8 21M16 3l-2 18"/></svg>'
    ),
    "chat_room": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.7"><rect x="4" y="10" width="16" height="10" rx="2"/>'
        '<path d="M8 10V7a4 4 0 018 0v3"/></svg>'
    ),
    "chat_direct": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.7"><circle cx="12" cy="8" r="3.4"/>'
        '<path d="M5 20c0-3.6 3.1-6 7-6s7 2.4 7 6"/></svg>'
    ),
    "dashboard": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="3" width="7" height="9" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="12" width="7" height="9" rx="2"/><rect x="3" y="16" width="7" height="5" rx="2"/></svg>'
    ),
    "groups": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>'
    ),
    "people": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5"/><path d="M16 5.5a3 3 0 010 5.6"/><path d="M18 14.5c2 .8 3 2.6 3 5"/></svg>'
    ),
    "services": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 9h18M8 4v5"/></svg>'
    ),
    "kids": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="8" r="3.4"/><path d="M5 20c0-3.6 3.1-6 7-6s7 2.4 7 6"/></svg>'
    ),
    "giving": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 21s-7-4.4-7-9.4A4.1 4.1 0 0112 9a4.1 4.1 0 017 2.6c0 5-7 9.4-7 9.4z"/></svg>'
    ),
    "resources": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 5.5A2 2 0 016 4h5v16H6a2 2 0 01-2-2z"/><path d="M20 5.5A2 2 0 0018 4h-5v16h5a2 2 0 002-2z"/></svg>'
    ),
    "messages": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M20 15a3 3 0 01-3 3H8l-4 3V6a3 3 0 013-3h10a3 3 0 013 3z"/></svg>'
    ),
    "settings": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.6 1.6 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.6 1.6 0 00-2.7 1.1 2 2 0 11-4 0 1.6 1.6 0 00-2.7-1.1l-.1.1a2 2 0 11-2.8-2.8l.1-.1A1.6 1.6 0 003 15a2 2 0 010-4 1.6 1.6 0 001.1-2.7l-.1-.1a2 2 0 112.8-2.8l.1.1A1.6 1.6 0 009.6 4.4a2 2 0 014 0 1.6 1.6 0 002.7 1.1l.1-.1a2 2 0 112.8 2.8l-.1.1A1.6 1.6 0 0021 11a2 2 0 010 4z"/></svg>'
    ),

    # The member app's rows. Same dictionary as the staff sidebar's, because
    # two icon sets drift and a church ends up with one bell on one screen
    # and a different bell on another.
    #
    # Drawn on the same 24 grid at the same stroke weight as everything
    # above. A row's icon is the thing that makes a list scannable without
    # reading it, which only works if they look like one family.
    "person": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.6"/><path d="M4.5 20c0-3.6 3.4-6 7.5-6s7.5 2.4 7.5 6"/></svg>'
    ),
    "family": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="8" r="2.8"/><circle cx="17" cy="9.5" r="2.2"/><path d="M2.5 19c0-3 2.5-5 5.5-5s5.5 2 5.5 5"/><path d="M16 14.5c2.8 0 5 1.8 5 4.5"/></svg>'
    ),
    "serving": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11V5.5a1.5 1.5 0 013 0V11"/><path d="M12 11V4.5a1.5 1.5 0 013 0V11"/><path d="M15 11V6.5a1.5 1.5 0 013 0V13c0 4.4-2.6 7-6.5 7S5 17.4 5 13v-2a1.5 1.5 0 013 0v1"/></svg>'
    ),
    "mail": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 7.5l8.5 6 8.5-6"/></svg>'
    ),
    "bell": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M18 9a6 6 0 10-12 0c0 5-2 6.5-2 6.5h16S18 14 18 9"/><path d="M13.7 19a2 2 0 01-3.4 0"/></svg>'
    ),
    "check": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8.5 12.3l2.4 2.4 4.6-4.9"/></svg>'
    ),
    "block": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><circle cx="12" cy="12" r="8.5"/><path d="M6.2 6.2l11.6 11.6"/></svg>'
    ),
    "lock": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="4.5" y="10.5" width="15" height="9.5" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 018 0v3"/></svg>'
    ),
    "heart": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20s-7-4.4-7-9.2A4 4 0 0112 8.6 4 4 0 0119 10.8c0 4.8-7 9.2-7 9.2z"/></svg>'
    ),
    "book": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2 2 0 016 4h5v15H6a2 2 0 00-2 1.5z"/><path d="M20 5.5A2 2 0 0018 4h-5v15h5a2 2 0 012 1.5z"/></svg>'
    ),
    "chat": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 12.5c0 3.6-3.6 6.5-8 6.5a9.6 9.6 0 01-2.8-.4L4.5 20l1.2-3.3A6.2 6.2 0 014 12.5C4 8.9 7.6 6 12 6s8 2.9 8 6.5z"/></svg>'
    ),
    "hand": (
        '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21a6 6 0 006-6V9.5a1.5 1.5 0 00-3 0V8a1.5 1.5 0 00-3 0V7a1.5 1.5 0 00-3 0v5.5L9.2 11a1.6 1.6 0 00-2.4 2l2.1 2.6A6 6 0 0012 21z"/></svg>'
    ),
}

# Increments that are actually built. The nav reads this to decide whether a
# section is a working screen or a placeholder, so the
# dashboard cannot claim something is shipped that is not.
SHIPPED_INCREMENTS = set(range(16))

SHELL = {
    "title": "Welcome To Your Dashboard",
    "subtitle": "The roster is live. Click any stage to see who is in it.",
    "placeholder_lead": "Not built yet.",
    "placeholder_body": (
        "This screen arrives at increment {increment}, {name}. The navigation "
        "item is here now so the shape of the finished product is visible "
        "while it is being built."
    ),
}


# The staff dashboard, laid out like the approved demo. See app/dashboard.py.
DASHBOARD = {
    "title": "Welcome To Your Dashboard",
    "sunday_today": "Sunday, {date} is today",
    "sunday_tomorrow": "Sunday, {date} is tomorrow",
    "sunday_out": "Sunday, {date} is {days} days out",
    "search": "Search",
    "search_placeholder": "Find a person by name or email",
    "request_support": "Request support",
    "support_subject": "Support request from {church}",

    "rail_heading": "The Journey",
    "rail_intro": "Where all {total} people at {church} are right now. Click a stage to see who is in it.",
    "rail_empty": "Nobody is on the roster yet. Add people from the People tab.",
    # Children sit at the end of the rail, counted on their own. A child is
    # not at a stage of anything; they are somebody's kid.
    "kids_label": "Kids",
    "kids_meaning": "Children on the roster, ready for check-in.",
    "youth_label": "Youth",
    "youth_meaning": "Thirteen and over, counted apart from the kids.",
    "kids_note": "In families",
    # Youth are in families too, and saying so twice down a row reads as a
    # copy-paste rather than a fact. This says the thing a pastor would
    # actually want on the youth segment.
    "youth_note": "13 and over",
    "open_people": "Open People",
    "stage_stuck": "{count} stuck",
    "stage_moving": "Moving",
    # Somebody asked, rather than a rule noticing. Shown above the flags.
    "support_heading": "Asked for a pastor",
    "support_intro": "These people asked. Open their record to read it and mark it dealt with.",
    "support_urgent": "Urgent",
    "support_waiting_today": "Asked today",
    "support_waiting_one": "Waiting 1 day",
    "support_waiting": "Waiting {days} days",
    "support_see_all": "All open requests",
    # Shown when nobody has asked for a pastor and the stuck list is switched
    # off, so this card has nothing else to fall back on. See `stuck_enabled`
    # in app/stages.py.
    "support_empty": "Nobody has asked for a pastor this week.",
    "support_previous": "Previous requests",

    "footer_stuck": "people flagged as stuck too long",
    # Staff follow-ups, said as staff follow-ups. This line and the tile above
    # it both read "next steps taken" and counted different things: this one
    # counts tasks a staff member ticked off, the tile counts what the
    # congregation did. Two numbers under the same words on one screen.
    "footer_steps": "staff follow-ups completed in the last 7 days",
    "footer_unowned": "people with no owner",

    "tile_attendance": "Attendance last Sunday",
    "tile_guests": "First time guests",
    "empty_guests": "See the connect cards",
    "tile_next_steps": "Next steps taken",
    "tile_giving": "Giving month to date",
    "trend_attendance_up": "Up {n}% over 4 weeks",
    "trend_attendance_down": "Down {n}% over 4 weeks",
    "trend_attendance_flat": "Level with the last 4 weeks",
    "trend_week_up": "Up {n} from last week",
    "trend_week_down": "Down {n} from last week",
    "trend_week_flat": "Same as last week",
    "trend_giving_up": "Up {n}% vs last month",
    "trend_giving_down": "Down {n}% vs last month",
    "trend_giving_flat": "Level with last month",
    "empty_attendance": "Add last Sunday's headcount",
    # Shown under the attendance number when there is no trend line yet,
    # because the number is a link now and a link with nothing under it
    # looks like a tile that failed to finish loading.
    "attendance_history": "See every week",
    "metrics_link": "See every number, week and month",
    "empty_giving": "Connect giving to see this",

    "health_heading": "Church health",
    "health_of": "{score} of 100",
    "health_next_step": "People taking a next step",
    "health_grouped": "Members in a group",
    "health_serving": "Adults serving",
    "health_guests_48h": "Guests contacted within 48 hours",
    "health_hint_next_step": "Moved a stage or finished a next step in the last 90 days.",
    "health_hint_grouped": "Of the people at Member or beyond, how many are in an active group.",
    "health_hint_serving": "Of everyone who is not a child, how many are on an active team.",
    "health_hint_guests_48h": "Of first time guests in the last 90 days, how many had a logged contact within two days.",
    "weakest_next_step": "People taking a next step is the weakest number. {gap} people have not moved in 90 days.",
    "weakest_grouped": "Members in a group is the weakest number. {gap} members are not in a group yet.",
    "weakest_serving": "Adults serving is the weakest number. {gap} adults are not on a team yet.",
    "weakest_guests_48h": "Guest follow up is the weakest number. {gap} recent guests waited more than two days to hear from anyone.",
    "health_empty": "Health fills in as people, groups, and teams are added.",

    "auto_intro": "{count} messages went out this week. None of them were written on a Monday morning.",
    "auto_intro_none": "Nothing has gone out on its own this week yet.",
    "auto_all_active": "All active",
    "auto_badge": "AUTO",
    "auto_trigger": "Starts when someone becomes a {stage}, {steps} messages over {days} days",
    "auto_sent": "{count} sent this week",
}


# ---------------------------------------------------------------------------
# The email formatting toolbar.
#
# Its own dictionary, handed to every template as `fmt`, because the toolbar
# appears on screens that belong to different areas of the app and each of
# those passes its own `content`. Copying seven labels into three dictionaries
# is three places for the word on a button to stop matching the character it
# inserts.
#
# The button labels are the names people already use for these things. Not
# "unordered list", which is a word from a specification, and not an icon,
# because the icon for a dashed list does not exist.
# ---------------------------------------------------------------------------
FORMAT = {
    "aria": "Formatting",
    "bold": "Bold",
    "italic": "Italic",
    "heading": "Heading",
    "bullets": "Bullets",
    "numbers": "Numbers",
    "dashes": "Dashes",
    "quote": "Quote",
    # Says what the buttons do rather than only naming them, because the
    # markers are the real feature: somebody who knows them can write a
    # formatted email on a phone, where the toolbar is a cramped row.
    "hint": (
        "Or type it: - bullets, 1. numbers, -- dashes, # heading, "
        "> quote, **bold**, *italic*."
    ),
}


AUTH = {
    "title": "Sign in",
    "subtitle": "Use the address your church has on file.",
    "email_label": "Email address",
    "password_label": "Password",
    "remember_label": "Keep me signed in on this device",
    "submit_label": "Sign in",

    "email_required": "Enter your email address.",
    "email_invalid": "That does not look like an email address.",
    "password_required": "Enter your password.",

    # One message for every failure. Distinguishing "no such account" from
    # "wrong password" tells an outsider who attends this church.
    "failed": "That email and password do not match. Check both and try again.",
    "locked": (
        "Too many attempts. This account is locked for 15 minutes. "
        "If you need in sooner, ask a staff member to reset your password."
    ),
    "login_required": "Sign in to see that page.",
    "signed_out": "You are signed out.",
    "forbidden_title": "You do not have access to that",
    "forbidden_body": (
        "Your account does not include this area. If you think it should, "
        "ask a staff member at your church to change your access."
    ),

    "forgot_link": "Forgot your password?",
    "help_link": "Help",

    # Creating an account
    # One message whether or not the address already has an account. Otherwise
    # the form is a way to find out who attends.
    "join_name_required": "We need a name to put on your account.",

    "joined_event": "Created their own account",
    "joined_detail": "Signed up through the app and confirmed their email.",
    "verify_bad_title": "That link will not work",
    "verify_bad": (
        "Confirmation links last three days and work once. This one has "
        "expired, has already been used, or was mistyped."
    ),

    "change_title": "Choose your own password",
    "change_body": (
        "You signed in with a temporary password. Pick one only you know and "
        "you are in."
    ),
    "change_submit": "Set it and continue",
    "change_done": "Done. That is your password now.",
    "change_same": "That is the temporary one. Pick something else.",

    "unverified_title": "Confirm your email first",
    "unverified": (
        "We sent a link to your address when you signed up. Open it and you "
        "are in. Nothing else is needed."
    ),
    "unverified_resend": "Send it again",
    "unverified_sent": "On its way. Check your inbox and your spam folder.",

    "join_link": "New here? Create an account",
    "request_link": "New here? Request an account",

    # Creating an account
    "join_title": "Create your account",
    "join_subtitle": "Takes a minute. We will email you a link to confirm it.",
    "join_name": "Your name",
    "join_submit": "Create it",
    "join_back": "Already have an account? Sign in",
    "join_closed_title": "Accounts are set up by the church",
    "join_closed": (
        "This church creates accounts for its people rather than letting "
        "anyone sign themselves up. Ask the church office and they will set "
        "yours up."
    ),
    # One message whether or not the address already has an account. Anything
    # else turns the form into a way to find out who attends.
    "join_sent": (
        "Check your email. If that address can be used here, a confirmation "
        "link is on its way. It works once and lasts three days."
    ),

    "verify_title": "Confirm your email",
    "verify_done": "You are all set. Welcome.",
    "verify_bad_link_title": "That link will not work",
    "verify_bad_link": (
        "Confirmation links last three days and work once. This one has "
        "expired, has already been used, or was mistyped."
    ),
    "verify_resend": "Send me a new link",
    "verify_needed_title": "Confirm your email first",
    "verify_needed": (
        "We sent a link to the address you signed up with. Open it and you "
        "are in."
    ),
    "verify_resent": "Sent. Check your email.",

    "verify_email_subject": "Confirm your account at {church}",
    "verify_email_body": (
        "Hello {name},\n\n"
        "Somebody created an account at {church} with this address. Open this "
        "link to confirm it:\n\n"
        "{link}\n\n"
        "The link works once and lasts three days.\n\n"
        "If this was not you, ignore this message. Nothing was created that "
        "can be used without opening the link above.\n\n"
        "{church}"
    ),

    # Request a reset
    "forgot_title": "Reset your password",
    "forgot_subtitle": "We will email you a link. It works once and lasts an hour.",
    "forgot_submit": "Send the link",
    "forgot_back": "Back to sign in",
    # One message whether or not the address has an account. Anything else
    # turns this form into a way to find out who attends the church.
    "forgot_sent": (
        "If that address has an account here, a reset link is on its way. "
        "Check your inbox, and your spam folder if it is not there."
    ),

    # Set a new one
    "reset_title": "Choose a new password",
    "reset_subtitle": "At least 12 characters. Length helps more than symbols do.",
    "reset_password": "New password",
    "reset_confirm": "Type it again",
    "reset_submit": "Save it and sign in",
    "reset_mismatch": "Those two do not match.",
    "reset_done": "Password changed. You are signed in.",
    "reset_signed_out_elsewhere": (
        "Anywhere else you were signed in has been signed out."
    ),

    "reset_bad_link_title": "That link will not work",
    "reset_bad_link": (
        "Reset links last an hour and work once. This one has expired, has "
        "already been used, or was mistyped. Ask for a new one."
    ),
    "reset_try_again": "Send a new link",

    # The email itself
    "reset_email_subject": "Reset your password at {church}",
    "reset_email_body": (
        "Hello {name},\n\n"
        "Somebody asked to reset the password for your {church} account. "
        "Open this link to choose a new one:\n\n"
        "{link}\n\n"
        "The link works once and expires in {minutes} minutes.\n\n"
        "If this was not you, nothing has changed and you can ignore this "
        "message. Your current password still works.\n\n"
        "{church}"
    ),
    "sign_out": "Sign out",

    # Notifications
    "push_heading": "Notifications on this device",
    "push_hint": (
        "A short note on your lock screen when something needs you. It never "
        "says anything private, only enough to open the app."
    ),
    "push_on": "Turn them on",
    "push_off": "Turn them off on this device",
    "push_enabled": "On for this device",
    "push_devices": "On for {count} of your devices",
    "push_none": "Off",
    "push_blocked": (
        "Your browser is blocking notifications. Turn them back on in your "
        "browser settings for this site, then come back here."
    ),
    "push_unsupported": (
        "This browser cannot do notifications. On an iPhone, add the app to "
        "your home screen first and open it from there."
    ),
    "push_saved": "Notifications are on for this device.",
    "push_removed": "Notifications are off for this device.",

    # Deleting an account
    "privacy_link": "What is stored about you",
    "delete_heading": "Delete your account",
    "delete_body": (
        "This removes your login straight away and signs you out everywhere. "
        "You will not be able to sign in again unless the church sets you up "
        "a new one."
    ),
    "delete_record": (
        "Your record at {church} belongs to the church, in the same way a "
        "paper roll would, so it stays. Ask the office if you want that "
        "removed too and they will do it."
    ),
    "delete_confirm_label": "Type your password to confirm",
    "delete_button": "Delete my account",
    "delete_wrong_password": "That password is not right, so nothing was deleted.",
    "delete_done": "Your account is deleted. Thanks for letting us know.",
    "delete_last_staff": (
        "You are the only staff account at this church. Deleting it would "
        "lock everybody out, so make somebody else staff first."
    ),
    "delete_gone_title": "Your account is deleted",
    "delete_gone": (
        "It is gone. If you change your mind, ask {church} and they will set "
        "you up again."
    ),
}


PEOPLE = {
    "title": "People",
    "subtitle": "Every person, and the step they are on.",

    # The printed roster report
    "report": "Download report",
    "report_hint": (
        "A printed sheet of everyone with their household, when a child of "
        "theirs was last in kids, when they last served and when somebody "
        "last wrote anything down. Grouped by stage. Follows whichever "
        "filter is on."
    ),
    "report_all": "Everyone, by stage",
    "report_one": "{label} only",
    # The CSV export. Named by what it is for rather than what it is: a
    # church administrator asks for "the roster in a spreadsheet", not for
    # a comma separated values file.
    "export": "Export to CSV",
    "export_title": "Download everybody on this list as a spreadsheet",
    "export_logged": "Exported {n} people to a spreadsheet",
    "export_all": "Everybody",
    "report_kids": "Kids",
    "report_youth": "Youth",

    "rail_heading": "The Journey",
    "rail_intro": (
        "Where all {total} people at {church} are right now. "
        "Click a stage to see who is in it."
    ),
    "rail_empty": (
        "Nobody is on the roster yet. Import a CSV or add people one at a "
        "time, and this rail fills in."
    ),

    "kids_label": "Kids",
    "kids_meaning": "Children on the roster, ready for check-in.",
    "youth_label": "Youth",
    "youth_meaning": "Thirteen and over, counted apart from the kids.",
    "kids_filter": "Kids",
    "youth_filter": "Youth",
    "kids_tag": "Child",
    "kids_age": "{years} yrs",
    "kids_age_one": "1 yr",
    "kids_no_age": "No birthday on file",
    "kids_empty": "No children on the roster yet. Parents add their own from the app, and staff can add them here.",

    "search_placeholder": "Search by name or email",
    "all_stages": "All stages",
    "clear_filter": "Clear",

    "col_person": "Person",
    "col_stage": "Stage",
    "col_household": "Household",
    "col_time": "Time in stage",

    "no_results": "Nobody matches that.",
    "no_results_hint": "Try a shorter search, or clear the stage filter.",

    "days_in_stage": "{days} days",
    "one_day_in_stage": "1 day",
    "today_in_stage": "Today",

    # Person detail
    "snapshot": "Snapshot",

    # The office correcting somebody's details.
    #
    # Worded as a correction, not as data entry. Staff open this because an
    # email bounced or a card was misread, so the hints say what each field
    # is for rather than what it is called.
    "contact_edit": "Edit information",
    "contact_first": "First name",
    "contact_last": "Last name",
    "contact_email": "Email",
    "contact_email_hint": (
        "Where the church writes to them. Not what they sign in with: that "
        "is on the account below and changing one does not change the other."
    ),
    "contact_phone": "Phone",
    "contact_save": "Save",
    "contact_saved": "Saved.",
    "contact_unchanged": "Nothing changed.",
    "contact_email_bad": "That does not look like an email address.",
    "contact_field_name": "name",
    "contact_field_email": "email",
    "contact_field_phone": "phone",
    "contact_event": "Details corrected",
    "contact_event_detail": "{fields} changed by staff.",
    # Said after the save, never instead of it. A household genuinely shares
    # one address, so this is worth knowing and not worth refusing.
    "contact_shared": (
        "{name} has this address too. A login can only be matched to one "
        "person by email, so neither will match automatically."
    ),
    "contact_login_differs": (
        "They still sign in as {email}. Changing that is on the account "
        "below."
    ),

    # Signing in, on somebody's own profile.
    #
    # The controls themselves are the ones from Settings and carry the same
    # labels, read from SETTINGS so there is one wording for each. What is
    # new here is the framing: Settings asks "who has an account", a profile
    # asks "can this person sign in", which is the question staff are holding
    # when somebody is standing in front of them.
    "account_heading": "Signing in",
    "account_none": "No account yet, so they cannot sign in.",
    "account_create": "Set up an account",
    "account_create_hint": (
        "We email them a link to pick their own password. You never type "
        "one, so it is never a password two people know."
    ),
    "account_no_email": (
        "Add an email address above before setting up an account. That "
        "address is how they sign in and how the link reaches them."
    ),
    "account_already": "{name} already has an account.",
    "account_role": "What they can do",
    # The account's address, shown only when it differs from the roster
    # record's. The same in both places is the normal case and saying so
    # twice is noise; different is worth knowing, because the one they sign
    # in with is the account's.
    "account_signs_in_as": "Signs in as {email}",
    "account_is_you": "This is your own account.",

    # Two things a human knows and the system cannot work out. Giving arrives
    # from an outside platform and misses anybody who gives by transfer or in
    # an envelope; a background check happens entirely outside this app.
    # Where this person goes next, on the snapshot. The label is "Next step"
    # rather than "Next stage" because that is the question a pastor is
    # actually asking when they open somebody's profile.
    "next_step_heading": "Next step",
    "next_step_end": "At the end of the rail",

    "flags_heading": "Marked by staff",
    "flag_giver": "Regular tither",
    "flag_giver_hint": (
        "What you know, not what the gift list adds up to. Somebody giving "
        "by bank transfer or in an envelope does not show up there."
    ),
    "flag_volunteer": "Regular volunteer",
    "flag_volunteer_hint": (
        "Serving most weeks, whether or not they are on the schedule. The "
        "man who runs sound every Sunday and has never been asked counts."
    ),
    # Said on the form, before the box is ticked. This is the only control on
    # a profile that changes the record it is not sitting on, and a warning
    # that appears in the flash afterwards is read by somebody who has
    # already done it.
    # Both rules, in the order they fire, because somebody reading this is
    # about to tick one box and the two outcomes are different stages.
    "flag_rule_hint": (
        "Ticking Regular volunteer moves this person to Volunteer. Ticking "
        "both of the above moves them to Disciple. Unticking one later does "
        "not move them back."
    ),
    "flag_stage_flash": "Saved. {name} moved from {frm} to {to}.",
    "flag_check": "Background check ordered",
    "flag_check_hint": "Tick this the day it goes in, so the wait is visible.",
    "flag_check_on_date": "Ordered {date}",
    "flag_check_waiting": "Waiting {days} days",
    "flag_save": "Save",
    "flag_saved": "Saved for {name}.",
    "flag_none": "Nothing marked",

    "flag_event": "Staff marking changed",
    "flag_giver_on": "Marked as a regular tither",
    "flag_giver_off": "No longer marked as a regular tither",
    "flag_volunteer_on": "Marked as a regular volunteer",
    "flag_volunteer_off": "No longer marked as a regular volunteer",
    "flag_check_on": "Background check marked as ordered",
    "flag_check_off": "Background check no longer marked as ordered",
    "flag_group_changed": "Moved from {before} to {after}",
    "flag_group_set": "Kids or youth set by hand",

    # The kids/youth line on a child's own record. Three states: work it out
    # from the birthday, or say which it is.
    "youth_group_label": "Kids or youth",
    "youth_group_auto": "Work it out from their birthday (currently {group})",
    "youth_group_kid": "Kids",
    "youth_group_youth": "Youth",
    "youth_group_adult": "Adults",
    "youth_group_hint": (
        "Anyone {age} or over counts as youth once their birthday is on "
        "file. Set it by hand for a child with no birthday recorded, or when "
        "the age is not the right answer for them."
    ),
    "timeline": "Timeline",
    # ---- Pastoral requests --------------------------------------------------
    "timeline_count": "{count} entries",
    "timeline_one": "1 entry",

    "support_heading": "Asked for pastoral support",
    "support_open_pill": "Waiting",
    "support_answered_pill": "Dealt with",
    "support_asked_on": "Asked {when}",
    "support_kind_line": "What would help: {kind}",
    "support_contact_line": "Prefers: {contact}",
    "support_answer": "Mark as dealt with",
    "support_reopen": "Reopen it",
    "support_answered": "Marked as dealt with. {name}'s request is off the dashboard.",
    "support_answered_by": "{name} marked this dealt with on {when}.",
    "support_answered_event": "Answered their pastoral support request",
    "support_already": "{name} already marked this dealt with.",
    "support_reopened": "Back on the dashboard.",
    "support_none": "Nothing asked for yet.",
    "support_list_title": "Pastoral requests",
    "support_list_subtitle": "Who is waiting, and what has already been dealt with.",
    "support_list_empty": "Nobody is waiting on a pastor right now.",
    "support_list_waiting": "Waiting",
    "support_list_done": "Already dealt with",
    "support_list_done_none": "Nothing has been marked dealt with yet.",
    "support_list_done_by": "Dealt with by {name} on {when}",
    "support_list_count": "Showing the last {count}.",
    "support_private": (
        "What somebody writes here is read by staff and leaders on this "
        "screen only. It is never emailed and never posted."
    ),

    # ---------------------------------------------------------------------
    # The weekly prayer list.
    #
    # A working screen rather than a dashboard. It is read on a Tuesday
    # morning by whoever prays through the week's check-ins, so it is
    # ordered to be worked down and it keeps a name against each one that
    # has been prayed for. Deliberately separate from pastoral requests:
    # mixing sixty routine check-ins into the queue that holds "something
    # urgent" is how the urgent one gets missed.
    # ---------------------------------------------------------------------
    "prayer_list_title": "Prayer check-ins",
    "prayer_list_subtitle": (
        "What people asked prayer for this week. Read here, never emailed."
    ),
    "prayer_week_of": "Week of {when}",
    "prayer_this_week": "This week",
    "prayer_list_empty": "Nobody has checked in this week yet.",
    "prayer_list_none_ever": (
        "No prayer check-ins yet. They appear here as people send them from "
        "the app."
    ),
    "prayer_count": "{done} of {total} prayed for",
    "prayer_mark": "Mark prayed for",
    "prayer_unmark": "Undo",
    "prayer_marked_by": "{name} prayed for this on {when}",
    "prayer_marked_anon": "Marked prayed for on {when}",
    "prayer_already_marked": "{name} already marked this one.",
    "prayer_marked_flash": "Marked. {name}'s check-in is done for this week.",
    "prayer_unmarked_flash": "Put back on the list.",
    "prayer_wants_contact": "Asked for somebody to reach out",
    "prayer_other_weeks": "Other weeks",
    "prayer_private": (
        "A prayer check-in is read by staff and leaders on this screen "
        "only. It is never emailed, never pushed to a phone, and never "
        "posted to a group."
    ),
    # On the person's own page. No empty state: like the pastoral section
    # above it, the card is simply not on the screen when there is nothing
    # in it, rather than taking up room to say so.
    "prayer_person_heading": "Prayer check-ins",

    "household": "Household",
    "no_household": "Not linked to a household",
    "household_alone": "The only person in this household",

    # Linking somebody to a family. The duplicate-profile fix: put the second
    # record's family on the first, then archive the second.
    # ---- The family's check-in code -----------------------------------------
    # Staff need to read a family's code at the desk when a parent has
    # forgotten it, and a staff member who is also a parent has one of their
    # own. Identification, not authorization: see app/checkin_pin.py.
    "code_label": "Check-in code",
    "code_none": "No check-in code yet",
    "code_create": "Create a code",
    "code_rotate": "Replace this code",
    "code_rotate_hint": (
        "Use this when a family thinks somebody else knows their code, or "
        "when custody has changed. The old code stops working straight away "
        "and the family need to be told the new one."
    ),
    "code_created": "{household} now has the check-in code {code}.",
    "code_rotated": "{household} has a new check-in code: {code}. The old one no longer works.",
    "code_audit": "Check-in code replaced for {household}",
    "code_no_household": "Link them to a family first. A check-in code belongs to a household, not a person.",
    "code_what_it_is": "A family says this at the kiosk. It is not a password: it identifies the family, it does not authorise a pickup.",

    "household_change": "Change",
    "household_pick": "Move them into a family",
    "household_none_option": "No household",
    "household_new_label": "Or start a new family",
    "household_new_placeholder": "The Tanksley family",
    "household_save": "Save",
    "household_count": "{name} ({count})",
    "household_count_one": "{name} (1)",
    "household_moved": "{name} is now in {household}.",
    "household_started": "Started {household} with {name} in it.",
    "household_removed": "{name} is no longer in a household.",
    "household_already": "{name} is already in {household}.",
    "household_needs_name": "A family needs a name.",
    "household_unknown": "We could not find that household.",
    "household_event": "Household changed",
    "household_event_joined": "Moved into {household}",
    "household_event_left": "Taken out of {household}",
    "household_emptied": "{household} had nobody left in it, so it is gone.",
    "household_hint": (
        "Everyone in a family shares one address and one check-in code. "
        "Moving somebody here does not change anything else about them."
    ),
    "contact": "Contact",
    "no_email": "No email on file",
    "no_phone": "No phone on file",
    "first_seen": "First seen",
    "never_seen": "Not recorded",
    "empty_timeline": "Nothing recorded yet.",

    "move_heading": "Move a stage",
    "move_hint": (
        "Moving someone restarts the clock on how long they have been where "
        "they are."
    ),
    "advance_to": "Move to {stage}",
    "at_end": "At the end of the rail.",

    # Adding somebody by hand
    "add_heading": "Add someone",
    "add_open": "Add someone",
    "add_hint": (
        "For the person who filled in a card on Sunday. Import a spreadsheet "
        "instead if you have a list."
    ),
    "add_first": "First name",
    "add_last": "Last name",
    "add_email": "Email",
    "add_phone": "Phone",
    "add_stage": "Where they are",
    "add_login": "Also let them sign in",
    "add_login_hint": (
        "We email them a link to set their own password. You never type one."
    ),
    "add_role": "What they can do",
    "add_submit": "Add them",
    "add_first_required": "A first name is the one thing we need.",
    "add_done": "{name} is on the roster.",
    "add_done_login": "{name} is on the roster. We emailed them a link to set a password.",
    "add_login_taken": (
        "{name} is on the roster, but {email} already has an account, so no "
        "invite was sent."
    ),
    "add_login_needs_email": (
        "{name} is on the roster. An account needs an email address, so none "
        "was created."
    ),
    "add_event": "Added by {name}",

    # Adding a child. A child record exists for one reason, Sunday check-in,
    # and check-in works off the family, so the family is the one field here
    # that is not optional. The copy says that rather than returning a
    # validation error nobody can act on.
    "add_child": "This is a child",
    "add_child_hint": (
        "A child needs a family, because check-in works off the family and "
        "not the child. Pick the family or name a new one."
    ),
    "add_birthdate": "Birthday",
    "add_notes": "Allergies, medical notes, anything a volunteer should know",
    "child_needs_household": (
        "A child needs a family. Pick one, or type a name to start a new one, "
        "then add them again."
    ),
    "child_first_required": "A first name is the one thing we need.",
    "child_birthday_bad": "That birthday did not look like a date.",
    "child_birthday_future": "That birthday is in the future.",
    "child_unknown": "We could not find that family.",
    "child_full": "A family can hold {max} people. Start a second family if you need more.",
    "child_duplicate": "{name} is already in that family.",
    "child_added": "{name} is in {household} and ready for check-in.",
    "child_added_new": "{name} is in {household}, a new family, and ready for check-in.",
    "child_event": "Added by {name}",
    "child_event_detail": "Added as a child in {household}",
    "child_no_login": (
        "No sign-in was created. A child record is for check-in, so it never "
        "gets an account."
    ),

    "child_add_open": "Add a child to this family",
    "child_add_hint": (
        "They go into this family and get the same check-in code. No email "
        "and no sign-in: a child record exists for check-in only."
    ),
    "child_add_submit": "Add the child",
    "child_add_first": "First name",
    "child_add_last": "Last name, if it is different",

    # Connect cards. The staff side of the public form: what guests wrote, in
    # their own words, with the roster record each one became.
    "guests_heading": "Connect cards",
    "guests_sub": "What guests filled in, newest first.",
    "guests_none": "No cards yet.",
    "guests_none_hint": (
        "Cards appear here the moment somebody fills one in. Share the link "
        "below, or print it as a QR code for the welcome desk."
    ),
    "guests_link_label": "The link guests fill in",
    "guests_link_hint": (
        "Anybody with this link can fill in a card. No sign-in, nothing to "
        "install."
    ),
    "guests_count": "{count} cards",
    "guests_count_one": "1 card",
    "guests_new_person": "New to us",
    "guests_known_person": "Already on the roster",
    "guests_wants_contact": "Asked to be contacted",
    "guests_wants_account": "Asked for an account",

    # Account requests, the staff side. Everything the person typed is in the
    # email because it is all needed to do the setup, and it is on this page
    # too so the request survives an inbox.
    "requests_heading": "Account requests",
    "requests_sub": "People asking to be set up with a login.",
    "requests_none": "Nobody is waiting.",
    "requests_none_hint": (
        "Requests appear here when somebody uses the link on the sign-in "
        "page."
    ),
    # The first tab in the section strip. The roster had no name of its own
    # before, because it was the page you were already on and the others were
    # buttons leading away from it. Once they are all tabs it needs one, and
    # "Roster" says what the list is rather than repeating the section.
    "tab_roster": "Roster",
    "tabs_label": "Pages in People",
    # The button said "View connect cards". That verb belonged to a button,
    # which is a thing you press; a tab is a place you are standing, and
    # "View" reads as an instruction sitting among four nouns.
    "tab_guests": "Connect cards",

    "requests_view": "Account requests",
    "requests_count": "{count} waiting",
    "requests_count_one": "1 waiting",
    "requests_address": "Address",
    "requests_household": "Household",
    "requests_spouse": "Spouse",
    "requests_none_given": "Not given",
    "requests_done": "Mark as set up",
    "requests_declined": "Decline",
    "requests_reopen": "Put it back",
    "requests_marked_done": "{name} is marked as set up.",
    "requests_marked_declined": "{name}'s request is declined.",
    "requests_reopened": "{name}'s request is back on the list.",
    "requests_handled_by": "{status} by {name}",
    "requests_show_all": "Show handled",
    "requests_hide_all": "Hide handled",

    "request_subject": "{name} asked for an account at {church}",
    "request_body": (
        "{name} asked to be set up with a login for {church}.\n\n"
        "Email: {email}\n"
        "Phone: {phone}\n\n"
        "Address:\n{address}\n\n"
        "Spouse: {spouse_name}\n"
        "Spouse email: {spouse_email}\n"
        "Spouse phone: {spouse_phone}\n\n"
        "Household:\n{household}\n\n"
        "The request is here, and can be marked off once it is done:\n"
        "{link}\n"
    ),
    "request_none": "not given",
    "guests_heard": "Heard about you: {how}",
    "guests_no_record": "No roster record",
    "guests_open_person": "Open their record",
    "guests_discard": "Discard",
    "guests_discarded": "{name}'s card is discarded.",
    "guests_restore": "Put it back",
    "guests_restored": "{name}'s card is back on the list.",
    "guests_show_discarded": "Show discarded",
    "guests_hide_discarded": "Hide discarded",
    "guests_discarded_by": "Discarded by {name}",

    # What staff are told. Never what the guest wrote: a copy of somebody's
    # words sitting in four inboxes cannot be taken back.
    "guest_alert_subject": "{name} filled in a connect card",
    "guest_alert_new": "Somebody new to us",
    "guest_alert_known": "Already on the roster",
    "guest_alert_body": (
        "{name} filled in a connect card at {church}.\n\n"
        "{what}.\n\n"
        "What they wrote is on the card, here:\n{link}\n"
    ),
    "guest_push_title": "New connect card",
    "guest_push_body": "{name} filled one in. Tap to read it.",

    # Somebody put their hand up from the home screen. The alert carries the
    # name and what they asked about, and a link; whatever they typed is
    # behind the link rather than in the message, for the same reason a
    # pastoral request works that way.
    "signup_alert_subject": "{name} asked about {offer}",
    "signup_alert_body": (
        "{name} {did} at {church}.\n\n"
        "{note}\n"
        "Open their record to follow it up:\n{link}\n\n"
        "It stays on the sign-ups list until somebody marks it done."
    ),
    # Whether they wrote something, never what. The offers are a growing
    # list and the baptism prompt invites exactly the kind of thing that
    # should not sit in four inboxes: "anything you would like us to know"
    # is answered with a marriage, an illness, a fear of water. Same rule as
    # a pastoral request and a reported message, for the same reason.
    "signup_alert_note": "They wrote a note, which is on the sign-ups list.\n",
    "signup_alert_no_note": "They did not write anything else.\n",
    "signup_push_title": "Someone asked about {offer}",
    "signup_push_body": "{name} put their hand up. Tap to see it.",

    # The staff list.
    "signups_view": "Sign-ups",
    "signups_heading": "Next step sign-ups",
    "signups_intro": (
        "People who put their hand up from the app. They stay here until "
        "somebody marks them done."
    ),
    "signups_empty": "Nobody has asked for anything yet.",
    "signups_none_open": "Everything here has been dealt with.",
    "signups_asked": "Asked {when}",
    "signups_done": "Mark done",
    "signups_done_by": "Done by {name}",
    "signups_marked": "Marked done.",
    "signups_already": "Somebody had already marked that one done.",
    "signups_open_count": "{count} waiting",
    "signups_show_all": "Show the ones already done",
    "signups_show_open": "Show only the ones waiting",

    "account_request_subject": "{name} asked for an app account at {church}",
    "account_request_body": (
        "{name} filled in a connect card at {church} and asked to be set up "
        "with a login for the app.\n\n"
        "Email: {email}\n"
        "Phone: {phone}\n\n"
        "Their card is here:\n{link}\n"
    ),
    "account_request_no_email": "not given",
    "account_request_no_phone": "not given",

    "waiting_heading": "Waiting to be let in",
    "waiting_intro": (
        "These people signed themselves up. Their own record works and they "
        "can read what you publish, but church-wide messages stay hidden "
        "until one of you says they are real."
    ),
    "waiting_none": "Nobody is waiting.",
    "waiting_count": "{count} waiting",
    "waiting_since": "Signed up {date}",
    # Bulk archiving
    "bulk_select": "Select",
    "bulk_selected": "{count} selected",
    "bulk_archive": "Archive them",
    "bulk_none": "Tick somebody first.",
    "bulk_archived": "Archived {count}.",
    "bulk_restored": "Restored {count}.",
    "bulk_hint": (
        "Archiving takes somebody off the roster and out of the counts, the "
        "flags, and every sequence. Nothing is deleted: their check-in "
        "history, giving, and messages stay, because the church has to keep "
        "those."
    ),
    "bulk_confirm": "Archive {count} people?",
    "bulk_self": "You cannot archive your own record.",

    "archived_event": "Archived",
    "archived_title": "Archived people",
    "archived_subtitle": "Off the roster, still on the record.",
    "archived_count": "{count} archived",
    "archived_none": "Nobody is archived.",
    "archived_restore": "Put them back",
    "archived_delete": "Delete for good",

    # Deleting an archived person. The wording never says "remove" or
    # "clear", which both sound reversible, and never says "permanently
    # delete", which is the phrase every app uses for things it keeps in a
    # bin for thirty days. There is no bin.
    "purge_title": "Delete these people for good",
    "purge_subtitle": "There is no undo and nothing to restore afterwards.",
    "purge_warning": (
        "This cannot be reversed. Their record and the history below are "
        "removed from the database, not hidden."
    ),
    "purge_going_heading": "{count} to delete",
    "purge_bit_events": "{count} timeline entries",
    "purge_bit_checkins": "{count} check-ins",
    "purge_bit_contacts": "{count} logged contacts",
    "purge_bit_steps": "{count} next steps",
    "purge_bit_groups": "{count} group memberships",
    "purge_bit_sequences": "{count} sequence enrolments",
    "purge_bit_nothing": "nothing recorded",
    "purge_survives": (
        "Anything the church keeps about itself stays: messages they wrote "
        "in a room, connect cards, email already sent. Those lose the name "
        "attached to them rather than disappearing."
    ),
    "purge_word": "DELETE",
    "purge_type_label": "Type {word} to confirm",
    "purge_not_typed": "Nothing was deleted. The box did not match.",
    "purge_submit": "Delete {count} for good",
    "purge_cancel": "Cancel",
    "purge_done": "{count} deleted for good.",
    "purge_skipped": "Not deleted: {names}.",
    "purge_blocked_heading": "{count} cannot be deleted",
    "purge_blocked_account": (
        "They have a sign-in. Remove the account first, or the login is "
        "left with nothing behind it."
    ),
    "purge_blocked_giving": (
        "They have giving history. Deleting them would leave gifts with "
        "nobody attached, which is a reconciliation problem nobody will "
        "connect to today. Leave them archived."
    ),
    "purge_blocked_not_archived": "They are not archived. Archive them first.",
    "purge_audit": "Deleted {name} from the roster for good",
    "archived_link": "Archived ({count})",

    "approve": "They are real",
    "approved": "{name} is in.",
    "approved_event": "Approved",
    "approved_detail": "Confirmed by {name} after signing themselves up.",
    "approved_pill": "Waiting to be approved",
    "approved_email_subject": "You are in at {church}",
    "approved_email_body": (
        "Hello {name},\n\n"
        "Somebody at {church} has confirmed your account. You will now see "
        "church-wide messages in the app along with everything else.\n\n"
        "{church}"
    ),

    "stage_moved": "Moved from {frm} to {to}",
    "stage_moved_detail": "Direction: {direction}",
    # Why, not just what. A stage change nobody can account for six months
    # later is the one that makes staff distrust the whole record.
    "stage_rule_detail": (
        "Moved automatically: marked as both a regular volunteer and a "
        "regular tither"
    ),
    # Its own line rather than a shared one. Two rules write a stage change
    # now, and a note reading "moved automatically" without saying which box
    # did it is the one that sends somebody hunting through a changelog six
    # months later.
    "stage_rule_detail_volunteer": (
        "Moved automatically: marked as a regular volunteer"
    ),
    "stage_flash": "{name} is now at {stage}.",

    "note_heading": "Add a note",
    "note_placeholder": "What happened, in a sentence a pastor would say.",
    "note_save": "Save note",
    "note_saved": "Note added to the timeline.",
    "note_empty": "A note needs some text.",

    "back_to_roster": "Back to the roster",
    "showing": "Showing {start} to {end} of {total}",
}


STUCK = {
    "card_heading": "Needs a person, not an email",
    "card_intro": (
        "These people stopped moving. The system caught it before anyone "
        "noticed on a Sunday."
    ),
    "card_empty": "Nobody is stuck. Everyone is moving or has been spoken to.",
    # The two stages flag for different reasons and a church that does not
    # know which is which will go and log a call on a Visitor, watch nothing
    # happen, and decide the screen is broken.
    "card_empty_hint": (
        "A Visitor flags after 30 days, because a month without moving is "
        "the problem whether or not somebody called. A Member flags after "
        "30 days only if nobody has made contact in {window} days."
    ),
    "flag": "Stuck",
    "see_all": "See all",

    "banner_title": "Stuck in {stage}",
    "banner_never": "Visited, but nobody has ever logged contact.",
    # On a Visitor, logging a call does not clear the flag and saying so up
    # front is kinder than letting somebody find out by doing it. Moving
    # them is what clears it, which is the point of the list.
    "banner_visitor_hint": (
        "Logging a conversation will not clear this. A Visitor stops being "
        "stuck when they move to another stage."
    ),

    "metric_stuck": "flagged as stuck",
    "metric_contacted": "people contacted in the last 7 days",
    "metric_unowned": "people with no owner",

    # Contact log
    "contact_heading": "Log a conversation",
    "contact_hint": (
        "Logging real contact is what clears a flag. A note does not, because "
        "writing that someone should be called is not the same as calling "
        "them."
    ),
    "contact_method": "How",
    "contact_summary": "What happened",
    "contact_placeholder": "Called after service. Coming to the lunch on the 10th.",
    "contact_save": "Log it",
    "contact_saved": "Logged. {name} is contacted as of today.",
    "contact_empty": "Say what happened, even if it is one line.",
    "contact_history": "Contact history",
    "contact_none": "No contact logged yet.",
    "contact_never": "Never contacted",
    "contact_days_ago": "{days} days ago",
    "contact_today": "Today",
    "contact_yesterday": "Yesterday",
    "last_contact": "Last contact",

    # Next steps
    "step_heading": "The next step",
    "step_recommended": "Recommended: {step}",
    "step_title_label": "What needs to happen",
    "step_owner_label": "Who owns it",
    "step_due_label": "By when",
    "step_unassigned": "Nobody yet",
    "step_assign": "Assign it",
    "step_assigned": "Assigned to {owner}.",
    "step_open": "Open next steps",
    "step_none": "No next step assigned.",
    "step_done": "Mark done",
    "step_dropped": "Drop it",
    "step_closed": "Closed. {title}",
    "step_overdue": "Overdue",
    "step_due": "Due {date}",
    "step_no_due": "No date set",
    "step_title_required": "A next step needs a description.",

    # Ownership
    "owner_heading": "Owner",
    "owner_none": "Nobody owns this person",
    "owner_set": "{owner} now owns {name}.",
    "owner_assign": "Take ownership",
    "owner_clear": "Release",
    "owner_cleared": "Ownership released.",
}


EMAIL = {
    "heading": "Send an email",
    "hint": (
        "Queued now, sent by the worker. If they have opted out of this kind "
        "of message it is not sent, and the reason is recorded."
    ),
    "category": "What kind of message",
    "subject": "Subject",
    "subject_placeholder": "One line they will see in their inbox",
    "body": "Message",
    "body_placeholder": "Write it the way you would say it.",
    "send": "Queue it",

    # Saved emails.
    #
    # Called templates on the screen because that is what staff call them,
    # but the copy is careful never to suggest one sends itself. The whole
    # point of turning the welcome series off is that a person reads each
    # one before it goes.
    "templates_label": "Start from a saved email",
    "templates_none": "Nothing saved yet",
    "templates_use": "Use it",
    "templates_using": "Started from {name}. Edit it the way you want it, "
                       "then queue it.",
    "templates_clear": "Start blank instead",
    "template_name_label": "Save this as",
    "template_name_placeholder": "Name it to save it, for example First visit",
    "template_name_hint": (
        "Leave blank to just send it. Give it a name and it joins the list "
        "above, with their first name put back to {first_name} so the next "
        "person is not called by this one's name. Saving under a name you "
        "already use replaces it."
    ),
    "template_saved": "Saved as {name}.",
    "template_remove": "Remove",
    "template_removed": "{name} is off the list. Emails already sent from it "
                        "are untouched.",
    "queued": "Queued for {name}. It sends on the next run of the worker.",
    "duplicate": "That message is already queued.",
    "cannot": "Not queued. {reason}",
    "no_address": "No email address on file, so there is nothing to send to.",

    "history": "Email history",
    "history_none": "No email has been queued for this person.",
    "queued_count": "{count} queued",

    "prefs_heading": "What they get emailed about",
    "prefs_hint": (
        "Account, kids check-in, and giving receipts always send. Everything "
        "else can be turned off, here or by the person themselves."
    ),
    "prefs_always": "Always sends",
    "prefs_on": "On",
    "prefs_off": "Off",
    "prefs_save": "Save preferences",
    "prefs_saved": "Preferences updated.",
    "opted_out": "Unsubscribed from all optional email",
    "opted_out_on": "Unsubscribed on {date}",
    "opt_out": "Unsubscribe them",
    "opt_in": "Resubscribe them",
    "opt_out_done": "{name} is unsubscribed from optional email.",
    "opt_in_done": "{name} will receive optional email again.",

    # The public unsubscribe page. Nobody is signed in when they see this.
    "unsub_title": "Unsubscribe",
    "unsub_confirm": "Stop sending optional email to {email}?",
    "unsub_button": "Yes, unsubscribe me",
    "unsub_done_title": "You are unsubscribed",
    "unsub_done": (
        "You will not get announcements, digests, or invitations from "
        "{church}. Receipts and anything to do with your account or your "
        "children still send, because those are not marketing."
    ),
    "unsub_bad_link": "That link is not valid",
    "unsub_bad_link_body": (
        "It may have expired or been mistyped. Ask the church office and they "
        "can update your preferences directly."
    ),
    "unsub_resubscribe": "Changed your mind? Ask the church to turn it back on.",
}


MEMBER = {
    "verse_label": "This week's verse",
    "app_name": "Home",
    "tab_home": "Home",
    "tab_read": "Read",
    "tab_give": "Give",
    "tab_groups": "Groups",
    "tab_serve": "Serve",
    "tab_chat": "Chat",
    "tab_you": "You",
    "tab_grow": "Grow",
    "grow_reading": "Reading plans",
    "grow_groups": "My groups",

    # One greeting at every hour. A clock-based greeting was wrong for
    # anybody outside the server's timezone, and it read as a novelty.
    "greeting": "Welcome back, {name}",
    "since": "Day {days} with {church}",
    "since_new": "Welcome to {church}",

    # ---- Asking for a pastor ------------------------------------------------
    # The most sensitive screen in the member app. The copy's job is to make
    # it obvious who reads this, and to put the emergency numbers where
    # somebody in trouble sees them before they start typing.
    "support_button": "Request pastoral support",
    "support_heading": "Ask for pastoral support",
    "support_intro": (
        "This goes to the pastoral staff at {church}. Nobody else at the "
        "church sees it, and it is not posted anywhere."
    ),
    "support_emergency": (
        "If this is an emergency, call 911. If you are thinking about harming "
        "yourself, call or text 988 for the Suicide and Crisis Lifeline, any "
        "hour of any day. They answer faster than we can."
    ),
    "support_kind": "What would help",
    "support_message": "What is going on",
    "support_message_placeholder": (
        "As much or as little as you want to say. A pastor will follow up."
    ),
    "support_contact": "How should we reach you",
    "support_send": "Send this to the pastors",
    "support_cancel": "Never mind",
    "support_sent": "Sent. A pastor will be in touch.",
    "support_message_required": "Tell us a little about what is going on, even one line.",
    "support_open_heading": "You already asked",
    "support_open_body": (
        "You asked for pastoral support on {when}. Somebody has it. If "
        "something has changed, add to it below and we will see that too."
    ),
    "support_add": "Add to what you sent",
    "support_added": "Added. The pastors see this with what you already sent.",
    "support_who_sees": "Seen by: the pastoral staff.",
    "support_event": "Asked for pastoral support: {kind}",
    "support_event_added": "Added to their pastoral support request",
    "support_alert_subject": "{name} asked for pastoral support",
    "support_alert_body": (
        "{name} asked for pastoral support at {church}.\n\n"
        "What would help: {kind}\n"
        "How to reach them: {contact}\n\n"
        "What they wrote is in the app, not in this email. Open their record "
        "to read it and to mark it dealt with:\n{link}\n\n"
        "Nobody else has been told."
    ),
    # The notification carries less than the email, which carries less than
    # the request. A lock screen is read by whoever is standing near it, so
    # this says a name and the fact of it and stops. Not the kind of ask, not
    # how they want to be reached, and certainly not a word they wrote.
    "support_push_title": "Someone asked for support",
    "support_push_body": "{name} asked for pastoral support. Tap to read it.",
    "support_no_person": (
        "Your login is not linked to a record yet, so we cannot route this to "
        "a pastor. Email the church office and they will sort it in a minute."
    ),

    "next_step_label": "Your next step",
    "waiting_title": "Someone will let you in shortly",
    "waiting_body": (
        "You are signed up. Somebody at {church} confirms new accounts by "
        "hand, usually within a day or two. Everything here works in the "
        "meantime, and church-wide messages appear once they have."
    ),

    # There is no empty state for the next step card. When nobody has set
    # one, the card is not on the screen at all. See member/home.html.
    "next_step_owner": "{owner} is following up",
    "next_step_due": "By {date}",

    # ---------------------------------------------------------------------
    # Putting your hand up. The tiles themselves are in app/next_steps.py,
    # because each one's wording belongs with its icon and its colour; what
    # is here is the frame around them, which is the same whatever they are.
    # ---------------------------------------------------------------------
    "offers_heading": "Take the next step",
    "offers_sub": "Tell us you are interested and somebody will be in touch.",
    # Shown on a tile somebody has already tapped. Not hidden: a tile that
    # disappears reads as a bug, and somebody who asked last week wants to
    # see that the app still knows.
    "offers_asked": "You have asked",
    "offers_back": "Back",
    "offers_submit": "Count me in",
    "offers_update": "Update what I wrote",
    "offers_already_note": (
        "You asked on {when} and we have it. Nothing else is needed from "
        "you. If there is more you want to add, change the box below."
    ),
    "offers_who_sees": "Seen by: the church staff.",
    "signup_thanks": (
        "Thank you. Somebody will be in touch about {offer}."
    ),
    "signup_already": (
        "You had already asked about {offer}, so nothing has changed. We "
        "still have it."
    ),
    "signup_event": "Asked about {offer}",

    # ---------------------------------------------------------------------
    # The weekly prayer check-in.
    #
    # Written to be read by somebody having a hard week, which rules out
    # cheerfulness. It does not say "share your praises", it does not promise
    # that anything will be fixed, and it does not ask how they are on a
    # scale. It asks one question and gets out of the way.
    #
    # The two sentences that matter most are the ones about who reads it and
    # about the week ending. A person deciding whether to write something
    # honest is deciding on those two facts, so neither is in small print.
    # ---------------------------------------------------------------------
    "prayer_tile_done": "Done this week",
    "prayer_heading": "Weekly prayer check in",
    "prayer_blurb": (
        "Tell us what to pray for this week. The prayer team reads these "
        "and prays through them. Nothing you write here is emailed or sent "
        "to a phone."
    ),
    "prayer_prompt": "How can we pray for you this week?",
    "prayer_placeholder": "Whatever is on your mind. As much or as little as you want.",
    "prayer_contact_label": "I would also like somebody to reach out to me",
    "prayer_contact_hint": (
        "Tick this and a pastor is told you asked, so this does not sit on a "
        "list waiting to be read. They are not told what you wrote."
    ),
    "prayer_contact_done": (
        "You asked to hear from somebody, and a pastor has been told. It is "
        "on their list until one of them has dealt with it."
    ),
    "prayer_submit": "Send to the prayer team",
    "prayer_update": "Update what I wrote",
    "prayer_who_sees": "Seen by: the prayer team and church staff.",
    "prayer_resets": (
        "This covers the week of {week}. It starts again on Sunday, and what "
        "you write stays on your record."
    ),
    "prayer_already_note": (
        "You checked in this week. You can change what you wrote until "
        "Sunday."
    ),
    "prayer_thanks": "Thank you. The prayer team has it.",
    "prayer_thanks_contact": (
        "Thank you. The prayer team has it, and a pastor has been told you "
        "asked to hear from somebody."
    ),
    "prayer_empty": "Say anything at all, and we will pray through it.",
    "prayer_last_week_label": "Last week you asked for prayer about",
    # The member shell, not the staff one. The staff prayer page lost its back
    # link to the section tab strip; this one is a member's way out of a single
    # screen and has no strip above it.
    "prayer_back": "Back",
    # On their own timeline. That they checked in, never what they wrote:
    # the timeline is read by more people than the prayer list is.
    "prayer_event": "Sent a weekly prayer check in",

    "stage_label": "Where you are",
    "stage_meaning": "{meaning}",

    "household_label": "Your family",
    "household_alone": "Just you on file",
    "household_none": "We do not have your family on file yet.",

    "pin_label": "Check-in code",
    "pin_hint": (
        "Use this at the kids check-in kiosk. It tells us which family you "
        "are. It is not a password and it does not authorize a pickup."
    ),
    "pin_none": "No code yet. Ask the church office.",

    "profile_label": "Your details",
    "email_label": "Email",
    "phone_label": "Phone",
    "no_email": "No email on file",
    "no_phone": "No phone on file",
    "fix_details": (
        "Something wrong? Tell the church office and they can correct it."
    ),

    # Profile header and the journey strip
    # The four groups the You screen is split into. Named for what a member
    # is looking for, not for how the app is built: "Notifications" rather
    # than "Preferences", because somebody whose phone is silent searches
    # for the word on the thing that is not working.
    "you_sect_you": "You",
    "you_sect_engagement": "Your church",
    "you_sect_notifications": "Notifications",
    "you_sect_account": "Account",

    "profile_member_for": "{stage} \u00b7 {days} days",
    "profile_member_new": "{stage} \u00b7 joined today",
    "journey_label": "Your journey",
    "journey_hint": "{meaning}",
    "profile_edit": "Edit",
    "profile_done": "Done",

    # What a member can change themselves
    "details_heading": "Your information",
    "details_hint": "Keep this current so the church can reach you.",
    "details_first": "First name",
    "details_last": "Last name",
    "details_phone": "Phone",
    "details_phone_hint": "Where the church can text or call you.",
    "details_birthday": "Birthday",
    "details_birthday_hint": "Optional. Day and month are what we use.",
    "details_address": "Street address",
    "details_city": "City",
    "details_postal": "ZIP",
    "details_address_note": "Your address is shared with everyone in your family.",
    "details_email_locked": (
        "Email is the address you sign in with, so the church office changes "
        "that one. Ask them and it is done in a minute."
    ),
    "details_save": "Save my information",
    "details_saved": "Saved. Thank you.",
    "details_unchanged": "Nothing changed.",
    "details_name_required": "We need both a first and last name.",
    "details_birthday_bad": "That birthday did not look like a date.",
    "details_birthday_future": "A birthday cannot be in the future.",
    "details_event": "Updated their own details in the app",
    "details_event_detail": "Changed: {fields}",

    # Shortcut rows to the rest of the app
    "row_family": "Family",
    "row_family_none": "Nobody on file yet",
    "row_groups": "Groups",
    "row_groups_none": "Not in a group yet",
    "row_serving": "Serving",
    "row_serving_none": "Not scheduled",
    "row_serving_count": "{count} coming up",
    "row_notifications": "Notifications",
    "row_notifications_hint": "Email and this device",
    "row_details_sub": "Name, phone, birthday, address",
    "row_email_sub": "What the church emails you",
    "row_blocked_count": "{count} blocked",
    # Adding your own children, ready for check-in
    "family_add": "Add a family member",
    "family_add_hint": (
        "Add your children here so they can be checked in on Sunday. The kids "
        "team sees their name, their age, and anything you tell us."
    ),
    "family_first": "First name",
    "family_last": "Last name",
    "family_last_hint": "Leave blank to use yours.",
    "family_birthday": "Birthday",
    "family_birthday_hint": "So the kids team puts them in the right room.",
    "family_is_child": "This is a child, for kids check-in",
    "family_notes": "Anything the kids team should know",
    "family_notes_hint": "Allergies, a nickname, how they do with drop-off.",
    "family_save": "Add them",
    "family_added": "{name} added to your family.",
    "family_first_required": "We need at least a first name.",
    "family_duplicate": "{name} is already on your family.",
    "family_full": "A family can hold {max} people. Ask the church office if you need more.",
    "family_household_name": "The {last} family",
    "family_event": "Added by a parent in the app",
    "family_event_detail": "By {name}",
    "family_remove": "Remove",
    "family_remove_confirm": "Remove this person from your family?",
    "family_removed": "{name} removed from your family.",
    "family_removed_event": "Removed by a parent in the app",
    "family_remove_missing": "We could not find that person on your family.",
    "family_child_label": "Child",
    "family_check_in_ready": "Ready for check-in",
    "family_you": "You",

    "row_account": "Account and privacy",
    "row_account_sub": "Password, privacy, delete your account",

    "prefs_label": "Email you get",
    "prefs_hint": (
        "Receipts and anything about your account or your children always "
        "send. Everything else is up to you."
    ),
    "prefs_always": "Always",
    "prefs_save": "Save",
    "prefs_saved": "Saved.",
    "opted_out_note": "You are unsubscribed from optional email.",
    "resubscribe": "Turn optional email back on",
    "unsubscribe_all": "Turn all optional email off",

    "sign_out": "Sign out",

    # Notifications
    "push_heading": "Notifications on this device",
    "push_hint": (
        "A short note on your lock screen when something needs you. It never "
        "says anything private, only enough to open the app."
    ),
    "push_on": "Turn them on",
    "push_off": "Turn them off on this device",
    "push_enabled": "On for this device",
    "push_devices": "On for {count} of your devices",
    "push_none": "Off",
    "push_blocked": (
        "Your browser is blocking notifications. Turn them back on in your "
        "browser settings for this site, then come back here."
    ),
    "push_unsupported": (
        "This browser cannot do notifications. On an iPhone, add the app to "
        "your home screen first and open it from there."
    ),
    "push_saved": "Notifications are on for this device.",
    "push_removed": "Notifications are off for this device.",

    # Inside the app, permission belongs to iOS rather than to this screen,
    # so the copy points at Settings instead of offering a button that would
    # either lie or do nothing.
    "push_app_off_hint": (
        "To turn these off, open your phone's Settings, find this app, and "
        "switch Notifications off there."
    ),
    "push_app_settings": (
        "Your phone is set to block notifications for this app. Open your "
        "phone's Settings, find this app, and switch Notifications on."
    ),

    # The ask, on the first screen of the app. iPhone shows its prompt once
    # ever, so this card spends that one chance on somebody who has been told
    # what it is for.
    "ask_label": "Turn on notifications",
    "ask_body": (
        "{church} can let you know when something needs you: a reply in a "
        "conversation, a next step, or news for the whole church. Nothing "
        "private ever appears on your lock screen."
    ),
    "ask_body_denied": (
        "Your phone is blocking notifications for this app. Open your "
        "phone's Settings, find this app, and switch Notifications on."
    ),

    # Android and iOS answer a refusal differently, and copy that assumes one
    # of them is wrong on the other half of the congregation.
    #
    # iOS shows its prompt once per install. After a refusal the only way back
    # is Settings, so the card says so rather than offering a button that
    # would do nothing.
    #
    # Android keeps asking. A refusal is just an answer to that one prompt,
    # and the system will show it again on the next request. Sending somebody
    # to Settings there is a longer trip than the tap that would have worked,
    # so Android gets a retry first and only hears about Settings once the
    # system has stopped showing the prompt at all.
    "ask_body_denied_android": (
        "Notifications are switched off for now. Tap below and your phone "
        "will ask again."
    ),
    "ask_body_blocked_android": (
        "Your phone has stopped asking. Open Settings, find this app, tap "
        "Notifications, and switch them on."
    ),
    "ask_button_retry": "Ask me again",
    "ask_button": "Turn them on",
    "ask_button_settings": "Open Settings",
    "ask_later": "Not now",

    # Deleting an account
    "privacy_link": "What is stored about you",
    "delete_heading": "Delete your account",
    "delete_body": (
        "This removes your login straight away and signs you out everywhere. "
        "You will not be able to sign in again unless the church sets you up "
        "a new one."
    ),
    "delete_record": (
        "Your record at {church} belongs to the church, in the same way a "
        "paper roll would, so it stays. Ask the office if you want that "
        "removed too and they will do it."
    ),
    "delete_confirm_label": "Type your password to confirm",
    "delete_button": "Delete my account",
    "delete_wrong_password": "That password is not right, so nothing was deleted.",
    "delete_done": "Your account is deleted. Thanks for letting us know.",
    "delete_last_staff": (
        "You are the only staff account at this church. Deleting it would "
        "lock everybody out, so make somebody else staff first."
    ),
    "delete_gone_title": "Your account is deleted",
    "delete_gone": (
        "It is gone. If you change your mind, ask {church} and they will set "
        "you up again."
    ),

    # Shown to a login with no roster record behind it.
    "unlinked_title": "We have your login, not your record yet",
    "unlinked_body": (
        "Your account works, but it is not connected to your record at the "
        "church. Ask the office to link it and this page fills in."
    ),

    # Staff previewing the member app.
    "preview_note": "You are looking at the member app as {name}.",
    "back_to_staff": "Back to the staff view",

    # The setup check. Plain words on purpose: whoever opens this is holding a
    # phone that is not receiving notifications and wants to know why, not
    # what a plugin is.
    "appcheck_title": "Notification check",
    "appcheck_row_sub": "Why notifications are not arriving",
    "appcheck_intro": (
        "What this device can and cannot do. Open this inside the app, not in "
        "a browser, or most of it will say no."
    ),
    "appcheck_yes": "Yes",
    "appcheck_no": "No",
    "appcheck_unknown": "Not sure",
    "appcheck_back": "Back",

    "appcheck_inapp": "Opened in the app",
    "appcheck_inapp_yes": "This is the app, not a browser tab.",
    "appcheck_inapp_no": (
        "This is a browser. Notifications only work in the app, so open the "
        "app and come back to this page."
    ),

    "appcheck_sdk": "Notifications installed",
    "appcheck_sdk_yes": "The app has the notification system in it.",

    # There are two ways an app can carry notifications, and this row used to
    # recognise only one of them. An app built around Apple's own plugin
    # instead of the provider's SDK was told it "was built before
    # notifications were added" and "needs rebuilding", which was wrong twice
    # over: the capability was installed, and a rebuild was not the fix. A
    # church acting on that sentence would have spent a store review to end up
    # exactly where it started.
    "appcheck_sdk_apple": (
        "The app uses Apple's own notification system, which works. It does "
        "not carry the provider's library, which is fine."
    ),
    "appcheck_sdk_no": (
        "This build carries no way to receive notifications and needs "
        "rebuilding and reinstalling."
    ),
    "appcheck_sdk_has": "This build has:",

    # What Apple said when the app tried to register, kept word for word.
    # This is where a build with no push entitlement identifies itself, and it
    # is the only place a church can see it: there is no console on a phone
    # and the provider's logs will show nothing at all, because the attempt
    # never reached them.
    "appcheck_apple_error": "What your phone reported",
    "appcheck_apple_error_hint": (
        "Apple's own words. Send this to whoever maintains the app."
    ),
    "appcheck_build": "App version on this phone",
    "appcheck_build_is": "Running",

    "appcheck_printing": "Name tag printing",
    "appcheck_printing_yes": "Tags can open for printing.",
    "appcheck_printing_no": "This build cannot open tags to print.",

    "appcheck_known": "This device knows who you are",
    "appcheck_known_yes": "Notifications sent to you will reach this device.",
    "appcheck_known_no": "Sign out and back in.",

    "appcheck_configured": "The server is set up to send",
    "appcheck_configured_yes": "Keys are in place.",
    "appcheck_configured_no": (
        "The notification keys are not set on the server yet, so nothing can "
        "be sent to anybody."
    ),

    "appcheck_allowed": "You allowed notifications",
    "appcheck_allowed_yes": "Everything is ready.",
    "appcheck_allowed_no": (
        "Nothing will arrive until this is on. iPhone only asks once, so if "
        "you said no before, it has to be turned on in Settings."
    ),
    "appcheck_allowed_unknown": "Tap below to find out.",
    "appcheck_ask": "Turn on notifications",
    "appcheck_ask_note": (
        "If nothing happens, you have already answered once. Open iPhone "
        "Settings, find this app, and turn Notifications on there."
    ),

    # The send test. Every row above reads something; this one actually sends,
    # because a phone can look completely set up and still receive nothing.
    "appcheck_test": "Send me a test notification",
    "appcheck_test_note": (
        "It goes to this phone. Lock the screen or leave the app for a few "
        "seconds and it should appear."
    ),
    "appcheck_test_working": "Sending...",
    "appcheck_test_title": "{church}",
    "appcheck_test_body": "Test notification. Notifications are working.",
    "appcheck_test_sent": (
        "Sent. It should arrive within a few seconds. If nothing appears, "
        "notifications are switched off for this app in iPhone Settings."
    ),
    "appcheck_test_not_registered": (
        "Nothing to send to yet. This phone has not registered with the "
        "notification service, which usually means you have not allowed "
        "notifications. Tap the button above, then try again."
    ),
    # Two causes, both of which land here, and this used to name only the
    # first. Somebody who has already turned notifications on in iPhone
    # Settings reads a message telling them to go and turn notifications on
    # in iPhone Settings, checks it again, finds it was right all along, and
    # has learned nothing. Naming both is the difference between a dead end
    # and something to report.
    "appcheck_test_blocked": (
        "The notification service has no device it can deliver to for you. "
        "Either this phone never finished registering, or the service cannot "
        "reach it. First check that notifications are on for this app in "
        "your phone's Settings. If they already are, the setup is not "
        "finished on our side, so tell whoever maintains the app that you "
        "saw this."
    ),
    # One refused request is not proof the whole church is cut off, and the
    # old wording said it was. It can be a key, and it can be the service
    # being briefly unreachable, so this says what happened and what to do
    # about it rather than announcing an outage from a single attempt.
    "appcheck_test_failed": (
        "The notification service refused this send. If it refuses every "
        "time, the key on the server is wrong or expired and nobody is "
        "receiving notifications until that is fixed. Try once more, and "
        "report it if it keeps happening."
    ),
    "appcheck_test_unconfigured": (
        "The server has no notification keys, so it cannot send to anybody. "
        "This is set up on the server, not on this phone."
    ),
    "appcheck_test_unlinked": (
        "Your sign-in is not attached to a person in the directory, so "
        "notifications have nobody to go to. A staff member has to link it."
    ),
    "appcheck_test_cooldown": (
        "One was just sent. Give it a few seconds before sending another."
    ),
    "appcheck_test_error": (
        "The test could not be run. Check the connection and try again."
    ),
}


RESOURCES = {
    "title": "Resources",
    "subtitle": "Content published under your name.",

    # ---- Artwork -----------------------------------------------------------
    # A gradient drawn from the church's brand is the default. This is for a
    # church that has its own cover for a plan and wants it used.
    "art_heading": "Cover artwork",
    "art_intro": (
        "A gradient from your brand colours is used unless you upload a "
        "picture. PNG or JPEG, up to 2 MB. A wide picture works best: covers "
        "are wider than they are tall, and anything taller is cropped to the "
        "middle. Around 800 by 450 is plenty."
    ),
    "thumb_field": "Upload a picture",
    "thumb_upload": "Use this picture",
    "thumb_remove": "Back to the gradient",
    "thumb_saved": "Saved. Members see the new cover straight away.",
    "thumb_removed": "Back to the gradient cover.",
    "thumb_current": "Your picture",
    "image_empty": "That file was empty.",
    "image_not_image": "That is not a PNG or a JPEG. Save it as one and try again.",
    "image_too_big": "That picture is over {limit} MB. Save a smaller copy and try again.",

    # ---- Stages and themes -------------------------------------------------
    # Two filters, one form. Stages come from app/stages.py; themes are
    # whatever the church types, and the list is what they have used before.
    "tags_heading": "Who it is for, and what it is about",
    "tags_intro": (
        "Members filter by these. A resource with nothing on it still shows "
        "in the full list, it just cannot be filtered to."
    ),
    "tags_stages": "Stages this is for",
    "tags_themes": "Themes",
    "tags_themes_hint": "Separate them with commas. Reuse a theme and members can filter by it.",
    "tags_themes_placeholder": "Prayer, Marriage, New here",
    "tags_save": "Save",
    "tags_none": "Nothing yet",
    "tags_existing": "Already in use:",

    "filter_heading": "Filter",
    "filter_stage": "Stage",
    "filter_theme": "Theme",
    "filter_all": "All",
    "filter_clear": "Clear filters",
    "filter_showing": "{count} of {total}",
    "filter_none": "Nothing matches that filter yet.",
    "member_filter_all": "Everything",

    "intro": (
        "Written for {church} and delivered inside your app. Members never see "
        "another brand on it."
    ),

    "new_heading": "Write something new",
    "new_title": "What is it called",
    "new_title_placeholder": "Known: a five day plan",
    "new_kind": "What kind",
    "new_summary": "One line about it",
    "new_summary_placeholder": "Who it is for and what it covers.",
    "create": "Create it",
    "created": "{title} created. Add the days, then publish it.",
    "title_required": "It needs a name.",

    "empty": "Nothing published yet.",
    "empty_hint": "Write a plan, add a few days, and publish it. Members see it immediately.",

    "sessions": "{count} days",
    "one_session": "1 day",
    "no_sessions": "No days yet",
    "started": "{count} started",
    "started_none": "Nobody has started it",

    "edit": "Edit",
    "publish": "Publish it",
    "published": "{title} is live. Members can read it now.",
    "unpublish": "Unpublish",
    "unpublished": "{title} is back to a draft. Members no longer see it.",
    "publish_empty": "Add at least one day before publishing.",
    "archive": "Archive",
    "archived": "{title} archived.",

    "session_heading": "Sessions",
    "session_add": "Add a session",
    "session_title": "Title for this day",
    "session_title_placeholder": "Day 1: Known before you were born",
    "session_passage": "Passage",
    "session_passage_placeholder": "Psalm 139:1-6",
    "session_body": "What they read",
    "session_body_placeholder": (
        "Write it the way you would say it. Blank line for a new paragraph, "
        "> for scripture, - for a list, **bold**."
    ),
    "session_question": "A question to sit with",
    "session_question_placeholder": "Where have you been trying to be known?",
    "session_save": "Add session",
    "session_saved": "Added.",
    "session_delete": "Delete",
    "session_deleted": "Deleted.",
    "session_none": "No sessions yet. Add the first one below.",
    "session_title_required": "Every day needs a title.",

    "format_help": (
        "Formatting: a blank line starts a paragraph, # for a heading, "
        "> for scripture, - for a list, **bold** and *italic*."
    ),

    # Verse of the week
    "verse_heading": "Verse of the week",
    "verse_intro": (
        "Shown at the top of every member's Home tab. A new week starts on "
        "Sunday. Schedule weeks ahead and each one appears on its Sunday."
    ),
    "verse_live": "Showing now",
    "verse_none": "No verse yet. Members see nothing on Home until you add one.",
    "verse_week_label": "Week of {date}",
    "verse_field_reference": "Reference",
    "verse_field_reference_placeholder": "Hebrews 10:24",
    "verse_field_text": "Verse",
    "verse_field_text_placeholder": (
        "Paste the verse in your church's translation, or leave this blank and "
        "we fill it in from the World English Bible."
    ),
    "verse_field_translation": "Translation",
    "verse_field_translation_placeholder": "NIV",
    "verse_field_week": "Week starting",
    "verse_add": "Set the verse",
    "verse_save": "Save",
    "verse_edit": "Edit",
    "verse_delete": "Delete",
    "verse_delete_confirm": "Delete this verse? Members go back to the previous week's.",
    "verse_upcoming": "Scheduled",
    "verse_past": "Earlier weeks",
    "verse_saved_live": "{reference} is on every member's Home tab now.",
    "verse_saved_scheduled": "{reference} is scheduled. It appears on Sunday, {date}.",
    "verse_deleted": "Verse deleted.",
    "verse_reference_required": "The verse needs a reference, like Hebrews 10:24.",
    "verse_text_required": (
        "We could not find that reference in the World English Bible. Check it, "
        "or paste the verse text in yourself."
    ),
    "verse_bad_date": "That is not a date.",
    "verse_week_taken": "The week of {date} already has a verse. Edit that one instead.",

    # Staff library, laid out like the approved demo
    "library_heading": "Published to your people",
    "library_intro": (
        "Written for {church} and delivered inside your app. Members never see "
        "another brand. Click any resource to see the plan."
    ),
    "add_resource": "Add a resource",
    "created_hint": "Next you add the sessions, then publish.",
    "cancel": "Cancel",
    "search": "Search",
    "search_placeholder": "Search by title",
    "search_none": "Nothing matches that.",
    "edit_plan": "Edit plan",
    "click_to_open": "Click card to open",
    "card_sessions": "{count} sessions",
    "card_one_session": "1 session",
    "card_started": "{count} started",
    "started_people": "{count} people started this plan",
    "started_people_one": "1 person started this plan",
    "started_people_none": "Nobody has started this yet",
    "open_member": "Open in member app",
    "minutes": "{count} min",
    "no_passage": "No passage set",
    "close": "Close",
    # Deleting a resource. The copy carries the rule, because the rule is
    # the whole feature: a resource nobody has read is somebody's draft, and
    # a resource somebody has read is their record of reading it.
    "delete_heading": "Delete this permanently",
    "delete_explain": (
        "Everything in it goes: every session, the artwork, and the filters. "
        "There is no undo and no copy anywhere else. Archiving hides it "
        "instead and can be undone at any time."
    ),
    "delete_confirm_label": "Type the title to confirm",
    "delete_button": "Delete permanently",
    "deleted": "Deleted {title}. It is gone for good.",
    "delete_wrong_title": (
        "That is not the title, so nothing was deleted. Type it exactly as "
        "it appears above."
    ),
    # Shown instead of the button, so the reason is on the page rather than
    # discovered by pressing something that then refuses.
    "delete_blocked_one": (
        "One person has read part of this, so it cannot be deleted. Their "
        "record of what they read lives here and nowhere else. Archive it "
        "instead: that hides it from members and keeps the record."
    ),
    "delete_blocked": (
        "{count} people have read part of this, so it cannot be deleted. "
        "Their record of what they read lives here and nowhere else. "
        "Archive it instead: that hides it from members and keeps the "
        "record."
    ),
    "delete_has_readers": (
        "{count} people have read part of this, so it was not deleted. "
        "Archive it instead."
    ),
    "delete_logged": "Deleted the resource {title}",
    "delete_detail": "{kind}, {sessions} sessions, nobody had read it",

    "archived_heading": "Archived",
    "archived_hint": "Hidden from members and from the list above. Restore brings one back as a draft.",
    "restore": "Restore",
    "restored": "{title} restored as a draft.",

    # Editing, before and after publishing
    "details_heading": "Details",
    "field_title": "Title",
    "field_kind": "Type",
    "field_summary": "Description",
    "field_summary_placeholder": "One or two lines members see under the title",
    "field_cover": "Cover",
    "save_details": "Save",
    "live_banner": "Live. Members see every change the moment you save.",
    "draft_banner": "Draft. Only staff can see this until you publish it.",
    "saved_live": "Saved. Members see the change now.",
    "saved_draft": "Saved.",
    "session_saved_live": "Added. Members see the new session now.",
    "session_edit": "Edit",
    "session_save_changes": "Save changes",
    "session_minutes": "Minutes",
    "move_up": "Move up",
    "move_down": "Move down",
    "session_delete_confirm": "Delete this session? Anyone who marked it done loses that tick.",
    "session_last_live": (
        "That is the only session in a live plan. Unpublish it first, or add "
        "another session before deleting this one."
    ),
    # Four forms, because the one line covered all four cases badly. A
    # resource whose sessions have no minutes set read "14 sessions, about 0
    # minutes", which states a length nobody entered, and a resource with one
    # session read "1 sessions".
    "sessions_total": "{count} sessions, about {minutes} minutes",
    "sessions_total_one": "1 session, about {minutes} minutes",
    "sessions_total_untimed": "{count} sessions",
    "sessions_total_one_untimed": "1 session",

    # Member side
    "member_heading": "Reading",
    "member_none": "Nothing to read right now.",
    "member_none_hint": "When your church publishes a plan it shows up here.",
    "member_progress": "Day {done} of {total}",
    "member_day_of": "Day {position} of {total}",
    "member_start": "Start",
    "member_continue": "Keep reading",
    "member_done": "Finished",
    "member_mark": "Mark today done",
    "member_unmark": "Not done after all",
    "member_next": "Next day",
    "member_back": "Back to the plan",
    "member_complete": "You finished it. Well done.",
    "member_question": "Sit with this",
    "passage_fallback": (
        "Showing the {name} because your church's translation was not "
        "available just now."
    ),
    "passage_missing": (
        "We do not have the text for {reference} loaded yet. Open it in your "
        "own Bible and the rest of the day still works."
    ),
}


GIVING = {
    "title": "Giving",
    "subtitle": "You keep the platform you already use.",

    "explain": (
        "We do not move your money and we never see a card number. {provider} "
        "keeps your donor history, your rates, and your recurring givers "
        "exactly as they are. This screen opens it, and the app sends your "
        "people to your giving page."
    ),
    "why": (
        "Giving is mirrored here read only, so the system can tell you when "
        "somebody quietly stops. Nothing is written back to your platform."
    ),

    # Increment 13
    "sync_heading": "Giving data",
    "sync_hint": (
        "Paste your API keys and the system pulls a read-only copy of your "
        "giving. Until Tithely approves API access, import a CSV export "
        "instead. Both land in the same place."
    ),
    "public_key": "Public key",
    "private_key": "Private key",
    "private_key_stored": "A key is stored. Paste a new one to replace it.",
    "org_ref": "Organization ID",
    "save_keys": "Save the keys",
    "keys_saved": "Saved. The private key is encrypted at rest.",
    "keys_cleared": "Keys removed.",
    "last_sync": "Last pulled {when}",
    "never_synced": "Nothing pulled yet",

    "stopped_heading": "Giving that stopped",
    "stopped_intro": (
        "These people had a standing gift and it has gone quiet. That is "
        "usually a discipleship signal before it is a budget problem."
    ),
    "stopped_empty": "Nobody who gives regularly has gone quiet.",
    "stopped_empty_hint": (
        "A standing gift counts as stopped once it is past its own rhythm by "
        "three weeks, so a failed card that retried does not show up here."
    ),
    "stopped_flag": "Stopped",
    "stopped_unmatched": "Not matched to anyone on the roster",

    "mtd": "Giving month to date",
    "recent_gifts": "Recent gifts",
    "no_gifts": "No gifts recorded for this person.",
    "given_total": "{total} across {count} gifts",
    "given_since": "since {date}",
    "recurring_heading": "Standing gift",
    "recurring_line": "{amount} {frequency}, last on {date}",
    "recurring_none": "No standing gift on file.",

    # The review queue
    "queue_title": "Gifts we could not match to a person",
    "queue_subtitle": (
        "The system only attaches a gift by itself when an email address "
        "points at exactly one person. Everything else is here for a human."
    ),
    "queue_empty": "Every gift is matched.",
    "queue_empty_hint": "Nothing waiting.",
    "queue_count": "{count} waiting",
    "queue_suggestion": "Looks like {name}",
    "queue_no_suggestion": "No obvious match",
    "queue_attach": "That is them",
    "queue_attached": "{amount} attached to {name}.",
    "queue_pick": "Someone else",
    "queue_choose": "Choose a person",
    "queue_choose_first": "Pick who this is before attaching it.",
    "queue_ignore": "Not a person here",
    "queue_ignored": "Set aside.",
    "queue_ambiguous": "More than one person could be this. Pick one.",

    "open_admin": "Open {provider}",
    "open_admin_hint": "Opens in a new tab. Sign in there as you normally would.",
    "not_configured": "No giving link set up yet.",
    "not_configured_hint": (
        "Paste the two addresses below and the Giving nav and the member Give "
        "tab both start working."
    ),

    "setup_heading": "Where your giving lives",
    "provider_label": "Platform",
    "admin_label": "Your admin dashboard",
    "admin_placeholder": "https://tithe.ly/...",
    "admin_help": "The page you sign in to when you check giving.",
    "form_label": "Your giving page",
    "form_placeholder": "https://tithe.ly/give_new/www/#/tithely/give-one-time/...",
    "form_help": "The page your people land on when they tap Give.",
    "save": "Save the links",
    "saved": "Saved. Giving is live for staff and members.",
    "cleared": "Giving links cleared.",

    # Member side
    "member_tab": "Give",
    "member_heading": "Give",
    "member_intro": (
        "Giving happens on {church}'s own giving page. It opens in a new tab."
    ),
    "member_button": "Go to the giving page",
    "member_none": "Your church has not set up online giving here yet.",
    "member_none_hint": "Ask the church office how they would like you to give.",
}


GROUPS = {
    "title": "Groups",
    "subtitle": "Who is meeting, and who is in the room.",

    "new_heading": "Start a group",
    "name": "What is it called",
    "name_placeholder": "Wednesday Women",
    "pattern": "When it meets",
    "pattern_placeholder": "Wednesdays 7:00pm",
    "location": "Where",
    "location_placeholder": "The Hollands' house",
    "create": "Create it",
    "created": "{name} created. Add people to it.",
    "name_required": "It needs a name.",

    "empty": "No groups yet.",
    "empty_hint": "Start one, add a few people, and put the next meeting on it.",
    "members": "{count} people",
    "one_member": "1 person",
    "no_members": "Nobody in it yet",
    "led_by": "Led by {names}",
    "no_leader": "No leader named",

    "roster_heading": "Who is in it",
    "add_person": "Add someone",
    "add_person_placeholder": "Search the roster",
    "add": "Add",
    "added": "{name} added to {group}.",
    "already_in": "{name} is already in this group.",
    "remove": "Remove",
    "removed": "{name} removed.",
    "make_leader": "Make leader",
    "make_member": "Make member",
    "role_changed": "{name} is now a {role} of this group.",
    "roster_empty": "Nobody has been added yet.",

    "meetings_heading": "Meetings",
    "meeting_when": "When",
    "meeting_add": "Put a meeting on the calendar",
    "meeting_saved": "Meeting added.",
    "meeting_bad_time": "That does not look like a date and time.",
    "meeting_none": "No meetings scheduled.",
    "meeting_past": "Past",
    "going_count": "{count} going",
    "going_none": "Nobody has answered yet",
    "meeting_delete": "Remove",
    "meeting_deleted": "Meeting removed.",

    # Member side
    "member_tab": "Groups",
    "member_heading": "Your groups",
    "member_none": "You are not in a group yet.",
    "member_none_hint": "Ask a staff member about joining one.",
    "member_next": "Next meeting",
    "member_no_meeting": "Nothing on the calendar yet.",
    "rsvp_prompt": "Can you make it?",
    "rsvp_saved": "Thanks. We have you down as {response}.",
    "rsvp_going": "Going",
    "rsvp_maybe": "Maybe",
    "rsvp_not_going": "Can't make it",
}


# ---------------------------------------------------------------------------
# Metrics: the screen and the digest.
#
# Written flat. A report that only knows how to celebrate is a report nobody
# opens in January, and a pastor reading a quiet month needs the number, not
# a sentence about how numbers are not everything. Nothing here congratulates
# and nothing here apologises.
#
# Labels say what was counted rather than what it means. "Connect cards" and
# not "New guest engagement": the first is a fact and the second is a claim.
# ---------------------------------------------------------------------------
METRICS = {
    "title": "Metrics",
    "subtitle": "What people did, and what moved.",
    "back": "Dashboard",

    "section_asked": "What people asked for",
    "section_moved": "Moved along the rail",
    "section_church": "The church and the staff",

    "connect_cards": "Connect cards",
    "prayer": "Prayer requests",
    "baptism": "Baptism interest",
    "volunteer": "Volunteer interest",
    "moved_to": "Moved to {stage}",
    "new_people": "People added",
    "attendance": "Seats filled",
    "kids": "Kids checked in",
    "contacts": "Contacts logged by staff",

    "this_week": "This week",
    "this_month": "This month",
    "last_week": "Last week",
    "last_month": "Last month",
    "this_year": "This year",
    "last_year": "Last year",
    "vs_week": "on the week before",
    "vs_month": "on the month before",
    "vs_year": "on the year before",
    "no_change": "Same",
    "nothing_before": "Nothing to compare against yet",
    "view_people": "See who",
    "nothing_yet": (
        "Nothing recorded in this period. Numbers appear here as people fill "
        "in forms and staff move them along the rail."
    ),
    "total_moves": "{n} moves along the rail",
    # The screen's own closing line. It used to borrow the digest's, which
    # told somebody already looking at the Metrics page that they could see
    # these figures on the Metrics page. The thing worth saying here is the
    # one that otherwise causes a confused email: why the week starts where
    # it does.
    "screen_close": (
        "Weeks run Monday to Sunday and every number is counted on "
        "{church}'s own clock, not the server's. Tap a number to see who is "
        "behind it."
    ),

    # The digest email.
    #
    # One subject line for both periods, because the label already says which
    # one it is ("Week of November 2", "February 2026"). Two keys holding the
    # same format string would be a difference waiting to be invented.
    #
    # The church leads, because whoever reads these will one day be reading
    # them for several churches, and "in numbers" is there so the subject says
    # what the email is. "The Journey Church: Week of November 2" on its own
    # is indistinguishable from a service plan.
    "digest_subject": "{church}: {label} in numbers",
    "digest_open": (
        "Here is what happened at {church} in {label}. Every number below "
        "is counted from what people actually did in the app."
    ),
    "digest_quiet": (
        "Nothing was recorded in {label}. That is usually a quiet period "
        "rather than a fault, but if you expected activity it is worth "
        "checking that forms are reaching people."
    ),
    "digest_close": (
        "Numbers are counted on {church}'s own clock. You can see the same "
        "figures, and who is behind each one, on the Metrics page in the app."
    ),
    # The link, when the church has a real domain to link to. Its own line so
    # that a church still being set up gets a digest with no broken link in
    # it rather than one pointing at a hostname that does not resolve.
    "digest_link": "See who is behind each number: {url}",
    "digest_line": "{label}: {count}",
    "digest_line_change": "{label}: {count} ({change} {versus})",

    # Settings
    "settings_heading": "Metrics digest",
    "settings_hint": (
        "A summary of what happened, emailed on Monday morning for the week "
        "and on the 1st for the month. One address per line. Leave it empty "
        "and nothing is sent."
    ),
    "settings_label": "Send the digest to",
    "settings_save": "Save recipients",
    "settings_saved": "Saved. The digest will go to these addresses.",
    "settings_none": "Nobody. The digest is not being sent.",
    # The collapsed row. Every other settings row shows the state in its
    # subtitle and a short word in the pill; this one was showing the long
    # hint in both the subtitle and the body, which printed the same
    # paragraph twice on one screen.
    "settings_sub_one": "1 address",
    "settings_sub": "{count} addresses",
    "settings_sub_none": "Not being sent",
    "settings_on": "Sending",
    "settings_off": "Off",
    "settings_bad_email": "{value} does not look like an email address.",
    "settings_send_now": "Send this week's digest now",
    "settings_sent_now": "Sent to {recipients}.",
    "settings_nobody_to_send_to": (
        "Add an address above first. There is nobody to send it to."
    ),
    "settings_sent_already": (
        "This week's digest has already gone to everybody on the list. "
        "Monday's run will not send it twice."
    ),
}


SERVICES = {
    "files_heading": "Team files",
    "files_empty": "No files yet. Upload the curriculum, a chart, or a checklist.",
    "files_hint": "PDFs only, up to {max} MB each. Everyone on this team sees them in their Serve tab.",
    "file_title": "What it is",
    "file_title_placeholder": "October kids curriculum",
    "file_choose": "Choose a PDF",
    "file_upload": "Upload",
    "file_by": "added by {name}",
    "file_delete": "Delete",
    "file_delete_confirm": "Delete this file? The team stops seeing it straight away.",
    "file_deleted": "{title} deleted.",
    "file_added": "Added. Everyone on {team} can open it now.",
    "file_missing": "Choose a PDF to upload.",
    "file_empty": "That file is empty.",
    "file_not_pdf": "That is not a PDF. Save it as a PDF and try again.",
    "file_too_big": "That file is bigger than {limit} MB. Split it up, or share a link to it instead.",
    "file_quota": "Your church has used all {limit} MB of file space. Delete something first.",
    "file_413": "That file was too large to upload.",
    "member_files_heading": "Team files",
    "status_draft_hint": "Draft. Only staff and leaders can see this plan.",
    "status_published_hint": "Published. Everyone serving sees this plan in their Serve tab.",
    "publish": "Publish",
    "unpublish": "Unpublish",
    "published": "{name} is published. The team sees the plan in the app.",
    "unpublished": "{name} is back to a draft. The team no longer sees the plan.",
    "publish_empty": "Add items to the running order before publishing it.",
    "member_plan_pending": "The running order is still being put together. It shows here once it is published.",
    # ---- Name, date, and deleting ------------------------------------------
    "details_heading": "Name and date",
    "details_hint": (
        "Fixing a typo or moving a Sunday takes one save, published or not. "
        "The team sees the change where they already are."
    ),
    "details_name": "What this service is called",
    "details_date": "Date",
    "details_time": "Start time",
    "details_save": "Save",
    "details_name_required": "A service needs a name.",
    "details_date_required": "A service needs a date.",
    "details_saved": "Saved.",
    "details_saved_name": "Renamed to {name}.",
    "details_saved_moved": "Moved to {when}.",
    "details_saved_moved_live": "Moved to {when}. This service is published, so the team sees the new time now.",

    "delete_heading": "Delete this service",
    "delete_hint": (
        "The running order, the roles, and who was asked go with it. There "
        "is no undo. If people have already been asked, tell them: deleting "
        "this does not send anything."
    ),
    "delete_hint_live": "This service is published, so the team can see it right now.",
    "delete_confirm": "Yes, delete it",
    "delete_button": "Delete",
    "delete_confirm_required": "Tick the box first. Deleting a service cannot be undone.",
    "deleted": "{name} on {when} is gone.",

    # ---- Clone ------------------------------------------------------------
    # This replaced "Save as a template". A service type still carries a
    # running order for new services; cloning is the shortcut staff actually
    # reach for, which is "this Sunday again, next Sunday".
    "clone_heading": "Clone this service",
    "clone_hint": (
        "Copies the running order and the roles this service needs onto a "
        "new date. The team is not copied: who served this week is not who "
        "is free next week."
    ),
    "clone_date": "The new date",
    "clone_time": "Start time",
    "clone_time_hint": "Leave it as it is to keep the same time of day.",
    "clone_save": "Create the copy",
    "clone_date_required": "Pick a date for the copy.",
    "cloned": "Copied {count} items onto {when}. It is a draft until you publish it.",
    "cloned_one": "Copied 1 item onto {when}. It is a draft until you publish it.",
    "clone_empty_hint": "There is nothing in the running order yet, so a copy would be empty too.",
    # This card's heading was missing entirely, so it rendered as an empty
    # <h2> above the box. Found by the template key check in
    # tests/test_content_keys_exist.py, which did not used to read Jinja.
    "headcount_heading": "Attendance",
    "headcount_placeholder": "How many were here",
    "headcount_save": "Save",
    "headcount_hint": "Everyone in the room, kids included. The dashboard's attendance number comes from here.",
    # ---------------------------------------------------------------------
    # Attendance history and the services report.
    #
    # The wording avoids "growth" as a headline. A church reading a bad month
    # does not need the screen to be cheerful about it, and a page that only
    # knows how to celebrate is a page nobody opens in January.
    # ---------------------------------------------------------------------
    "attendance_title": "Attendance",
    "attendance_subtitle": "Every Sunday that has happened, and what changed.",
    "attendance_back": "Services",
    "attendance_report": "Download report",
    "attendance_report_hint": "Who served and the head count, as a PDF.",
    "attendance_empty": (
        "No services have happened yet. Numbers appear here as head counts "
        "are entered on each service plan."
    ),
    "attendance_none_counted": (
        "No head counts have been entered yet. Add one on any past service "
        "plan and this fills in."
    ),
    "attendance_col_week": "Sunday",
    "attendance_col_count": "In the room",
    "attendance_col_change": "On the week before",
    "attendance_col_average": "4 week average",
    "attendance_col_served": "Volunteers",
    "attendance_no_count": "Not counted",
    "attendance_first": "First week shown",

    "attendance_stat_average": "Average",
    "attendance_stat_latest": "Last Sunday",
    "attendance_stat_best": "Best Sunday",
    "attendance_stat_trend": "Last 4 weeks vs the 4 before",
    "attendance_counted_of": "{counted} of {weeks} Sundays counted",
    "attendance_trend_flat": "No change",
    "attendance_trend_short": "Not enough counted Sundays yet",
    "attendance_window": "Last {weeks} Sundays",
    "attendance_window_year": "Last year",
    "attendance_window_quarter": "Last 13 weeks",
    "attendance_window_two": "Last 2 years",

    "report_subtitle": "The last {weeks} Sundays",

    "headcount_saved": "Headcount saved.",
    "headcount_bad": "That is not a headcount. Use a whole number.",
    "title": "Services",
    "subtitle": "Plan Sunday and fill the team.",

    # The week strip
    "ahead_heading": "Plan ahead",
    "ahead_hint": "Plan weeks out, not the night before. Open a Sunday to work on it.",
    "ahead_count": "{count} scheduled",
    "ahead_roles": "{filled} of {total} roles",
    "ahead_no_roles": "No roles listed",
    "ahead_add": "Add a Sunday",

    # The plan header
    "plan_for": "{day} at {time}",
    "plan_ends": "Ends at {time}. Change any element and every time after it moves.",
    "songs_word": "Song",
    "element_word": "Element",
    "roles_filled": "{filled} of {total} roles filled",
    "roles_none": "No roles listed for this service",

    # The side panel
    "open_roles_heading": "Open roles",
    "open_roles_none": "Every role is filled.",
    "open_roles_count": "{count} open",
    "open_roles_filled": "{filled} of {wanted} filled",
    "add_heading": "Add to the plan",
    "waiting_heading": "Waiting on",
    "waiting_none": "Everybody has answered.",
    # The filter above the list of who is already serving. Separate from the
    # picker filter below it: this one hides rows, that one narrows a
    # dropdown.
    "serving_filter_all": "All",
    "serving_filter_none": "No team",
    "serving_filter_label": "Show one team",
    "serving_filter_count": "{name} ({count})",

    # The team filter on the serving picker. A church with forty people on
    # the roster should not scroll past all forty to find a drummer.
    "filter_team": "Team",
    "filter_team_all": "Everyone",
    "filter_team_empty": "Nobody is on this team yet",
    "filter_team_hint": "Narrows the two lists below to one team.",

    "team_heading": "Who is serving",
    "team_none": "Nobody asked yet.",

    # Songs on the plan
    "songs_heading": "Songs for this Sunday",
    "songs_none": "No songs in the plan yet.",
    "songs_ccli": "CCLI {number}",
    "songs_no_ccli": "No CCLI number on file",
    "songs_open": "Open in SongSelect",
    "songs_licence_note": (
        "Charts attached from SongSelect open only for staff, leaders, and "
        "the people scheduled on this service."
    ),
    "chart_open": "Chart",
    "key_set": "{title} is now in {key}.",
    "key_change": "Key",

    # Service types and templates
    "types_title": "Service types",
    "types_subtitle": "The shape a Sunday usually takes, so you are not rebuilding it every week.",
    "type_name": "What kind of service",
    "type_name_placeholder": "Sunday Morning",
    "type_add": "Add the type",
    "type_added": "{name} added. Build its usual running order.",
    "types_empty": "No service types yet.",
    "types_empty_hint": (
        "Sunday Morning, Wednesday Youth, Christmas Eve. Each one holds the "
        "running order that rarely changes."
    ),
    "template_heading": "Its usual running order",
    "template_hint": (
        "Copied into every new service of this type. Leave songs blank if you "
        "pick them each week; the slots still appear."
    ),
    "template_empty": "Nothing in the template yet.",
    "template_minutes": "{minutes} minutes",
    "needs_heading": "Who it usually needs",
    "needs_hint": "Shown as filled or short on every plan of this type.",
    "needs_position": "Position",
    "needs_wanted": "How many",
    "needs_add": "Add",
    "needs_added": "{name} added.",
    "needs_empty": "No positions listed yet.",
    "needs_line": "{position}, {wanted}",

    # Plan
    "section_add": "Add a section",
    "section_placeholder": "Worship",
    "section_hint": "A heading to group what follows. It takes no time of its own.",
    "move_up": "Up",
    "move_down": "Down",
    "moved": "Moved.",
    # Dragging the running order. The handle's label is read aloud by a
    # screen reader, which is why it names the item rather than saying
    # "drag handle".
    "drag_label": "Move {title}",
    "drag_hint": "Drag a row to reorder. Or use the arrows on a handle.",
    "starts_at_item": "{time}",
    "plan_runs": "Runs {start} to {end}",
    "plan_total": "{minutes} minutes of plan",
    "copy_heading": "Start from a previous week",
    "copy_hint": (
        "Replaces this plan with that one. Who served is not copied: last "
        "week's team is not this week's, and nobody should find out they are "
        "playing by reading it."
    ),
    "copy_do": "Copy it here",
    "copied": "Copied {count} items from {name}.",
    "copy_none": "No earlier service to copy from.",

    "staffing_heading": "Still needed",
    "staffing_full": "Fully staffed.",
    "staffing_line": "{position}: {filled} of {wanted}",
    "staffing_short": "{position}: short {count}",
    "staffing_accepted": "{count} accepted",
    "staffing_none": "No positions listed for this service.",

    "new_heading": "Plan a service",
    "name": "What is it",
    "name_placeholder": "Sunday",
    "use_type": "Use a type",
    "no_type": "One off, no type",
    "when": "When",
    "create": "Add it",
    "created": "{name} added. Build the plan.",
    "bad_time": "That does not look like a date and time.",

    "upcoming": "Coming up",
    "past": "Recent",
    "empty": "Nothing planned yet.",
    "empty_hint": "Put the next four Sundays on the calendar and build them out.",
    "runtime": "{minutes} minutes",
    "team_status": "{accepted} in, {waiting} waiting, {declined} out",

    # Plan editor
    "plan_heading": "The running order",
    "plan_empty": "Nothing in the plan yet.",
    "add_element": "Add an element",
    "add_song": "Add a song",
    "element_title": "What happens",
    "element_placeholder": "Welcome and announcements",
    "minutes": "Minutes",
    "item_notes": "Notes",
    "item_delete": "Remove",
    "item_added": "Added to the plan.",
    "item_removed": "Removed.",
    "item_title_required": "Every item needs a name.",

    # Before the service.
    #
    # The service start time is the one the church publishes, so it stays
    # where it is. Setting up is entered as its own block, which is clocked
    # backwards from that start: the lines add up to the time the team is
    # asked to be there.
    "pre_heading": "Before the service",
    # The one line on the plan itself that names the feature, for a church
    # that has not used it yet. It links to the form that fills it.
    "pre_open": "Add what happens before the service",
    "pre_sub": "Setting up, sound check, prayer. These run before the start "
               "time and do not move it.",
    "pre_add": "Add before the service",
    "pre_placeholder": "Sound check",
    "pre_label": "Before the service",
    "pre_none": "Nothing before the service yet.",
    # The rule across the plan where setting up ends. Its own words rather
    # than the heading of the screen, which says what the page is, not what
    # the line is.
    "pre_divider": "Service starts",
    "pre_call": "Team arrives {time}",
    "pre_call_long": "Team arrives at {time}, {count} minutes before the start.",
    # Editing a line that is already in the plan.
    "item_edit": "Edit",
    "item_save": "Save this line",
    "item_edit_close": "Done",
    "item_saved": "Saved.",
    "item_title_label": "What happens",
    "item_notes_label": "Notes",
    "item_notes_hint": "Shown under the line on the plan and in the email.",

    # Pinning a line to the clock.
    #
    # "Starts at" rather than "pinned" or "anchored": the words on the screen
    # say what the setting does, not what the feature is called.
    "pin_label": "Starts at",
    "pin_hint": (
        "Leave blank and this line starts when the one above it ends. Set a "
        "time and it starts exactly then, whatever is above it."
    ),
    "pin_bad": "That is not a time. Try 9:45.",
    "pin_dropped": (
        "The fixed start time was removed, because it meant one thing before "
        "the service and nothing after it. Set it again if you still need it."
    ),
    "pin_clash": "Set to start before the line above it finishes.",
    "pin_mark": "Fixed",

    "item_pre_on": "Moved to before the service.",
    "item_pre_off": "Moved into the service.",
    "item_pre_to": "Move before the service",
    "item_pre_from": "Move into the service",
    "song_required": "Pick a song.",
    "key_label": "Key",
    "key_default": "Song default",
    "key_bad": "{key} is not a key. Try G, Bb, F#m, or Am.",
    "capo": "capo {capo}, play {shape}",
    "no_key": "No key set",

    # Songs
    "songs_title": "Songs",
    "songs_subtitle": "Titles, keys, CCLI numbers, and the charts your band plays from.",
    "songs_why": (
        "Add a song by hand here. Lyrics are never stored as text. Charts are "
        "kept as the PDF you downloaded from SongSelect under your church's "
        "licence, and open only for staff, leaders, and whoever is scheduled "
        "on a service that uses the song."
    ),
    "song_title": "Title",
    "song_author": "Author",
    "song_ccli": "CCLI number",
    "song_key": "Usual key",
    "song_tempo": "BPM",
    "song_add": "Add the song",
    "song_added": "{title} added.",
    "song_used": "used {count} times",
    "song_unused": "not used yet",
    "songs_empty": "No songs yet.",
    "songs_empty_hint": "Add the ones you actually sing. Ten is a good start.",

    # SongSelect import
    "import_heading": "Import from SongSelect",
    "import_steps": (
        "In SongSelect, download a song as a PDF chart, a USR file, a text "
        "file, or ChordPro, and drop up to {max} here at once. Each one adds "
        "the song with its writers, CCLI number, and key. A PDF is also kept "
        "as the song's chart for the band."
    ),
    "import_why_api": (
        "CCLI only opens a direct SongSelect connection to a short list of "
        "approved software partners, so downloads are the way in."
    ),
    "import_browse": "Find songs on SongSelect",
    "import_choose": "SongSelect files",
    "import_submit": "Import the songs",
    "import_none_chosen": "Choose at least one file downloaded from SongSelect.",
    "import_too_many": "That is {count} files. Import up to {max} at a time.",
    "import_added": "{count} added to your songs.",
    "import_updated": "{count} already here, details filled in.",
    "import_unchanged": "{count} already here with nothing new.",
    "import_skipped": "{name}: {why}",
    "import_why_empty": "the file is empty.",
    "import_why_too_big": "too big to be a SongSelect download.",
    "import_why_pdf_unreadable": (
        "this PDF has no text we can read, which usually means a scan. Add "
        "the song by hand, then attach the PDF on its row."
    ),
    "import_why_pdf_no_ccli": (
        "no CCLI song number in this PDF, so it does not look like a "
        "SongSelect chart. Add the song by hand, then attach the PDF on its row."
    ),
    "import_charts": "Charts attached: {count}.",
    "chart_heading": "Charts",
    "chart_attach": "Attach a PDF chart",
    "chart_label": "What is it (optional)",
    "chart_label_placeholder": "Chord chart in G",
    "chart_upload": "Attach",
    "chart_added": "Chart attached to {title}.",
    "chart_duplicate": "That chart is already on {title}.",
    "chart_deleted": "{title} removed.",
    "chart_delete": "Remove",
    "chart_delete_confirm": "Remove this chart? Anyone scheduled will lose it from their plan.",
    "import_why_wrong_type": "not a SongSelect download. Use USR, TXT, or ChordPro.",
    "import_why_unreadable": "we could not find a song title in it.",
    "import_why_no_title": "we could not find a song title in it.",
    "import_why_no_ccli": (
        "no CCLI song number in it, so it does not look like a SongSelect "
        "download."
    ),
    "songselect_link": "SongSelect",
    "licence_line": "CCLI License #{number}",
    "licence_missing": "Add your CCLI license number in Settings so it shows here.",

    # Teams
    "teams_title": "Teams",
    "teams_subtitle": "Who serves, and what they do.",
    "team_name": "Team name",
    "team_name_placeholder": "Worship",
    "team_add": "Add the team",
    "team_added": "{name} added. Add the positions people fill.",
    "position_add": "Add a position",
    "position_placeholder": "Acoustic",
    "position_added": "{name} added.",
    "positions_empty": "No positions yet.",
    "members_empty": "Nobody on this team yet.",
    "teams_empty": "No teams yet.",
    "teams_empty_hint": "Worship, Kids, Hospitality, Tech. Whatever you actually run.",
    "member_add": "Add someone",
    "member_added": "{name} is on {team}.",
    "member_removed": "{name} removed from the team.",
    "already_on": "{name} is already on this team.",

    # Assignments
    "who_heading": "Who is serving",
    "who_empty": "Nobody asked yet.",
    "assign": "Ask them",
    # Two of these, because the flash message used to claim something that
    # had not happened. "Asked to play drums" was shown for a plan that sent
    # nothing, so a leader believed the team knew. Now the wording says which
    # of the two actually occurred.
    "assigned": "{name} added to the plan. Publish it to ask them.",
    "assigned_asked": "{name} asked to play {position}.",
    "already_asked": "{name} has already been asked for that.",
    "unassign": "Remove",
    "unassigned": "Removed from the plan.",
    "unassigned_told": "Removed from the plan, and told.",

    # Being taken off a plan, for somebody who was asked about it. Nobody who
    # was never asked hears this.
    "removed_subject": "You are off the plan for {date}",
    "removed_body": (
        "Hi {name},\n\n"
        "You have been taken off the plan for {service} on {date}. You were "
        "down for {position}.\n\n"
        "Nothing is needed from you. If this looks wrong, reply to whoever "
        "asked you and they can put you back on.\n\n{church}"
    ),
    "removed_push_title": "{church}",
    "removed_push_body": "You are off the plan for {date} ({position}).",

    # The running order does not fit in a notification and reads as nonsense
    # truncated, so this says the plan is out and which slot they are in.
    "plan_push_title": "{service} plan is out",
    "plan_push_body": "You are on for {position}, {date}. Tap for the order.",

    "send_heading": "Send the plan",
    "send_hint": (
        "Emails everyone on the plan the running order and what you have asked "
        "them to do. Anyone who has already answered still gets it."
    ),
    "send": "Send it",
    "sent": "Queued for {count} people. It goes out on the next worker run.",
    "send_nobody": "Nobody is on this plan yet.",

    # Asking a volunteer whether they can serve, as opposed to sending the
    # running order to people already committed.
    # The strands of a Sunday: the main service, kids, operations.
    "track_heading": "This Sunday",
    "track_hint": (
        "One Sunday, one date, one publish. Each strand keeps its own running "
        "order and its own volunteers."
    ),
    "track_add": "Add a strand",
    "track_add_name": "What to call it",
    "track_add_from": "Start it from",
    "track_add_blank": "Nothing, start empty",
    "track_added": "{name} added.",
    "track_renamed": "Renamed to {name}.",
    "track_deleted": "{name} removed.",
    "track_name_required": "Give it a name, or pick what to start it from.",
    "track_duplicate": "This Sunday already has a strand called {name}.",
    "track_last": (
        "This is the only strand. A Sunday needs one, so delete the Sunday "
        "itself if that is what you meant."
    ),
    "track_remove_heading": "Remove this strand",
    "track_remove_warning": (
        "The running order and the {count} people on it go with it. The rest "
        "of the Sunday is untouched."
    ),
    "track_remove_warning_empty": "Nothing is on it yet.",
    "track_remove_confirm": "Yes, remove it and what is on it",
    "track_remove_button": "Remove the strand",
    "track_confirm_required": "Tick the box first.",
    "track_rename": "Rename",
    "track_count": "{count} serving",
    "track_empty_plan": "No running order on this one yet.",

    "invite_heading": "Ask them to serve",
    "invite_hint": (
        "Emails everyone who has not answered yet, with Accept and Decline in "
        "the message. They do not need to sign in."
    ),
    "invite_button": "Send the invites",
    "invite_button_again": "Ask the rest again",
    # Never asked and asked-but-silent are different problems with different
    # answers, so they do not share a label. Calling somebody "not asked yet"
    # after you asked them on Tuesday is how a leader asks twice.
    "invite_unasked": "{count} not asked yet",
    "invite_unasked_one": "1 not asked yet",
    "invite_waiting": "Waiting on {count}",
    "invite_waiting_one": "Waiting on 1",
    "invite_all_answered": "Everyone has answered",
    "invite_nobody": "Everyone on this plan has already answered.",
    "invite_sent": "Asked {count} people. It goes out on the next worker run.",
    "invite_sent_one": "Asked 1 person. It goes out on the next worker run.",
    "invite_subject": "Can you serve on {date}?",
    "invite_body": (
        "Hello {name},\n\n"
        "You are down to serve at {church}.\n\n"
        "  What: {service}\n"
        "  When: {date}\n"
        "{arrive}"
        "  Doing: {position}\n\n"
        "Let us know either way:\n{link}\n\n"
        "It takes two taps and you do not need to sign in. If something "
        "changes later, open the same link and change your answer.\n\n"
        "{church}"
    ),
    # Blank when the plan has no pre-service block, so the line simply is not
    # there rather than saying "Arrive: the service time".
    "invite_arrive": "  Arrive: {time}\n",
    "invite_push_title": "{church}",
    "invite_push_body": "Can you serve as {position} on {date}?",

    # The page that link opens.
    "invite_page_heading": "Can you serve?",
    "invite_asked_by": "{church} has you down for this.",
    "invite_what": "What",
    "invite_when": "When",
    "invite_doing": "Doing",
    "invite_accept": "Yes, I can",
    "invite_decline": "No, not this time",
    "invite_pick_one": "Pick one of the two.",
    "invite_already": "You answered this already. You can change it below.",
    "invite_answered_yes": "Thank you. You are down to serve.",
    "invite_answered_no": "Thanks for letting us know.",
    "invite_change": "Change your answer",
    "invite_see_all": "See everything you are serving",
    "invite_past": "This one has already happened.",
    "resend": "Send it again",
    "sent_on": "Sent {date}",

    "email_subject": "{service} plan, {date}",
    "email_body": (
        "Hello {name},\n\n"
        "You are on the plan for {service}, {date}.\n\n"
        "You are down for: {position}\n\n"
        "Running order:\n{plan}\n"
        "\nOpen the app to accept or let us know you cannot make it.\n\n"
        "{church}"
    ),

    # Member side
    "member_tab": "Serve",
    "member_heading": "Serving",
    "member_none": "You are not on a plan right now.",
    "member_none_hint": "When someone asks you to serve, it turns up here.",
    "member_asked": "You have been asked to serve",
    "member_accept": "I can do it",
    "member_decline": "I cannot make it",
    "member_accepted": "You are down for {position}.",
    "member_declined": "Thanks for letting us know.",
    "member_change": "Change your answer",
    "member_plan": "The plan",

    # Dates a volunteer is away.
    #
    # Worded as the volunteer saying something, not as the church recording
    # something about them. "Dates you are away" rather than "Unavailability",
    # and no field asks them to justify it.
    "away_heading": "Dates you are away",
    "away_sub": "Tell us when you cannot serve and we will not ask you for "
                "those dates.",
    "away_none": "You have not told us about any dates.",
    "away_from": "From",
    "away_to": "To",
    "away_to_hint": "Leave blank for one day",
    "away_note": "Anything we should know",
    "away_note_placeholder": "Out of town",
    "away_add": "Add these dates",
    "away_remove": "Remove",
    "away_added": "Thanks, we will not ask you for those dates.",
    "away_removed": "Removed.",
    "away_date_required": "Pick the first date you are away.",
    "away_date_bad": "That date did not make sense. Try again.",
    "away_backwards": "The last date is before the first one.",
    "away_one_day": "{date}",
    "away_range": "{start} to {end}",

    # What a leader sees. The picker says it beside the name, so the usual
    # case is nobody being asked in the first place.
    "away_picker": "{name} (away)",
    "away_warning": "{name} said they are away on {date}, so they have not "
                    "been asked. Use {button} to ask anyway.",
    # One word. The row already names the Sunday the plan is for, and a
    # longer pill squeezed the name column hard enough that the
    # browser started breaking names mid-word.
    "away_on_plan": "Away",
}


KIDS = {
    "title": "Kids",
    "subtitle": "Who is in the room, and who took them home.",

    "open_heading": "Open a session",
    "session_name": "What is it",
    "session_placeholder": "Sunday 9:30",
    "session_when": "When",
    "open_it": "Open it",
    "opened": "{name} is open. The kiosk is live.",
    "bad_time": "That does not look like a date and time.",

    "no_open_session": "No session is open.",
    "no_open_session_hint": (
        "Open one before a Sunday and the kiosk starts accepting families."
    ),
    "close": "Close the session",
    "closed": "{name} closed.",
    "reopen": "Reopen it",
    "close_warning": (
        "{count} children are still in a room. Closing the session does not "
        "check them out, and it should not: staff need to see them."
    ),
    "still_in": "{count} still in a room",
    "collected": "{count} collected",

    "present_heading": "In the rooms",
    "present_empty": "Nobody checked in yet.",
    "checked_in_at": "In at {time}",
    "collected_by": "Collected by {name} at {time}",
    "collected_unknown": "Collected at {time}",

    "open_kiosk": "Open the kiosk",
    "kiosk_exit": "Exit kiosk",

    # Kiosk
    "kiosk_welcome": "Welcome. Let's check in.",
    "kiosk_prompt": "Enter your family's check-in code.",
    "kiosk_clear": "Clear",
    "kiosk_delete": "Delete",
    "kiosk_forgot": "Forgot your code?",
    # Was "kiosk_new_family", written for a screen that was never built and
    # referenced by nothing for months. The screen exists now and the
    # wording is the one on it.
    "kiosk_first_time": "First time here? Check your child in",

    # First time at this church, standing at the kiosk.
    #
    # The wording avoids "register" and "sign up" throughout. A parent is
    # being asked for their child's name so the child can be looked after
    # for an hour, not enrolled in anything, and the words that imply
    # otherwise are the words that make somebody put the iPad down.
    "first_time_heading": "Welcome. Let's get them checked in.",
    "first_time_lede": (
        "A couple of details and we will print a name tag. It takes about a "
        "minute, and next week you will just need your phone number."
    ),
    "first_time_you": "About you",
    "first_time_first": "Your first name",
    "first_time_last": "Last name",
    "first_time_phone": "Mobile number",
    "first_time_phone_hint": (
        "This is how we reach you if we need you during the service, and how "
        "you check in next time."
    ),
    "first_time_kids": "Who are we looking after?",
    "first_time_kids_hint": (
        "First name is all we need. A birthday helps us put them in the "
        "right room."
    ),
    "first_time_child_first": "Child's first name",
    "first_time_child_birthdate": "Date of birth",
    "first_time_another": "Add another child",
    "first_time_submit": "Check them in",
    "first_time_back": "Back",
    "first_time_needs_parent_name": "We need your first name.",
    "first_time_needs_phone": "We need a phone number so we can reach you.",
    "first_time_needs_child": "Add at least one child's first name.",
    "first_time_needs_more": "Something was missing. Have another look.",
    # Written on the card so a pastor reading the Guests screen on Monday
    # knows where this family came from and why there is no email on it.
    "first_time_card_note": "First visit, checked a child in at kids check-in.",
    "first_time_done": "You are all set.",
    "first_time_next_week": (
        "Next week, type your phone number or your family code {pin} to "
        "check in."
    ),
    "kiosk_unknown": "We do not recognise that code. Try again, or ask a volunteer.",
    "kiosk_too_many": (
        "Too many tries. Ask a volunteer at the desk and they will check you in."
    ),
    "kiosk_closed": "Check-in is not open right now.",
    # Two families sharing four digits. One more question, and nothing on the
    # screen until it is answered.
    "kiosk_tie_heading": "One more thing",
    "kiosk_tie_hint": (
        "More than one family uses those digits. What is your last name?"
    ),
    "kiosk_last_name": "Last name",
    "kiosk_tie_go": "Continue",
    "kiosk_still_tied": (
        "We need a volunteer for this one. Ask at the desk and they will check "
        "you in."
    ),
    "kiosk_prompt_phone": "Enter the last four digits of your phone number.",

    "family_heading": "Who is here today?",
    "family_hint": "Tap everyone you are checking in, then check them in.",
    "family_none": "Nobody on this household is set up for kids check-in.",
    "family_already": "Already checked in",
    "check_in": "Check them in",
    "check_in_none": "Pick at least one person.",

    "label_heading": "Checked in",
    "label_code": "Pickup code",
    "label_hint": (
        "Show this code when you collect them. It is only good for today. "
        "Your check-in code stays the same and is not a pickup code."
    ),
    "label_children": "Checked in: {names}",
    "label_done": "Done",
    "label_print": "Print name tags",
    # The fallback wording, for a device with no print function. On anything
    # that can print, the script swaps this for the one below, because the
    # tags do not open in a separate window there: the printer dialog comes
    # up over this screen and check-in is still underneath it.
    "label_print_hint": (
        "The tags open in a separate window. Use the share button there, then "
        "Print."
    ),
    "label_print_now_hint": (
        "The printer box opens straight away. Pick the printer and tap Print."
    ),
    "label_print_file": "Open as a file instead",
    # Shown only on a tablet that is inside the installed app and has no way
    # to open a file. Names the device as the problem, because a volunteer's
    # first assumption is that they tapped the wrong thing.
    "label_cannot_print": "This tablet cannot print from inside the app.",
    "label_cannot_print_why": (
        "Apple does not allow printing from an app's built-in browser. The "
        "tags are ready and nothing is lost. To print them, open check-in in "
        "Safari instead of the app and use the share button:"
    ),

    # ---------------------------------------------------------------------
    # The print self-test. Written for a volunteer holding the tablet, not
    # for whoever maintains the app: every line says what to do next rather
    # than what is technically true.
    # ---------------------------------------------------------------------
    "kiosk_printcheck": "Can this tablet print?",
    "printcheck_heading": "Can this tablet print?",
    "printcheck_intro": (
        "Worth two minutes on a weekday. Everything below is read off this "
        "tablet, right now."
    ),
    "printcheck_yes": "Yes",
    "printcheck_no": "No",
    # Phrased as a yes or no question, because the answer is rendered as a
    # Yes or No pill. "Where this is running" with a No beside it answers a
    # question nobody asked.
    "printcheck_where": "Running somewhere that can print",
    "printcheck_where_app": "No. This is inside the installed app",
    "printcheck_where_browser": "Yes. This is a normal browser",
    "printcheck_opener": "Can open a tag outside the app",
    "printcheck_opener_yes": "Yes, found",
    "printcheck_opener_no": "No.",
    "printcheck_opener_has": "This app has:",
    "printcheck_opener_none": "This app has no plugins at all.",
    "printcheck_window": "Printing built into this screen",
    "printcheck_window_yes": "Available",
    "printcheck_window_no": "Not available, which is normal on an iPad",
    "printcheck_ok": "This tablet can print name tags.",
    "printcheck_ok_why": (
        "Tap the sample below. It should open with a share button, and Print "
        "is in there."
    ),
    "printcheck_bad": "This tablet cannot print name tags.",
    "printcheck_bad_why": (
        "Apple does not allow printing from inside an app. Nothing is wrong "
        "with the printer or with check-in. Open this address in Safari "
        "instead of the app and everything here will work:"
    ),
    "printcheck_try": "Try a real one",
    "printcheck_try_hint": (
        "A sample tag with made-up details, on the roll this church is set "
        "to: {size}. If it comes out blank or spread across several labels, "
        "the roll setting is wrong rather than the printer."
    ),
    "printcheck_sample": "Print a sample tag",
    "printcheck_back": "Back to check-in",

    # What is on the sample. Invented, and visibly so: a volunteer must never
    # mistake a sample for a tag that authorises collecting a child.
    "sample_first": "Sample",
    "sample_last": "Not a real child",
    "sample_room": "Test print",
    "sample_code": "SAMPLE",
    "sample_when": "Test print",

    # The tablet, as a device rather than as a screen.
    "kiosk_only": (
        "This tablet is set up for check-in only. Ask a staff member if you "
        "need something else."
    ),
    "kiosk_setup_title": "Set this tablet up for check-in",
    "kiosk_setup_body": (
        "This signs the tablet in for check-in and nothing else. It stays "
        "signed in, so nobody has to log in on a Sunday morning. The link "
        "works once and stops working after this."
    ),
    "kiosk_setup_named": "Setting up: {label}",
    "kiosk_setup_go": "Set this tablet up",
    "kiosk_setup_done": "This tablet is set up for check-in.",
    "kiosk_setup_invalid_title": "That link has already been used",
    "kiosk_setup_invalid_body": (
        "A setup link works once and lasts a day. Ask whoever sent it to make "
        "another one in Settings, under Check-in tablets."
    ),
    "kiosk_idle_notice": "Starting over.",

    # Name tags
    "tags_title": "Name tags",
    "tags_print": "Print",
    "tags_pdf": "Open as a file",
    "tags_back": "Back",
    "tags_done": "Done",
    "tags_per_page": "One tag per page",
    "tags_per_page_hint": (
        "Turn this on for a label printer. Leave it off to fit several tags on "
        "a sheet of paper."
    ),
    # Shown instead of the toggle once a roll is set, because a roll is one
    # label per tag whatever anybody ticks.
    "tags_on_a_roll": (
        "One tag per label, at {size}. Change the roll in Settings if that is "
        "not what is in the printer."
    ),
    "tags_pickup_title": "Pickup tag",
    "tags_pickup_for": "For the adult who brought them",
    "tags_code_label": "Pickup code",
    "tags_room": "Room",
    "tags_none": "Nobody from this family is checked in to that session.",
    "tags_reprint": "Reprint tag",
    "tags_reprint_family": "Reprint the family's tags",
    "tags_reprinted": "Reprinted. The pickup code has not changed.",
    "tags_collected_note": "Already collected",

    # Checking a child out from the staff list rather than from the desk.
    "roster_check_out": "Check out",
    "roster_checked_out": "{name} checked out.",
    "roster_already_out": "{name} was already collected.",
    "roster_no_name": (
        "Checked out from the staff list. Nobody was recorded as collecting "
        "them, so use the desk when you can."
    ),

    # Deleting a session. The copy carries the warning, because the audit
    # entry is the only thing left afterwards.
    "delete_confirm_required": "Confirm before deleting a session.",
    "delete_button": "Delete",
    # Named and counted. "Are you sure?" is a question nobody reads.
    "delete_confirm_js": (
        "Delete {name} on {when}?\n\n"
        "{count} check-ins go with it, including who collected each child. "
        "This cannot be undone. The audit log keeps a note of what was here."
    ),
    "delete_close_first": (
        "Close the session before deleting it. Children may be in a room right "
        "now, and their pickup codes would go with it."
    ),
    "deleted": "{name} on {when} is gone.",

    # Forgot the code
    "forgot_heading": "We will send you your code",
    "forgot_hint": "Type the email address the church has for you.",
    "forgot_email": "Email address",
    "forgot_send": "Send it",
    # One message either way, so the kiosk cannot be used to find out who
    # attends by typing addresses at it.
    "forgot_sent": (
        "If we have that address on file, your check-in code is on its way."
    ),
    "forgot_back": "Back",
    "forgot_email_subject": "Your check-in code at {church}",
    "forgot_email_body": (
        "Hello {name},\n\n"
        "Your family's check-in code at {church} is {pin}.\n\n"
        "Use it at the kids check-in kiosk. It tells us which family you are. "
        "It is not a password and it does not authorize a pickup: the pickup "
        "code is printed when you check in and changes every week.\n\n"
        "{church}"
    ),

    # ---------------------------------------------------------------------
    # Telling a household who is in a room and who has left it.
    #
    # The pickup code appears in none of these. It is a live credential for
    # removing a child from a room, it already lives on the printed tag that
    # was handed to one person, and a notification is rendered on a lock
    # screen in a crowded lobby and delivered by a company that is not us.
    # ---------------------------------------------------------------------
    "notify_somebody": "Your family",
    "notify_in_subject": "{names} checked in",
    "notify_in_body": (
        "Hi {name},\n\n"
        "{names} checked in at {church} this morning.{where}\n\n"
        "The pickup code is on the tag printed at the desk. You will need it "
        "to collect them, and it is not in this email on purpose.\n\n"
        "{church}"
    ),
    "notify_in_rooms": " Room: {rooms}.",
    "notify_in_no_room": "",
    "notify_in_push_title": "{church}",
    "notify_in_push": "{names} checked in.",
    "notify_in_push_rooms": "{names} checked in. Room: {rooms}.",

    "notify_out_subject": "{names} collected",
    "notify_out_body": (
        "Hi {name},\n\n"
        "{names} have been collected from kids at {church}.{by}\n\n"
        "If that was not expected, find a leader at the desk now rather than "
        "replying to this.\n\n"
        "{church}"
    ),
    # Free text a volunteer typed, so it goes in as written. Often a
    # grandparent who is not on the roster, which is exactly the case worth
    # telling a parent sitting in the service about.
    "notify_out_by": " Collected by: {who}.",
    "notify_out_by_nobody": " Nobody was recorded as collecting them.",
    "notify_out_push_title": "{church}",
    "notify_out_push": "{names} have been collected.",
    "notify_out_push_by": "{names} collected by {who}.",

    # Check-out
    "checkout_heading": "Collect a child",
    "checkout_prompt": "Enter the pickup code from the check-in.",
    "checkout_prompt_phone": (
        "Enter the last four digits of the phone number on the tag."
    ),
    "checkout_tie_hint": (
        "More than one family is using that code today. What is the last name?"
    ),
    "checkout_tied": (
        "That code reaches more than one family. Add the last name before "
        "checking anybody out."
    ),
    "checkout_find": "Find them",
    "checkout_unknown": "No children are checked in under that code.",
    "checkout_who": "Who is collecting?",
    "checkout_who_hint": "The name of the adult taking them. Write what is true.",
    "checkout_confirm": "Check them out",
    "checkout_done": "{names} checked out.",
    "checkout_already": "Already collected.",
    "checkout_none": "Pick at least one child.",
}


MESSAGES = {
    "chat_email_subject": "{name} posted in {room}",
    "chat_email_body": (
        "Hello {first_name},\n\n"
        "{name} posted in {room}:\n\n"
        "  {excerpt}\n\n"
        "Open the app to read the rest and reply:\n{link}\n\n"
        "You get one of these at most every half hour per room. To stop them, "
        "open the app, go to You, and turn off Chat messages."
    ),
    "direct_email_subject": "{name} sent you a message",
    "direct_email_body": (
        "Hello {first_name},\n\n"
        "{name} wrote to you:\n\n"
        "  {excerpt}\n\n"
        "Open the app to read the rest and reply:\n{link}\n\n"
        "You get one of these at most every half hour per conversation. To "
        "stop them, open the app, go to You, and turn off Chat messages."
    ),
    "message_options": "Message options",
    "member_compose_placeholder": "Message",
    "title": "Messages",
    "subtitle": "Announcements, rooms, and direct conversations.",

    "new_heading": "Start something",
    "new_title": "What is it called",
    "new_title_placeholder": "Worship team",
    "new_kind": "Who can see it",
    "kind_announcement": "Everyone at the church",
    "kind_room": "Only people you invite",
    "create": "Create it",
    "created": "{title} created.",
    "title_required": "It needs a name.",

    "announcement_note": (
        "Everyone at {church} sees this. Only staff can post to it, so a "
        "church-wide message does not turn into a room nobody chose to join."
    ),
    "room_note": "Only the people you add can see this.",

    "empty": "No conversations yet.",
    "empty_hint": "Start an announcement everyone sees, or a room for one team.",
    "members": "{count} people",
    "no_messages": "Nothing said yet.",
    "last_message": "Last message {when}",
    "unread": "{count} unread",

    "post_placeholder": "Write something.",
    "post": "Send",
    # Reporting and blocking
    "report": "Report",
    "report_heading": "Report this message",
    "report_reason": "What is wrong with it (optional)",
    "report_submit": "Send the report",
    "report_reason_label": "Their reason",
    "report_done": (
        "Reported. Church staff will look at it. It stays visible to others "
        "until they decide, so one reader cannot remove anybody's message."
    ),
    "report_again": "You already reported this. Staff have it.",
    "report_own": "That is your own message. You can ask staff to remove it.",

    "block": "Block {name}",
    "block_confirm": (
        "Block {name}? You will stop seeing their messages everywhere in the "
        "app, straight away. They are not told. Staff are, so they can help."
    ),
    "block_done": "Blocked. You will not see messages from {name}.",
    "block_self": "You cannot block yourself.",
    "block_staff_author": "Messages with no person behind them cannot be blocked. Report it instead.",
    "blocked_hidden": "{count} hidden from people you blocked.",

    "blocks_heading": "People you blocked",
    "blocks_none": "You have not blocked anybody.",
    "blocks_hint": "Their messages are hidden from you everywhere in the app.",
    "unblock": "Unblock",
    "unblocked": "Unblocked {name}. You will see their messages again.",

    "filter_refused": (
        "That was not posted. \"{terms}\" is not allowed in chat here. "
        "Change it and send again."
    ),

    # Agreeing to the community standards before chat opens
    "agree_title": "Before you open chat",
    "agree_intro": (
        "Chat is for the people of {church}. Please read these and agree "
        "before you post."
    ),
    "agree_submit": "I agree",
    "agree_done": "Thanks. Chat is open.",
    "agree_full": "Read the full standards",

    # Staff: reports
    "reports_title": "Reported messages",
    "reports_subtitle": "Decide each one. Every decision is recorded.",
    "reports_waiting": "{count} waiting",
    "reports_none": "Nothing waiting. Nobody has reported a message.",
    "reports_link": "Reported messages ({count})",
    "report_from": "Reported by {name}",
    "report_from_block": "{name} blocked the author",
    "report_in": "In {room}",
    "report_by_author": "Written by {name}",
    "report_already_removed": "The message has already been removed.",
    "report_remove": "Remove the message",
    "report_keep": "Keep it",
    "report_removed": "Removed. The report is closed.",
    "report_kept": "Kept. The report is closed.",
    "reports_recent": "Recently decided",
    "report_decided_by": "{status} by {name}",

    "alert_subject": "A message was reported in {room}",
    "alert_body": (
        "{reporter} {action} a message by {author} in {room}.\n\n"
        "{reason}"
        "Open the app to decide what happens to it:\n{link}\n\n"
        "The report stays open until somebody on staff removes the message "
        "or keeps it.\n\n{church}"
    ),
    "alert_action_report": "reported",
    "alert_action_block": "blocked the author of",
    "alert_reason": "Their reason: {reason}\n\n",
    # No reporter name, no author name, no reason. All three are on the
    # reports screen a tap away, and a notification naming two members of a
    # church to each other is a notification that makes things worse.
    "alert_push_title": "A message was reported",
    "alert_push_body": "In {room}. Tap to decide what happens to it.",

    "post_empty": "Say something first.",
    "post_forbidden": "You cannot post here.",
    "posted": "Sent.",

    "member_add": "Add someone",
    "member_added": "{name} added.",
    "member_remove": "Remove",
    "member_removed": "{name} removed.",
    "members_empty": "Nobody added yet.",
    "already_in": "{name} is already in this room.",

    "delete_confirm": "Delete this message? Everyone stops seeing it straight away.",
    "delete_chat": "Delete this chat",
    "delete_chat_confirm": "Delete {title}? Every message in it is cleared and it disappears for everyone. This cannot be undone.",
    "delete_chat_hint": "Archive hides a chat and keeps its messages. Delete clears every message too. Both are recorded in Settings under What happened here.",
    "chat_deleted": "{title} deleted. {count} messages cleared.",
    # Not "everywhere" any more. It never was, once direct messages were
    # taken out of it, and a heading that overclaims on exactly the
    # boundary that matters is the wrong one to leave standing.
    "recent_heading": "Latest in every group chat",
    # The line under the heading on the closed row. The number is the
    # whole reason to open it, so it is what the row says.
    "recent_sub": "{count} in the group chats",
    "recent_hint": (
        "Every group chat and announcement in one list, newest first, so "
        "you can keep an eye on things without opening each room. Direct "
        "messages are not here: a thread between two people is theirs, and "
        "the way one reaches this screen is somebody in it reporting a "
        "message."
    ),
    "recent_empty": "Nobody has posted yet.",
    "announce_limit": "You have posted {count} church-wide announcements today. Try again tomorrow, or ask the church office to share it.",
    "announce_member_note": "This goes to everyone at {church}. Staff can remove anything posted here.",
    "delete": "Delete",
    "deleted": "Message removed.",
    "deleted_placeholder": "This message was removed.",
    "delete_note": (
        "Deleting clears the words and keeps the record. The church can still "
        "see that something was said and removed."
    ),

    "archive": "Archive",
    "archived": "{title} archived.",
    "archived_note": "Archived. Nobody can post here now.",

    "email_it": "Email it too",
    "email_hint": (
        "Also sends this as an email to everyone who has not turned off church "
        "announcements."
    ),
    "emailed": "Queued for {count} people.",
    "email_subject": "{church}: {title}",

    # Sending the church an email. Deliberately plainer wording than the rest
    # of this tab: the point of every line here is that whoever is about to
    # reach three hundred inboxes understands exactly what happens next.
    "send_email": "Send email",
    "email_title": "Email the church",
    "email_subtitle": "One email, to the people you choose.",
    "email_audience": "Who gets it",
    "email_audience_option": "{label} ({count})",
    "email_subject_label": "Subject",
    "email_subject_placeholder": "Sunday starts at 9 this week",
    "email_body_label": "What it says",
    "email_body_placeholder": "Write it the way you would write it in an email.",
    "email_push_label": "Send it as an app notification too",
    "email_push_hint": (
        "The subject becomes the notification and the first line or so becomes "
        "the body. Leave it off for anything long: a notification has about a "
        "hundred characters and will cut off mid-sentence."
    ),
    "email_send": "Send it",
    "email_cancel": "Cancel",
    "email_confirm": (
        "Send this to {count} people? An email cannot be edited or taken back "
        "once it has left."
    ),
    "email_note": (
        "This sends an email and nothing else. It does not appear in the app. "
        "To put something on everyone's screen as well, post it in an "
        "announcement and tick Email it too."
    ),
    "email_counts_note": (
        "The number next to each audience is how many emails will actually go "
        "out. Children, people still waiting to be approved, and anyone who "
        "turned off church announcements are not counted, and a household "
        "sharing one address counts once."
    ),
    "email_needs_both": "It needs a subject and something to say.",
    "email_nobody": "Nobody in that audience has an address we can email.",
    "email_sent": "Sent to {count} people in {audience}.",

    # One person rather than an audience
    "email_mode": "Who it goes to",
    "email_mode_audience": "A group of people",
    "email_mode_person": "One person",
    "email_person": "Which person",
    "email_person_hint": (
        "Everyone on the roster is here, children included: picking somebody "
        "by name is a decision, not a mass send. They still need an address "
        "on file, and anyone who turned off church announcements is still "
        "left alone."
    ),
    "email_person_nobody": (
        "That person has no email address on file, or they have turned off "
        "church announcements."
    ),
    "email_one_sent": "Sent to {name}.",
    "email_confirm_one": (
        "Send this to {name}? An email cannot be edited or taken back once "
        "it has left."
    ),
    "email_already_sent": (
        "That exact email already went out a moment ago, so nothing was sent "
        "again. Change the subject to send a second copy."
    ),

    # Member side
    "member_tab": "Chat",
    "member_heading": "Messages",
    "member_none": "Nothing here yet.",
    "member_none_hint": "Announcements and any rooms you are in show up here.",
    "member_readonly": "Only staff post here.",
    "staff_readonly": "You cannot post in this chat.",
    "member_back": "All messages",
    "direct_start": "Message someone",
    "direct_started": "Talking to {name}.",
    "direct_self": "You cannot start a conversation with yourself.",

    # The sidebar, and starting a one-to-one thread
    "group_chats": "Group chats",
    "direct_messages": "Direct messages",
    "sidebar_note": (
        "Everyone sees the church-wide chat. Rooms are invite only. Staff and "
        "leaders can start a direct message with anyone, and the person they "
        "write to can reply."
    ),
    "member_sidebar_note": (
        "Everyone sees the church-wide chat. Rooms are invite only. If "
        "somebody on staff starts a direct message with you, it shows up "
        "here and you can reply to it."
    ),
    "new_direct": "New direct message",
    "direct_pick": "Who do you want to write to",
    "direct_go": "Start it",
    "direct_none": "No direct messages yet.",
    "direct_none_hint": (
        "Start one with anybody on the roster. They can reply, and nobody "
        "else can read it."
    ),
    "direct_nobody": "Pick somebody to write to.",
    "direct_needs_person": (
        "Your login is not attached to a person in the directory, so there "
        "is nobody for the other side of the conversation to be talking to. "
        "Ask another staff member to link your account from your profile."
    ),
    "direct_note": (
        "Just the two of you. Nobody else at the church can read this, and "
        "it cannot be turned into a room."
    ),
    # Saved messages, on a direct thread. The email wording lives in EMAIL;
    # this is the same idea said for a chat, where there is no subject line
    # and nothing is queued for later.
    "templates_label": "Start from a saved message",
    # The blank option in the picker, which only ever renders when there is
    # at least one saved message. "No saved messages yet" sat there as the
    # selected option next to a list of saved messages.
    "templates_none": "Start blank",
    "templates_use": "Use it",
    "templates_using": "Started from {name}. Edit it, then send it.",
    "templates_clear": "Start blank instead",
    "template_name_label": "Save this as",
    "template_name_placeholder": "First visit follow up",
    "template_name_hint": (
        "Leave it blank to just send it. Give it a name and it joins the "
        "list above, with their first name put back to {first_name} so the "
        "next person is not called by this one's name. Saving under a name "
        "you already use replaces it."
    ),
    "template_saved": "Saved as {name}.",
    "template_remove": "Remove",
    "template_removed": "{name} is off the list.",

    "groups_none": "No group chats yet.",
    "pick_one": "Pick a conversation",
    "pick_one_hint": "Choose one on the left, or start a new direct message.",
}


AUTOMATION = {
    "card_heading": "Running without staff time",
    "card_intro": (
        "These went out on their own this week. None of them was written on a "
        "Monday morning."
    ),
    "card_empty": "Nothing is running automatically yet.",
    "card_empty_hint": (
        "A welcome series starts by itself when somebody first shows up, and "
        "stops the moment anyone actually talks to them."
    ),
    "sent_this_week": "sent automatically in the last 7 days",
    "running_now": "sequences running",
    "stopped_by_contact": "stopped because a person made contact",

    "person_heading": "Automatic follow up",
    "person_none": "Nothing running for this person.",
    "person_running": "Step {step} of {total}, next on {date}",
    # Shown instead of the next date when the church has automatic emails
    # switched off. The row stays, because the person really is part-way
    # through and really will resume, but promising an email on a date
    # nothing is going to send on is worse than saying nothing.
    "person_paused": "Step {step} of {total}, paused while automatic emails are off",
    "person_ended": "{reason}",
    "stop_it": "Stop it",
    "stopped": "Stopped.",

    "why_stopped": (
        "A sequence ends the moment somebody logs a real conversation, or the "
        "person gets where it was pointing. Writing a note does not stop it, "
        "because writing that somebody should be called is not calling them."
    ),
}


SETTINGS = {
    "title": "Settings",
    "subtitle": "Your brand, your data, your app.",

    # Accounts staff create





    "signup_hint": (
        "With this off, staff create accounts. With it on, anyone who reaches "
        "your sign-in page can make one and confirm it by email."
    ),
    "signup_toggle_on": "Let anyone create an account",
    "signup_toggle_off": "Only the church creates accounts",
    "signup_changed_on": "Anyone with your address can now create an account.",
    "signup_changed_off": "Only staff create accounts now.",

    # Accounts staff create
    "accounts_heading": "People who can sign in",
    "accounts_hint": (
        "Create an account and we email them a link to set their own "
        "password. You never type one, so it is never a password two people "
        "know."
    ),
    "accounts_name": "Their name",
    "accounts_email": "Their email",
    "accounts_role": "What they can do",
    "accounts_create": "Create the account",
    "accounts_created": "{name} can sign in. We emailed them a link to set a password.",
    "accounts_exists": "{email} already has an account here.",
    "accounts_name_required": "We need a name and an email address.",
    "accounts_empty": "Nobody has an account yet.",

    "role_member": "Member: their own record only",
    "role_leader": "Leader: the roster, groups, services, kids",
    "role_staff": "Staff: everything, including giving and settings",
    "role_changed": "{name} is now {role}.",
    "role_change": "Change",

    "account_active": "Active",
    "account_off": "Switched off",
    "account_unverified": "Has not confirmed their email",
    "account_never": "Never signed in",
    "account_last_seen": "Last in {when}",
    "account_deactivate": "Switch off",
    "account_reactivate": "Switch back on",
    "account_deactivated": "{name} can no longer sign in.",
    "account_reactivated": "{name} can sign in again.",
    # Whether this account is in the audience when the church sends
    # something. Everything the DOS sends is addressed to a roster record, so
    # an account with no record attached is in no audience and cannot be
    # queued at all. That used to be invisible: the account worked, sign-in
    # worked, notifications were on, and nothing arrived.
    #
    # Each line names the step that failed, because each has a different fix.
    # "Will not get notifications" on its own sends somebody to check their
    # phone, which is the one thing that is fine.
    "audience_reached": "Gets church notifications",
    "audience_no_record": "Not on the roster, so gets nothing the church sends",
    "audience_archived": "Their roster record is archived",
    "audience_unapproved": "Their roster record is waiting for approval",
    "audience_child": "Linked to a child's record, which looks like a mistake",
    "audience_no_email": "Their roster record has no email address",
    "audience_opted_out": "They turned church notifications off themselves",
    "audience_add": "Add to roster",
    "audience_fix": "Open their record",
    "audience_added": "{name} is on the roster and will get what the church sends.",
    "audience_hint": (
        "Anything the church sends goes to people on the roster. An account "
        "that is not on it will not receive announcements, however their "
        "phone is set up."
    ),

    "account_resend": "Send a set-password link",
    "account_temp": "Give them a temporary password",
    "account_temp_hint": (
        "For somebody whose email is dead or who is standing in front of you. "
        "We generate it, you read it out, and they have to change it before "
        "they can do anything. You never choose it, so it never becomes a "
        "password two people know."
    ),
    "account_temp_made": (
        "Temporary password for {name}: {password}. Read it to them now. It "
        "is not shown again and they must change it at sign-in."
    ),
    "account_temp_self": (
        "Use the forgot-password link for your own account rather than "
        "issuing yourself a temporary one."
    ),
    "account_resent": "Sent to {email}.",

    "account_self": "You cannot change your own access.",
    "account_last_staff": (
        "That would leave nobody with staff access, and nobody able to undo "
        "it. Make somebody else staff first."
    ),

    "invite_subject": "Your {church} account",
    "invite_body": (
        "Hello {name},\n\n"
        "{actor} has set up an account for you at {church}.\n\n"
        "Open this link to choose a password and sign in:\n\n"
        "{link}\n\n"
        "The link works once and expires in {minutes} minutes. If it has "
        "expired by the time you open this, ask them to send another.\n\n"
        "{church}"
    ),

    "signup_heading": "Who can create an account",
    "signup_on": "Anyone can create their own account",
    "signup_off": "Only we create accounts",
    "signup_warning": (
        "Turning this on means a stranger who finds the address can read your "
        "church-wide announcements. It does not give anyone access to a "
        "person's record: an account only connects to somebody on your roster "
        "when the email address matches exactly one person and they have "
        "confirmed it from that inbox."
    ),

    # Whether the system writes to people on its own.
    #
    # Worded so that off is a choice rather than a failure. A church that
    # sends its own notes is not missing a feature, and the copy should not
    # make it feel like it is.
    "automations_heading": "Automatic follow-up emails",
    "automations_sub_on": "The welcome series sends on its own",
    "automations_sub_off": "Paused, you write to new people yourself",
    "automations_on": "On",
    "automations_off": "Paused",
    "automations_hint": (
        "A short series that goes out after somebody's first Sunday, and "
        "stops the moment anyone actually talks to them. Turn it off and "
        "nothing sends on its own: new people wait for you to write to them "
        "from their profile."
    ),
    "automations_warning": (
        "Pausing does not cancel anybody. Everybody part-way through stays "
        "where they are, and turning it back on picks each person up where "
        "they stopped rather than starting them again. Nothing that fell due "
        "while it was off is sent late."
    ),
    "automations_toggle_on": "Turn it back on",
    "automations_toggle_off": "Pause it",
    "automations_changed_on": (
        "Automatic follow-up is on. Anybody part-way through a series "
        "carries on from where they stopped."
    ),
    "automations_changed_off": (
        "Paused. Nothing sends on its own now, and nobody has lost their "
        "place."
    ),

    # Kids codes. This copy is doing real work: it is the only place a staff
    # member is told, in the app, what a permanent pickup code costs.
    "kidscode_heading": "Kids check-in codes",
    "kidscode_sub_phone": "The last four digits of a parent's phone number",
    "kidscode_sub_generated": "A code we generate for each family",
    "kidscode_on": "Phone digits",
    "kidscode_off": "Generated",
    "kidscode_hint": (
        "One number a parent already knows, used both to check in and to "
        "collect. Families with no phone number on file keep the code we "
        "generated for them."
    ),
    "kidscode_warning": (
        "What this gives up: the pickup code stops changing every week, so "
        "anyone who has seen a tag or knows the number can collect that child "
        "on a later Sunday. Generated codes are meaningless an hour after the "
        "service. Two families sharing four digits are asked for a last name "
        "before anybody is shown."
    ),
    "kidscode_toggle_on": "Use phone digits",
    "kidscode_toggle_off": "Go back to generated codes",
    "kidscode_changed_on": (
        "Kids codes are now the last four digits of a parent's phone number."
    ),
    "kidscode_changed_off": "Kids codes are generated again.",
    "kidscode_tell": "Tell families their code changed",
    "kidscode_tell_hint": (
        "Emails every adult with an address on file. Nothing goes out until "
        "you press it, so pick your week."
    ),
    "kidscode_told": "{count} families told.",
    "kidscode_told_one": "1 family told.",
    "kidscode_email_subject": "Your kids check-in code at {church}",
    "kidscode_email_body": (
        "Hello {name},\n\n"
        "We have changed how kids check-in works. Your family's code is now "
        "{code}.\n\n"
        "Use it at the kiosk to check your children in, and at the desk to "
        "collect them.\n\n"
        "If more than one family shares those digits we will ask for your "
        "last name as well.\n\n"
        "{church}"
    ),

    # Who hears about a pastoral request.
    "pastoral_heading": "Pastoral requests go to",
    "pastoral_sub": "{count} addresses",
    "pastoral_sub_one": "1 address",
    "pastoral_sub_staff": "Everyone with a staff account",
    "pastoral_on": "Named",
    "pastoral_off": "All staff",
    "pastoral_intro": (
        "When somebody asks for pastoral support, these addresses are told a "
        "request exists and given a link to it. One per line. They do not have "
        "to be staff accounts, so somebody on the care team who does not use "
        "the app can still be told."
    ),
    "pastoral_privacy": (
        "What the person wrote is never in the email. A copy of that sitting "
        "in three inboxes cannot be taken back, so the message stays in the "
        "app behind a sign-in."
    ),
    "pastoral_label": "One address per line",
    "pastoral_empty_hint": (
        "Leave it empty and every active staff account is told instead."
    ),
    "pastoral_save": "Save",
    "pastoral_saved": "Pastoral requests now go to {count} addresses.",
    "pastoral_saved_staff": "Pastoral requests now go to every active staff account.",

    # Check-in tablets.
    "kiosk_heading": "Check-in tablets",
    "kiosk_sub": "{state}",
    "kiosk_state_none": "No tablet account yet",
    "kiosk_state_ready": "{count} tablet set up",
    "kiosk_state_ready_plural": "{count} tablets set up",
    "kiosk_pill": "Kids",
    "kiosk_intro": (
        "A tablet running check-in should not be signed in as a person. A "
        "staff login left on a table in the lobby can read the roster, the "
        "giving records and every conversation. This account can open the "
        "check-in screens and nothing else, and it stays signed in so nobody "
        "has to log in on a Sunday morning."
    ),
    "kiosk_account_name": "{church} check-in tablet",
    "kiosk_create": "Create the tablet account",
    "kiosk_created": "Tablet account created. Make a setup link for each tablet.",
    "kiosk_exists": "There is already a tablet account for this church.",
    "kiosk_none": "Create the tablet account first.",

    "kiosk_link_heading": "Set up a tablet",
    "kiosk_link_hint": (
        "Open this link on the tablet once. It signs that tablet in and then "
        "stops working. Nobody types a password."
    ),
    "kiosk_link_label": "What is this tablet called",
    "kiosk_link_placeholder": "Lobby iPad",
    "kiosk_link_make": "Make a setup link",
    "kiosk_link_made": "Link made. It is shown once, below, and lasts a day.",
    "kiosk_link_copy": "Copy it now. It is not shown again.",
    "kiosk_link_live": "{count} setup link waiting to be used",
    "kiosk_link_live_plural": "{count} setup links waiting to be used",
    "kiosk_link_expires": "Expires {when}",
    "kiosk_link_unnamed": "Unnamed tablet",

    "kiosk_revoke": "Sign every tablet out",
    "kiosk_revoke_confirm": (
        "Sign every check-in tablet out? Each one has to be set up again with "
        "a new link before it can check anybody in."
    ),
    "kiosk_revoked": "Every tablet is signed out and unused links are dead.",

    "kiosk_label_heading": "What the tags print on",
    # Says "roll, not printer" out loud, because the list reads as a list of
    # printers to anybody who has not bought DK rolls before, and a church
    # that cannot find its own model concludes the printer is unsupported.
    "kiosk_label_hint": (
        "Pick the roll loaded in the printer, not the printer itself. The "
        "code is printed on the box the roll came in, and it starts with DK. "
        "Every Brother QL takes these, including the QL-800, QL-810W and "
        "QL-820NWB. Getting this wrong is why a tag comes out blank or across "
        "several labels."
    ),
    "kiosk_label_save": "Save",
    "kiosk_label_saved": "Tags will print on {label}.",

    # Moving the tag. Named for the symptom, because that is what somebody
    # searching this page has in their hand: a label with half a name on it.
    "kiosk_nudge_heading": "Names printing off the edge",
    "kiosk_nudge_hint": (
        "Brother printers do not always print in the middle of the label, so "
        "a tag can come out shifted with letters missing off one side. Print "
        "the test label below, hold it up, and read the number sitting at the "
        "paper edge on each side. If the left edge shows 20 and the right "
        "shows 26, the tag is 3mm too far left: put 3 in the first box. "
        "Negative moves it left, and up is positive in the second."
    ),
    "kiosk_nudge_test": "Print the test label",
    "kiosk_nudge_x": "Right, mm",
    "kiosk_nudge_y": "Up, mm",
    "kiosk_nudge_save": "Save",
    "kiosk_nudge_saved": "Tags will print {x}mm right and {y}mm up from centre.",
    "kiosk_nudge_cleared": "Tags will print centred on the label.",

    # App notifications. Separate from email because the failures are
    # different and so are the fixes.
    "push_heading": "App notifications",
    "push_sub": "{devices} devices, {people} people",
    "push_sub_none": "Nobody has turned these on yet",
    "push_on": "On",
    "push_off": "Off",
    "push_problem": "Needs a look",
    "push_intro": (
        "A notification on somebody's phone or desktop, alongside the email. "
        "Two things have to be true: the keys have to be set on the server, "
        "and a person has to have turned them on from their own device."
    ),
    "push_state_off": (
        "Turned off on the server. Nothing is being sent, and nobody sees an "
        "error. Set VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY in the Render "
        "dashboard, then set PUSH_TRANSPORT to webpush."
    ),
    "push_state_no_keys": (
        "The transport is set but its key is missing, so nothing can send. "
        "For OneSignal, set ONESIGNAL_APP_ID and ONESIGNAL_API_KEY in the "
        "Render dashboard. For web push, VAPID_PUBLIC_KEY and "
        "VAPID_PRIVATE_KEY."
    ),
    "push_state_nobody_on": (
        "Set up correctly, and nobody has turned notifications on yet. "
        "People are asked the first time they open the app and can turn them "
        "on later from the You tab."
    ),
    "push_state_all_failing": (
        "Every registered device is failing. That usually means the keys "
        "changed after people subscribed, which invalidates every "
        "subscription. People need to turn notifications on again."
    ),
    "push_devices": "devices registered",
    "push_people": "people",
    "push_failing": "failing",
    "push_last_success": "Last delivered {when}.",
    "push_never": "Nothing has been delivered yet.",

    # Who can actually be reached. Counted over app accounts rather than the
    # whole roster: most of a roster has never signed in, and "12 of 400"
    # makes a working setup look broken.
    # Connect card alerts, beside the pastoral ones in Settings.
    "guests_heading": "Connect card alerts",
    "guests_sub": "{count} addresses",
    "guests_sub_one": "1 address",
    "guests_sub_staff": "Every active staff account",
    "guests_on": "Named",
    "guests_off": "All staff",
    "guests_intro": (
        "Who is told when a guest fills in a connect card. Leave the box "
        "empty and every active staff account is told, on email and on their "
        "phone if they have notifications on."
    ),
    "guests_privacy": (
        "The alert never carries what the guest wrote. It says a card came "
        "in and links to it, so their words stay in the app."
    ),
    "guests_label": "One address per line",
    "guests_empty_hint": "Empty means every active staff account.",
    "guests_save": "Save",
    "guests_saved": "Saved. New connect cards will go to these addresses.",

    "guests_account_heading": "Requests for an app account",
    "guests_account_intro": (
        "A guest can tick a box asking to be set up with a login. Creating "
        "one is platform administration rather than something church staff "
        "normally do, so it goes to whoever set this church up unless you "
        "name somebody else."
    ),
    "guests_account_label": "Send account requests to",
    "guests_account_hint": "Empty sends them to {fallback}.",

    "push_queue_heading": "Is anything sending",
    "push_queue_clear": (
        "Nothing waiting. Notifications normally leave within a few seconds "
        "of whatever caused them."
    ),
    "push_queue_busy": "{count} waiting to go out. This clears in seconds.",
    "push_queue_stuck": (
        "{count} notifications have been waiting {minutes} minutes. Nothing "
        "is sending them. The background worker on Render is the thing to "
        "check: open its Logs and look for whether it is running. Email is "
        "unaffected and so is everything else in the app."
    ),

    "push_reach_heading": "Who can be reached",
    "push_reach_hint": (
        "Counted over people with an account, not the whole roster. iPhone "
        "asks each person once and only they can answer, so there is no way "
        "to turn notifications on for somebody else."
    ),
    "push_reach_granted": "have them on",
    "push_reach_denied": "said no",
    "push_reach_unasked": "have not been asked yet",
    "push_reach_accounts": "accounts in total",
    "push_reach_nudge": (
        "The way to move the last number is to get people into the app. A "
        "church-wide email from the Messages tab is the one channel that "
        "reaches everybody regardless of notifications."
    ),

    # The list of what is supposed to send. This row exists because the only
    # symptom available was "some come through but not all": a notification
    # that does not arrive looks exactly like one nobody sent, and no screen
    # said which was which.
    "sends_heading": "What sends a notification",
    "sends_sub": "{count} things this app tells people about",
    "sends_pill": "{count} send notifications",
    "sends_intro": (
        "Every message this app sends on its own, who hears about it, and "
        "whether it arrives as an email, a notification, or both. If "
        "something on this list is not reaching you, say which row and "
        "whether the email or the notification is the half that is missing."
    ),
    "sends_hint": (
        "Members choose which of these they want under their own settings, "
        "except the ones about accounts, kids check-in, pastoral requests, "
        "connect cards and chat reports. Those always send."
    ),

    "brand_heading": "Your brand",
    "church_name": "Church name",
    "app_name": "App name in the store",
    "custom_domain": "Web address your people use",
    "custom_domain_hint": (
        "The hostname you pointed at this app, without https or a trailing "
        "slash. Until this matches, that address shows a page saying no "
        "church is set up here."
    ),
    "custom_domain_bad": "{value} is not a hostname. It should look like app.yourchurch.org.",
    "custom_domain_taken": "{value} already points at another church. One address, one church.",
    "custom_domain_set": "{value} now opens this church.",
    "app_domain": "Name in the app store listing",
    "timezone": "Timezone",
    "timezone_hint": (
        "Meeting and service times are read in this zone. A wrong value here "
        "produces no error at all, so it is worth checking."
    ),
    "accent": "Primary colour",
    "accent_placeholder": "#485B38",
    "accent_hint": (
        "Every screen updates instantly, including the member app. Any hex "
        "works as long as white text stays readable on it."
    ),
    "save_brand": "Save",
    "brand_saved": "Saved. Every screen is already using it.",
    "accent_rejected": "{reason}",
    "timezone_rejected": "{value} is not a timezone. Try America/Chicago.",

    "audit_heading": "What happened here",
    "audit_intro": (
        "Sign-ins, access changes, provider keys, matched gifts, deleted "
        "messages, and every child collected. Append only: nothing on this "
        "screen can be edited or removed, including by us."
    ),
    "audit_empty": "Nothing recorded yet.",
    "audit_all": "Everything",
    "audit_filter": "Show",
    "audit_by": "by {name}",
    "audit_system": "by the system",
    "audit_count": "{count} in the last 30 days",
    "audit_retention": "Entries are kept for {days} days.",

    # Giving shortcut
    "giving_heading": "Giving",
    "giving_linked": (
        "The Giving tab in the sidebar opens {url} in a new tab. Change that "
        "link, match gifts to people, and see who stopped giving from the "
        "giving setup page."
    ),
    "giving_unlinked": (
        "Add your giving platform's sign-in link and the Giving tab will open "
        "it directly."
    ),
    "giving_setup": "Giving setup and reports",

    # CCLI
    "ccli_heading": "CCLI license",
    "ccli_hint": (
        "Your Church Copyright License number. It shows on the songs page and "
        "on every service plan so whoever builds the slides has it for the "
        "lyric footer. Find it in your CCLI profile under Licenses."
    ),
    "ccli_label": "License number",
    "ccli_save": "Save the number",
    "ccli_saved": "CCLI license number saved.",
    "ccli_cleared": "CCLI license number removed.",
    "ccli_bad": "A CCLI license number is 4 to 10 digits.",
    "ccli_songs": "Songs and SongSelect import",

    # Member announcements
    "announce_heading": "Who can post church-wide announcements",
    "announce_on": "Staff, leaders, and members",
    "announce_off": "Staff only",
    "announce_hint": (
        "With this on, approved members can post to church-wide announcement "
        "chats, up to 5 a day each. The word filter applies, anyone can "
        "report a post, and staff can delete anything from Messages. Only "
        "staff can email an announcement."
    ),
    "announce_toggle_on": "Let members post announcements",
    "announce_toggle_off": "Only staff post announcements",
    "announce_changed_on": "Members can now post church-wide announcements.",
    "announce_changed_off": "Only staff can post announcements now.",

    # Email delivery
    "email_heading": "Email delivery",
    "email_intro": (
        "Whether confirmation links, password resets, and church email are "
        "actually leaving. Check here first when somebody says they never got "
        "the link."
    ),
    "email_ok": "Working",
    "email_problem": "Needs attention",
    "email_off": "Not sending real email",
    "email_sent": "Sent",
    "email_waiting": "Waiting",
    "email_failed": "Gave up",
    "email_last_sent": "Last email left {when}.",
    "email_never_sent": "No email has left this church yet.",
    "email_from": "Sent from {address}",
    "email_off_body": (
        "This server is set to write email to its log instead of sending it. "
        "Nobody receives anything. Set MAIL_TRANSPORT to resend on the web "
        "service and the outbox job in Render."
    ),
    "email_no_key": (
        "There is no Resend API key on this server. Add RESEND_API_KEY to the "
        "web service and to the outbox job in Render, both of them."
    ),
    "email_stale": (
        "The oldest email has been waiting {minutes} minutes. The sending job "
        "runs every 5, so it is not running or not finishing. In Render, open "
        "journey-dos-outbox and read its latest log."
    ),
    "email_problems_heading": "Recent problems",
    "email_attempts": "{count} tries",
    "email_test_button": "Send a test email to me",
    "email_test_hint": "Goes to {email} immediately and shows you exactly what the provider said.",
    "email_test_subject": "Test email from {church}",
    # The test email is also the formatting preview, which is why it now uses
    # one of each. A sample on a settings screen shows how this application
    # renders; the only thing that shows how somebody's own mail client
    # renders is an email in their own inbox, and this button already sends
    # one. Two purposes, one email, and nobody has to remember to look.
    "email_test_body": (
        "Hello {name},\n\n"
        "This is a test from the email settings at {church}. If you are "
        "reading it, confirmation links and password resets are reaching "
        "people.\n\n"
        "# Formatting looks like this\n\n"
        "Anything staff write in an email can be formatted. These are the "
        "**six** things you can use:\n\n"
        "- A bulleted list\n"
        "- For things in no particular order\n\n"
        "1. A numbered list\n"
        "2. For steps that happen in order\n\n"
        "-- A dashed list\n"
        "-- For a list that should not look like instructions\n\n"
        "> A quote, which churches mostly use for scripture.\n\n"
        "And **bold** or *italic* anywhere in a sentence.\n\n"
        "If any of that arrived as plain characters rather than as "
        "formatting, your mail app is showing the plain text version, which "
        "is normal and still readable.\n\n"
        "{church}"
    ),
    # The formatting guide on the email settings row.
    "format_heading": "Formatting an email",
    "format_intro": (
        "Anywhere staff write an email, these turn into formatting. The "
        "buttons above the box type them for you."
    ),
    "format_outro": (
        "Every email carries both versions. A mail app that cannot show "
        "formatting falls back to the plain text, which is exactly what it "
        "has always sent."
    ),
    # Typed rather than clicked, because the markers are what actually gets
    # stored, and because the toolbar is a cramped row on a phone.
    # The notification service diagnostic. Every one of these says what was
    # found and what to do about it, because the person reading it is reading
    # it at the end of a week of notifications not arriving and a status word
    # on its own has already failed them three times.
    "service_title": "What the notification service has",
    "service_intro": (
        "Asked of the notification service directly, not of this phone. "
        "This is read-only and changes nothing."
    ),
    "service_apple_heading": "Sending to iPhones",
    "service_apple_no_credential": (
        "The service holds no Apple credential for this app, so it cannot "
        "deliver to any iPhone. Every send is accepted and then dropped, "
        "which is why the app and the test both look fine. Upload an Apple "
        "push key in the service dashboard under the app's iOS settings. "
        "This is almost certainly the whole problem."
    ),
    "service_apple_sandbox": (
        "The service holds an Apple credential but is pointed at Apple's "
        "sandbox, and this app registers live tokens. Nothing will arrive "
        "until that is switched to production, or until the app is run from "
        "a development build."
    ),
    "service_apple_ready": (
        "The service holds an Apple credential and is pointed at Apple's "
        "live environment. If iPhones are still silent, the cause is on this "
        "account rather than in the setup."
    ),
    "service_apple_unknown": (
        "The service did not say whether it holds an Apple credential. "
        "Nothing can be concluded from that either way."
    ),
    "service_person_heading": "This account",
    "service_person_not_found": (
        "The service has never heard of this account. Nothing this phone did "
        "has reached it, so there is nothing for it to deliver to. Open the "
        "app on the phone, allow notifications when asked, then check here "
        "again."
    ),
    "service_person_no_push": (
        "The service knows this account but has no phone or browser attached "
        "to it. Same thing to do: open the app, allow notifications, check "
        "again."
    ),
    "service_person_no_apple": (
        "The service has a device for this account but no iPhone among them. "
        "If the app is installed on an iPhone, that phone never finished "
        "registering."
    ),
    "service_person_apple_no_token": (
        "The service has an iPhone for this account with no delivery token "
        "on it, which means registration started and never completed. That "
        "usually means the app was built without the push capability turned "
        "on."
    ),
    "service_person_apple_off": (
        "The service has an iPhone for this account and is holding it as "
        "unsubscribed, so it will not be sent to. Check that notifications "
        "are on for the app in the phone's own Settings."
    ),
    "service_person_ready": (
        "The service has an iPhone for this account, with a delivery token, "
        "marked as able to receive. Nothing on this account is blocking "
        "delivery."
    ),
    "service_person_unknown": (
        "The service answered about this account in a way this page did not "
        "recognise. The rows below are what it said."
    ),
    "service_devices_heading": "What it has attached",
    "service_none": "Nothing.",
    "service_col_kind": "Kind",
    "service_col_state": "Can receive",
    "service_col_token": "Token",
    "service_col_device": "Device",
    "service_col_detail": "Service detail",
    "service_yes": "Yes",
    "service_no": "No",
    "service_no_token": "None",
    "service_token_is": "ends {tail}",
    "service_bundle": "App bundle id: {value}",
    "service_env": "Apple environment: {value}",
    "service_messageable": "Devices the service can message across this app: {count}",
    "service_not_configured": (
        "This server has no notification service credentials, so there was "
        "nothing to ask."
    ),
    "service_errors_heading": "What could not be read",
    "format_sample": (
        "# A heading\n\n"
        "Plain writing, with **bold** and *italic*.\n\n"
        "- A bulleted list\n"
        "- One line each\n\n"
        "1. A numbered list\n"
        "2. For steps in order\n\n"
        "-- A dashed list\n"
        "-- For everything else\n\n"
        "> A quote, usually scripture."
    ),
    "email_test_sent": "Sent. Check {email}, including spam. If it is not there in two minutes, the address is being filtered on the receiving end.",
    "email_test_console": "Written to the server log, not sent. This server is not set up to send real email.",
    "email_test_failed": "Not sent. The provider said: {error}",
    "email_test_not_queued": "Could not send a test: {reason}",
    "email_why_blocked_client": (
        "Resend's firewall turned the request away before it reached your "
        "account. This was a bug in how the app identified itself, fixed in "
        "the September 19 update. Once that is deployed, use Retry below to "
        "send what was stuck."
    ),
    "email_retry_button": "Retry the ones that failed",
    "email_retry_hint": "Sends failed email from the last 3 days again, now. Confirmation links stay valid for 3 days.",
    "email_retry_done": "Retried {total}: {sent} sent, {failed} still failing.",
    "email_retry_none": "Nothing from the last 3 days needs retrying.",
    "email_why_domain_unverified": (
        "Your sending domain is not verified with Resend. In Resend, open "
        "Domains, add thejourneychurchsemo.com, and add the DNS records it "
        "shows at your domain registrar. Nothing sends until it says Verified."
    ),
    "email_why_test_mode": (
        "Resend is still in test mode, which only delivers to the account "
        "owner's own address. Verifying your domain in Resend ends test mode."
    ),
    "email_why_bad_key": (
        "Resend does not recognise the API key. Create a new sending key in "
        "Resend and paste it into RESEND_API_KEY on both Render services."
    ),
    "email_why_restricted_key": (
        "The API key is not allowed to send. Create one with Sending access "
        "in Resend and replace RESEND_API_KEY on both Render services."
    ),
    "email_why_bad_from": (
        "The From address is not one Resend accepts. It must be on your "
        "verified domain, like no-reply@thejourneychurchsemo.com."
    ),
    "email_why_rate_limited": "Resend is limiting how fast we send. These retry on their own.",
    "email_why_network": "The server could not reach Resend. These retry on their own.",

    "support_heading": "Getting help",
    "support_body": (
        "Email isaac@betweensundaysconsulting.com and a person will answer. "
        "There is no ticket queue and no chatbot."
    ),
    "support_what_to_include": (
        "It helps to say what you were doing and roughly when. The screen "
        "above gives us the rest."
    ),
    "support_status": "Everything on this page is running.",

    # ---- The rows on this screen -------------------------------------
    # Every setting is a closed row until it is opened, the way the You tab
    # works for members. The line under each name is what staff read to
    # decide whether they need to open it at all.
    "rows_hint": "Open a setting to change it. Everything is saved where you change it.",
    "brand_pill": "White label",
    "brand_sub": "{name} \u00b7 {timezone}",
    "accounts_sub_one": "1 person can sign in",
    "accounts_sub": "{count} people can sign in",
    "accounts_sub_none": "Nobody has an account yet",
    "signup_sub_on": "Anyone with your address can create their own login",
    "signup_sub_off": "Only the church creates accounts",
    "giving_sub_on": "Connected",
    "giving_sub_off": "Not connected yet",
    "ccli_sub": "License {number}",
    "ccli_sub_none": "No license number saved",
    "announce_sub_on": "Members can post to the whole church",
    "announce_sub_off": "Staff post announcements",
    "email_sub": "{sent} sent \u00b7 {queued} waiting \u00b7 {failed} failed",
    "audit_sub": "Who changed what, and when",
    "support_sub": "Email a person. No ticket queue.",
}


# The Android app row in Settings.
#
# Written for somebody standing in the Play Console with two tabs open, not
# for somebody who knows what a Digital Asset Link is. The wording names the
# exact screen the fingerprint comes from, because that is the one step
# people get wrong, and the failure it causes looks like nothing at all.
ANDROID = {
    "heading": "Android app",
    "sub_on": "Verified for {package}",
    "sub_off": "Not set up",
    "pill_on": "Linked",
    "pill_off": "Off",
    "hint": (
        "Fill these in after the app is uploaded to Google Play. Until both "
        "are set, the app still opens but shows a browser address bar across "
        "the top."
    ),
    "package_label": "Package name",
    "package_hint": "For example com.thejourneychurchsemo.app",
    "fingerprints_label": "SHA-256 certificate fingerprints",
    "fingerprints_hint": (
        "In the Play Console: Test and release, then Setup, then App "
        "integrity, then App signing. Paste the SHA-256 certificate "
        "fingerprint from the app signing key, and the one from the upload "
        "key underneath it. One per line."
    ),
    "save": "Save app settings",
    "saved": "Saved. The app can now open this site without an address bar.",
    "incomplete": (
        "Saved, but the app is not linked yet: it needs both a package name "
        "and at least one fingerprint."
    ),
    "bad_fingerprint": (
        "“{value}” is not a SHA-256 fingerprint, so it was not "
        "saved. A fingerprint is 32 pairs of hex digits."
    ),
    "check_link": "Check what Android sees",
}


PWA = {
    "description": (
        "{church} in your pocket: what is next for you, what you are reading, "
        "your groups, and your kids check-in code."
    ),
    "shortcut_read": "Reading",
    "shortcut_you": "Your details",

    "offline_title": "You are offline",
    "offline_body": (
        "This page needs a connection. Anything you have already opened is "
        "still here."
    ),
    "offline_hint": "It will load as soon as you are back on a signal.",

    "install_prompt": "Add {church} to your home screen",
    "install_action": "Add it",
    "install_dismiss": "Not now",
    "install_ios": (
        "In Safari, tap the share button and then Add to Home Screen."
    ),
}


PRIVACY = {
    "title": "Privacy",
    "updated": "Last updated {date}",
    "intro": (
        "{church} uses this app to keep track of its own people. Between "
        "Sundays Consulting builds and runs it for them. This page says "
        "exactly what is stored, why, and how to get rid of it."
    ),

    "collect_heading": "What is stored",
    "collect": (
        {
            "name": "Your name and contact details",
            "why": "So the church can reach you and know who you are.",
        },
        {
            "name": "Where you are in the church's own steps",
            "why": (
                "Visitor, member, volunteer and so on, plus notes staff write "
                "about conversations they have had with you."
            ),
        },
        {
            "name": "Your household, and your children if you check them in",
            "why": (
                "A child's name and the times they were checked in and "
                "collected, and who collected them. This is a safety record "
                "and the church keeps it."
            ),
        },
        {
            "name": "Giving, if your church connects its giving platform",
            "why": (
                "Amounts and dates are copied here read only. Card numbers "
                "are never seen by this app at any point."
            ),
        },
        {
            "name": "What you read, join, and serve on",
            "why": "Reading progress, group RSVPs, and serving answers.",
        },
        {
            "name": "Messages you send in the app",
            "why": (
                "Announcements, rooms, and direct conversations, plus any "
                "report you file and anybody you block, so staff can act on "
                "them. A report never copies the words of the message."
            ),
        },
        {
            "name": "Sign-in records",
            "why": (
                "When you signed in, and when somebody changed access or "
                "collected a child. Kept for 400 days."
            ),
        },
    ),

    "not_heading": "What is never stored",
    "not_collected": (
        "Card or bank numbers. Giving happens on your church's own giving "
        "platform and this app only ever links to it.",
        "Your location. Nothing here tracks where you are.",
        "Your contacts, photos, microphone, or anything else on your device.",
        "Advertising identifiers. Nothing here is sold, shared with "
        "advertisers, or used to target you.",
    ),

    "share_heading": "Who it is shared with",
    "share": (
        "Nobody, beyond the services needed to run the app: Resend sends the "
        "email, Render hosts it, and your church's own giving platform is "
        "linked to rather than replaced. Your data is never sold and is never "
        "shared with another church."
    ),

    "rights_heading": "Getting rid of it",
    "rights": (
        "You can delete your account yourself, in the app, on the You screen. "
        "That removes your login immediately. Your record at the church "
        "belongs to the church, in the same way a paper roll would, so ask "
        "the office if you want that removed too."
    ),
    "children_heading": "Children",
    "children": (
        "Children do not have accounts. A child's name and check-in times are "
        "entered by a parent at a kiosk or by staff, and exist so the church "
        "knows who was in a room and who took them home."
    ),

    "contact_heading": "Questions",
    "contact": (
        "Ask {church} first, since it is their data. For anything about how "
        "the software itself works, email isaac@betweensundaysconsulting.com."
    ),
}


# The public support page. Required by the app stores, and the only page a
# member can reach when the thing they need help with is signing in.
#
# Written for the person who is stuck, not for a reviewer. Every answer is
# something they can act on without emailing anybody, because most of them do
# not need a human and the ones who do should not be queued behind those who
# do not.
SUPPORT = {
    "title": "Help",
    "subtitle": "The short answers first, then a person.",

    "answers_heading": "The usual questions",
    "answers": (
        {
            "q": "I cannot sign in",
            "a": (
                "Use the forgotten password link on the sign-in screen. It "
                "emails you a link that works once and lasts an hour. If the "
                "email never arrives, the address on your account is probably "
                "not the one you are checking, and {church} can fix that."
            ),
        },
        {
            "q": "I do not have an account",
            "a": (
                "{church} sets accounts up. Ask the office and they will send "
                "you a link to choose your own password."
            ),
        },
        {
            "q": "I want fewer emails",
            "a": (
                "Every email has an unsubscribe link at the bottom. You can "
                "also choose which kinds you get on the You screen in the app. "
                "Anything about your own account still reaches you, because "
                "that is not news, it is your account."
            ),
        },
        {
            "q": "I want to delete my account",
            "a": (
                "You screen, then Delete your account. It removes your login "
                "straight away. Your record at {church} belongs to the church, "
                "in the same way a paper roll would, so ask the office if you "
                "want that removed too."
            ),
        },
        {
            "q": "Where is my kids check-in code",
            "a": (
                "On the You screen, in large type. It is your household's "
                "code, so it is the same for everybody in your family."
            ),
        },
        {
            "q": "Someone is being unkind in chat",
            "a": (
                "Tap Report under the message and church staff are told "
                "straight away. Tap Block and you stop seeing that person's "
                "messages immediately, without waiting for anybody. You can "
                "undo a block on the You screen."
            ),
        },
        {
            "q": "Giving is not working",
            "a": (
                "Giving happens on {church}'s own giving platform. This app "
                "links to it and never handles the payment, so anything to do "
                "with a card or a receipt is with them."
            ),
        },
    ),

    "contact_heading": "Still stuck",
    "contact_church": (
        "Ask {church} first. They hold your record and can change anything "
        "about it."
    ),
    "contact_us": (
        "If the app itself is broken, email isaac@betweensundaysconsulting.com "
        "and a person will answer. There is no ticket queue and no chatbot."
    ),
    "contact_detail": (
        "It helps to say what you were doing and roughly when. We can find the "
        "rest."
    ),

    "privacy_link": "What is stored about you",
    "community_link": "Community standards",
    "sign_in_link": "Back to sign in",
}


# The community standards. Public, because Apple's reviewer needs to read
# them, and because a person deciding whether to join should be able to see
# the rules before they agree to them.
#
# Short on purpose. Standards nobody reads protect nobody, and every line here
# is one staff will actually enforce.
COMMUNITY = {
    "title": "Community standards",
    "subtitle": "For chat at {church}.",
    "intro": (
        "Chat is where the people of {church} talk to each other. These are "
        "the rules for it. There is no tolerance for content or behaviour "
        "that breaks them."
    ),
    "rules": (
        (
            "Be kind",
            "No insults, harassment, threats, or bullying, including in jest.",
        ),
        (
            "Keep it clean",
            "No sexual content, graphic violence, hate speech, or language "
            "you would not use in the lobby on a Sunday.",
        ),
        (
            "Protect each other",
            "Never share somebody else's private details, and nothing about "
            "children beyond what their own parent posts.",
        ),
        (
            "No selling",
            "No advertising, spam, fundraising for outside causes, or links "
            "posted to get clicks.",
        ),
        (
            "Be yourself",
            "Post as you. Do not pretend to be somebody else.",
        ),
    ),
    "enforcement_heading": "What happens if they are broken",
    "enforcement": (
        "Anybody can report a message or block the person who wrote it, from "
        "the message itself. A block works immediately. Church staff read "
        "every report, normally within a day, and can remove messages and "
        "remove somebody from chat or the app entirely."
    ),
    "contact": (
        "If something needs attention faster than that, contact {church} "
        "directly."
    ),
    "support_link": "Help",
    "privacy_link": "Privacy",
}

ERRORS = {
    # Shown when the host resolves to no church at all. Distinct from a 500 on
    # purpose: this is a configuration answer, not a crash, and telling an
    # operator "something broke on our end" sends them to read tracebacks that
    # do not exist.
    "unconfigured_title": "No church is set up at this address",
    "unconfigured_body": (
        "The application is running and the database is reachable. No church "
        "is mapped to this hostname yet, so there is nothing to show."
    ),
    "unconfigured_fix": (
        "If you are setting this up: open a shell on this service and run "
        "flask routing-check to see what resolves, then "
        "flask set-domain --church <slug> --domain <this hostname>."
    ),
    "404_title": "Nothing at this address",
    "404_body": (
        "No church is configured for this address, or the page has moved. "
        "Check the address, or go back to the dashboard."
    ),
    "500_title": "Something broke on our end",
    "500_body": (
        "The page could not be loaded. Nothing you were working on was lost. "
        "Try again in a moment, and if it keeps happening, email "
        "isaac@betweensundaysconsulting.com."
    ),
}


# The connect card, written for somebody standing in a lobby holding a phone,
# who has never used this app and may never use it again. Short labels, no
# church vocabulary, and a reason given for every field that is not obvious.
WELCOME = {
    "title": "Welcome",
    "heading": "Nice to meet you",
    "intro": (
        "Fill this in and someone from {church} will say hello. It takes "
        "about thirty seconds."
    ),

    "first_name": "First name",
    "last_name": "Last name",
    "email": "Email",
    "phone": "Phone",
    "contact_hint": "Either one is fine. We need one way to reach you.",

    "heard_label": "How did you hear about us?",
    "heard_blank": "Choose one",

    "note_label": "Anything you would like us to know?",
    "note_hint": "A question, something to pray about, or nothing at all.",

    "wants_contact": "I would like someone to reach out to me",
    "wants_account": "Set me up with an account for the church app",
    "wants_account_hint": (
        "You will get an email with a link to choose your own password. "
        "Nothing to install first."
    ),

    "submit": "Send it",

    "needs_name": "We need a first name so we know who to say hello to.",
    "needs_contact": (
        "We need either an email or a phone number, otherwise there is no "
        "way for anyone to get back to you."
    ),
    "too_fast": "That one is already on its way. Give it a moment.",

    "sent_heading": "Thank you",
    "sent_body": (
        "We have it. Someone from {church} will be in touch soon, and we are "
        "glad you came."
    ),
    "sent_again": "Fill in another card",

    "privacy_link": "What we do with this",
}


# Requesting a login. Written for somebody on the sign-in page who has just
# worked out they do not have an account, and who has no idea how this church
# hands them out.
ACCOUNT = {
    "title": "Request an account",
    "heading": "Request an account",
    "intro": (
        "Accounts at {church} are set up by a person, not automatically. "
        "Tell us who you are and someone will send you a link to choose your "
        "own password."
    ),

    "first_name": "First name",
    "last_name": "Last name",
    "email": "Email",
    "email_hint": "This becomes your sign-in, so use one you check.",
    "phone": "Phone",

    "address_label": "Home address",
    "address_hint": "Optional. It saves the office asking later.",

    "spouse_heading": "Your spouse",
    "spouse_hint": (
        "Only if you have one. Their own email means they get their own "
        "sign-in rather than sharing yours, and a phone number is what "
        "kids check-in looks your family up by."
    ),
    "spouse_name": "Their name",
    "spouse_email": "Their email",
    "spouse_phone": "Their phone",

    "household_label": "Who else is in your household?",
    "household_hint": (
        "Children with their ages, and anybody else living with you. "
        "Written however you like. This is what gets your family set up for "
        "kids check-in."
    ),

    # Said plainly rather than left for somebody to assume. This form carries
    # a home address and children's names, and the person filling it in
    # should know where that goes before they type it.
    "privacy": (
        "This goes to the team that looks after {church}'s app, so they can "
        "set you up. It is not posted anywhere and nobody else sees it."
    ),

    "submit": "Send the request",

    "needs_name": "We need a first name so we know who is asking.",
    "needs_email": (
        "We need an email address that works, because it becomes your "
        "sign-in and it is how we send you the link."
    ),
    "already_asked": (
        "We already have a request from this address and it is still being "
        "dealt with. Somebody will be in touch."
    ),
    "too_fast": "That one is already on its way. Give it a moment.",

    "sent_heading": "Thank you",
    "sent_body": (
        "Your request is in. Somebody from {church} will set you up and "
        "email you a link to choose a password. If you have not heard in a "
        "few days, get in touch through the help page."
    ),
    "sent_signin": "Back to sign in",

    "privacy_link": "What is stored about you",
}


# ---------------------------------------------------------------------------
# The text message opt-in page
#
# Every string here is a representation to a carrier, not just to a reader.
# Twilio rejected Journey's registration on 2026-12-09 for two reasons, and
# both are answered by particular lines below rather than by the page
# existing:
#
#   "The URL submitted as the opt-in example leads directly to the Privacy
#    Policy rather than the actual opt-in interface."
#       -> this is a form with a visible phone field, at its own URL.
#
#   "Simply collecting a phone number ... or bundling consent with Terms of
#    Service or a Privacy Policy does not meet carrier requirements."
#       -> `consent_label` is about text messages and nothing else, the box
#          ships unchecked, and the form submits without it.
#
# The six disclosures under `consent_label` are each required. Removing any
# one of them fails review:
#
#   1. who is sending            -> the church's name, in the label
#   2. what kind of messages     -> "marketing and informational"
#   3. frequency                 -> `disclosure_frequency`
#   4. cost                      -> `disclosure_rates`
#   5. how to stop and get help  -> `disclosure_stop`
#   6. that it is optional       -> `disclosure_optional`
#
# "Message and data rates may apply" drops the word "Standard", which
# Twilio permits only for a sender that messages US numbers only. Journey
# does. A church that ever sends outside the US has to put it back.
#
# The wording of `consent_label` and the four `disclosure_*` lines matches
# Journey's published privacy policy, because a reviewer reads both and a
# disagreement between them is a rejection.
#
# `app.models.sms_consent.DISCLOSURE_VERSION` is bumped whenever anything
# below changes what somebody is agreeing to, and every consent row stores
# the version and the full text it was shown.
# ---------------------------------------------------------------------------

SMS_OPTIN = {
    "title": "Text updates from {church}",
    # Neutral on purpose. This line used to list the blended programme,
    # which at the top of a page whose whole point is two separate choices
    # reads as one programme described twice. The two fieldsets below say
    # what each one is; this line only says there are two.
    "subtitle": (
        "Two kinds of text message, and you choose each one separately."
    ),

    "name_heading": "Your name",
    "first_name": "First name",
    "last_name": "Last name",

    "email_label": "Email address",
    "email_hint": "So {church} can reach you even without texts.",

    "phone_label": "Mobile number",
    "phone_hint": "A US mobile number. Texts cannot reach a landline.",

    # Two consents, not one.
    #
    # Twilio denied the toll free number on 2026-12-10 for "a single consent
    # mechanism to cover multiple messaging use cases". These two labels are
    # the fix, and the rule that governs them is simple: neither may mention
    # the other's message type. The promotional label must not say
    # "reminders" and the informational label must not say "invitations",
    # because a reviewer reads each label on its own and a label describing
    # both is the bundling that was refused.
    #
    # Each gets its own one-line "what this is", so somebody ticking one box
    # knows what they will actually receive. The four shared disclosures
    # below apply to both and are shown once, which is allowed: they are
    # terms of delivery, not the consent itself.
    "consent_heading": "Choose what you want",
    "consent_intro": (
        "Two separate choices. Take one, both, or neither."
    ),

    "promo_legend": "Promotional",
    "promo_label": (
        "Yes. I agree to receive marketing and promotional text messages "
        "from {church} at the mobile number I entered above."
    ),
    "promo_says": (
        "Invitations to services and events, ministry and serving "
        "opportunities, and giving campaigns."
    ),

    "info_legend": "Informational",
    "info_label": (
        "Yes. I agree to receive informational text messages from {church} "
        "at the mobile number I entered above."
    ),
    "info_says": (
        "Reminders for things you signed up for, schedule changes for your "
        "group or serving team, and a reply after you get in touch."
    ),

    # Shared delivery terms. Not the consent, so showing them once under
    # both boxes is fine and keeps each label about one message type.
    "disclosure_frequency": (
        "Message frequency varies, and is usually no more than a few "
        "messages a month."
    ),
    "disclosure_rates": "Message and data rates may apply.",
    "disclosure_stop": (
        "Reply STOP to any message to opt out of both, and you will get one "
        "confirmation and then nothing further. Reply HELP for help."
    ),
    "disclosure_optional": (
        "Both are optional. You can attend, serve, give, and register for "
        "events without agreeing to any text messages, and you can submit "
        "this form with neither box checked."
    ),

    "care_heading": "Questions about text messages",
    # Takes the contacts already joined, rather than two fields and the
    # connectors between them. The old version read "Contact The Journey
    # Church at  or ." when the church had filled in neither, and left a
    # dangling "or" when it had filled in one.
    "care_body": "Contact {church} at {contacts}.",

    # Links, not consent. Deliberately below the checkbox and deliberately
    # not part of its label.
    "terms_link": "Messaging terms",
    "privacy_link": "Privacy policy",

    "submit": "Sign me up",

    "optional_note": (
        "Not ready for texts? Leave both boxes unchecked and {church} will "
        "keep you on email only."
    ),

    # What a submission can be turned away for. Each one names the fix,
    # because a public form that says "invalid input" is a form somebody
    # abandons.
    "need_name": "Please give your first and last name.",
    "need_something": (
        "Please give an email address, or a mobile number with at least one "
        "text message box checked."
    ),
    "bad_email": "That email address does not look right.",
    "bad_phone": (
        "That does not look like a US mobile number. Ten digits, including "
        "the area code."
    ),
    "phone_without_consent": (
        "To be texted, check one of the text message boxes as well. Without "
        "one, your number is only kept so {church} can reach you."
    ),
    "already": (
        "That number is already signed up for everything you picked. "
        "Nothing to do."
    ),
    "too_fast": "That one is already on its way. Give it a moment.",
    "not_ready": (
        "{church} has not finished setting up text messages yet. Please "
        "check back, or get in touch through the help page."
    ),
    # Joins however many contacts there are. Two is "a or b"; one is itself.
    "care_join": " or ",

    "sent_heading": "You are signed up",
    # Names back what they actually chose, rather than "you are signed up
    # for texts". Somebody who took reminders and declined invitations has
    # to be able to see that it landed that way.
    "sent_promo": "Promotional messages.",
    "sent_info": "Informational messages.",
    "sent_texts": (
        "You will start getting these text messages from {church}. Reply "
        "STOP to any of them to opt out, or HELP for help."
    ),
    "sent_email_only": (
        "Thank you. {church} has your details. You did not sign up for text "
        "messages, so you will not get any."
    ),
    "sent_again": "Sign somebody else up",
}


# ---------------------------------------------------------------------------
# The messaging terms page
#
# Its own page, separate from the privacy policy, because carriers want the
# programme's terms reachable from the opt-in form as their own document.
# Everything here is required content for a registered messaging campaign.
# ---------------------------------------------------------------------------

MESSAGING_TERMS = {
    "title": "{church} text message terms",

    # Two programmes, described separately and in the same order as the
    # two checkboxes on the opt-in page. A reviewer reads this page against
    # that one, and a terms page describing a single blended programme
    # would contradict the split consent the form now takes.
    "programme_heading": "Two separate programmes",
    "programme": (
        "{church} runs two text message programmes. They are separate: you "
        "can join one, both, or neither, and leaving one does not leave the "
        "other."
    ),
    "promo_heading": "Promotional messages",
    "promo_body": (
        "Marketing and promotional messages: invitations to services and "
        "events, ministry and serving opportunities, and giving campaigns."
    ),
    "info_heading": "Informational messages",
    "info_body": (
        "Informational messages: reminders for things you signed up for, "
        "schedule changes for your group or serving team, and a reply after "
        "you get in touch."
    ),

    "optin_heading": "How you join",
    "optin": (
        "Each programme has its own checkbox on the sign-up page. You join "
        "one by checking its box and entering your mobile number, or by "
        "texting its keyword to the church's number. Checking one box does "
        "not join the other. {church} does not add a number from a phone "
        "call, from a bought list, or because the number was given for "
        "another reason."
    ),
    "optin_optional": (
        "Agreeing to text messages is not a condition of any purchase, gift, "
        "or participation in anything {church} offers."
    ),

    "frequency_heading": "How often, and what it costs",
    "frequency": (
        "Message frequency varies, and is usually no more than a few "
        "messages a month. Message and data rates may apply."
    ),

    "stop_heading": "How to stop",
    "stop": (
        "Reply STOP to any message to opt out. You will receive one "
        "confirmation message and then no further messages unless you opt "
        "in again. STOPALL, UNSUBSCRIBE, OPTOUT, CANCEL, END, REVOKE and "
        "QUIT all work the same way. Replying STOP leaves both programmes, "
        "not only the one the message came from."
    ),
    "help": "Reply HELP for help, or use the contact details below.",

    "carrier_heading": "Carriers",
    "carrier": (
        "Mobile carriers are not liable for delayed or undelivered messages."
    ),

    "sharing_heading": "Your number",
    "sharing": (
        "No mobile information, including phone numbers and text message "
        "consent, is shared with or sold to third parties or affiliates for "
        "marketing or promotional purposes. Phone numbers and consent "
        "records are shared only with the service providers that deliver the "
        "messages on the church's behalf, and those providers may use the "
        "information only to provide that service."
    ),

    "contact_heading": "Contact",
    "contact": "Contact {church} at {contacts}.",

    "privacy_link": "Privacy policy",
    "optin_link": "Sign up for text messages",
}


# ---------------------------------------------------------------------------
# The text messaging settings row
#
# Two fields, both required by a carrier before a church may send marketing
# texts at all. Nothing is seeded: these are the church's own phone and
# address, and a placeholder would make the opt-in page look compliant while
# giving a member nobody to call.
# ---------------------------------------------------------------------------

SMS_SETTINGS = {
    "heading": "Text messages",
    "sub_on": "Opt-in page open at {path}",
    "sub_off": "Needs a contact email or phone before it can open",
    "pill_on": "Open",
    "pill_off": "Not open",

    "intro": (
        "Carriers require a way to reach a person at the church about text "
        "messages, and whatever is filled in here appears on the public "
        "opt-in page. Until at least one is filled in, the page refuses "
        "sign-ups rather than collecting consent the church cannot defend "
        "at review."
    ),
    "two_programmes": (
        "The opt-in page offers two separate choices, promotional and "
        "informational, each with its own checkbox. The two words are the "
        "carrier's, not ours, so the page and the campaign registration "
        "read the same. Somebody who took one has not agreed to the other, "
        "and nothing will send against a consent it does not hold."
    ),

    "email_label": "Contact email for text message questions",
    "email_hint": (
        "Shown on the opt-in page and in the messaging terms. This or a "
        "phone number is enough to open the page, and an email alone is "
        "fine."
    ),
    "phone_label": "Contact phone for text message questions",
    "phone_hint": (
        "Optional. Add it only if somebody actually answers that line about "
        "text messages."
    ),

    "save": "Save",
    "saved": "Saved. The opt-in page is open.",
    "incomplete": (
        "Saved, but the opt-in page stays closed until a contact email or "
        "phone number is filled in."
    ),

    "optin_link": "Open the opt-in page",
    "terms_link": "Open the messaging terms",
    "link_hint": (
        "The opt-in page address is what a carrier asks for when it wants "
        "the opt-in example. Send them the full address, not the privacy "
        "policy."
    ),

    "consents_heading": "Who has agreed",
    "consents_none": "Nobody has signed up for texts yet.",
    "consents_count": (
        "{promo} signed up for promotional, {info} for informational, "
        "{revoked} opted out."
    ),
    "consents_retired": (
        "{n} agreed under the old single checkbox, which carriers no longer "
        "accept. They get nothing until they sign up again."
    ),
}
