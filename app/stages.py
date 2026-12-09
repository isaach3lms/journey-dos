"""The discipleship stages, in order.

Stages are a Python data structure, not rows, for the same reason automated
sequences are: they are shape, not content. A stage's meaning is defined by the
code that reads it, so storing the list in the database would put half the
definition in one place and half in another without buying anything.

`Person.stage` holds the code. A database check constraint rejects anything not
in `STAGE_CODES`, so a typo in an import file fails at write time rather than
producing a person who belongs to a stage that does not exist.

**When this becomes a table.** Customizable stages are part of the pitch
against Planning Center, and the moment one church wants six stages with
different names, this moves to a per-church table with `Church` holding the
default set. That change is contained: every read already goes through
`stages_for(church)`, which today ignores its argument. Nothing else in the
codebase indexes into `STAGES` directly.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Stage:
    code: str
    label: str
    order: int
    # What a person at this stage is, in one line a pastor would actually say.
    meaning: str

    # Is this a stage people are supposed to pass through, or one they are
    # supposed to arrive at?
    #
    # This distinction is the whole difference between a useful flag and an
    # ignored one. Running the first version of the stuck engine against
    # Journey's roster flagged 39 of 54 people, because a Member of three
    # years read as "overdue" against a 365 day expectation. But a Member of
    # three years is not stuck. They are exactly where the church wants them.
    # Visitor is the one place someone should be moving out of, so it is the
    # only stage that produces a stage flag. Attender was the other until
    # Journey retired it; the field stays a field rather than becoming
    # `is_visitor` because the next church to want six stages will want two
    # of them transitional again.
    is_transitional: bool

    # When this stage puts somebody on the stuck list, and what else has to
    # be true for it to fire. None means this stage never flags anybody.
    #
    # Separate from `is_transitional` on purpose, and that separation is the
    # point of this pair. Transitional answers "should people be moving out
    # of here", which the dashboard uses to split the rail into a funnel and
    # its destinations. Stuck answers "should staff look at this person this
    # week". Member is a destination and can still be worth a look, and
    # folding the two together would mean either flagging no members or
    # breaking the dashboard's member count.
    stuck_after: int | None = None

    # Whether silence is also required. On a stage people should be leaving,
    # time alone is the problem and a recent conversation does not fix it: a
    # Visitor of two months is stuck whether or not somebody rang them last
    # week. On a destination it is the other way round. Sitting at Member is
    # normal, so the flag is about the relationship going quiet, and a logged
    # conversation clears it until it goes quiet again.
    #
    # Without this, flagging members on time alone puts every member who does
    # not serve on the list permanently, because a Member only stops being a
    # Member by becoming a Volunteer. A list that cannot empty stops being
    # read. Journey has 54 people on its roster; a stage-only rule across all
    # stages flagged 39 of them, which is the failure this field prevents
    # from coming back by another door.
    stuck_needs_silence: bool = False


# Attender was here, between Visitor and Member, and is gone for the same
# reason Guest went before it: it sat at zero because it described a judgement
# nobody at the desk was actually making. "Here most Sundays" is something a
# church knows about somebody months after it is true, so the column stayed
# empty while real people sat in Visitor, and a stage nobody files anybody
# into is a stage that makes the rail longer and tells staff less.
#
# The orders below are contiguous and renumbered rather than leaving a gap at
# 1. `stage_order` is compared with `>=` in the sequence engine and `>` in
# `is_forward`, so a hole would work, but `next_stage` indexes STAGES by
# order + 1 and would hand back the wrong stage. See migration e3a81f52c7d9.
STAGES: tuple[Stage, ...] = (
    # Transitional. People should be moving out of this one.
    Stage("visitor", "Visitor", 0,
          "Has been here once, or a few times. Not committed yet.",
          is_transitional=True),

    # Destinations. Staying here for years is the point, not a problem.
    Stage("member", "Member", 1,
          "Has committed to this church publicly.",
          is_transitional=False),
    Stage("volunteer", "Volunteer", 2,
          "Serving on a team.",
          is_transitional=False),
    Stage("disciple", "Disciple", 3,
          "In a group and growing on purpose.",
          is_transitional=False),
    Stage("leader", "Leader", 4,
          "Leading others. Reproducing what they were given.",
          is_transitional=False),
)

# Children are on nobody's discipleship rail. They are counted on their own,
# at the end of it, and they are not a stage: a child has whatever stage
# their family has, and moves through these once they are not a child.
KIDS = "kids"

# Youth sit beside kids for the same reason and are counted separately from
# them: a thirteen year old and a four year old need different rooms, a
# different volunteer team and a different safeguarding answer, and one
# number covering both tells the people running either of them nothing.
YOUTH = "youth"

# What the roster's stage box accepts beyond the real stages. Neither is a
# stage, and a filter that is not one of these is a typo or a probe.
AGE_FILTERS = (KIDS, YOUTH)

TRANSITIONAL_STAGES: tuple[Stage, ...] = tuple(s for s in STAGES if s.is_transitional)

# The stages that can put somebody on the stuck list at all, so callers walk
# a named thing rather than re-deriving the filter and drifting from it.
#
# **Empty on purpose, 2026-12-09.** The stuck list is switched off while a
# better way of spotting who needs attention is worked out. Nothing was
# deleted: the engine, its boundary arithmetic and the sweeps that keep the
# SQL and the Python property agreeing are all still here and still tested.
#
# To switch it back on, put `stuck_after` back on a stage above and the whole
# feature returns, screens included. `stuck_enabled` below is what the
# templates read, so the dashboard card and the page come back with it rather
# than needing their own edit. One knob, both directions.
FLAGGING_STAGES: tuple[Stage, ...] = tuple(
    s for s in STAGES if s.stuck_after is not None
)

# Whether the feature exists at all, for templates and routes. Derived rather
# than a second switch, because two switches drift and one cannot.
stuck_enabled: bool = bool(FLAGGING_STAGES)

STAGE_CODES: tuple[str, ...] = tuple(stage.code for stage in STAGES)
STAGE_BY_CODE: dict[str, Stage] = {stage.code: stage for stage in STAGES}

FIRST_STAGE = STAGES[0].code


def stages_for(church=None) -> tuple[Stage, ...]:
    """Every read goes through here.

    The argument is unused today and deliberately present: it is the seam
    where per-church stages arrive without touching a single call site.
    """
    return STAGES


def stage_label(code: str) -> str:
    stage = STAGE_BY_CODE.get(code)
    return stage.label if stage else code.title()


def stage_order(code: str) -> int:
    stage = STAGE_BY_CODE.get(code)
    return stage.order if stage else -1


def next_stage(code: str) -> Stage | None:
    """The stage after this one, or None at the end of the rail."""
    order = stage_order(code)
    if order < 0 or order >= len(STAGES) - 1:
        return None
    return STAGES[order + 1]


def is_forward(from_code: str, to_code: str) -> bool:
    """True when a move goes up the rail rather than down or sideways."""
    return stage_order(to_code) > stage_order(from_code)


# ---------------------------------------------------------------------------
# Increment 3: what "stuck" means
# ---------------------------------------------------------------------------

# How long a church can go without talking to someone before that itself is
# the problem. Separate from `stuck_after` on purpose, and the two are
# combined per stage by `stuck_needs_silence`: a Member who has been a Member
# for two years is not stuck for that, but a Member nobody has spoken to
# since March is.
CONTACT_WINDOW_DAYS = 21

# The step that usually comes next, by stage. A recommendation, not a rule:
# staff assign whatever actually fits, and this is what the screen offers
# first so the common case is one click instead of a blank field.
NEXT_STEP_BY_STAGE = {
    "visitor": "Send a personal thank you for visiting",
    "member": "Ask them to serve on a team",
    "volunteer": "Invite into a group, or to lead one",
    "disciple": "Ask them to disciple someone else",
    "leader": "Check in on who they are raising up",
}


def recommended_next_step(stage_code: str) -> str | None:
    return NEXT_STEP_BY_STAGE.get(stage_code)


def stuck_after(stage_code: str) -> int | None:
    """Days in this stage before it can flag, or None if it never does."""
    stage = STAGE_BY_CODE.get(stage_code)
    return stage.stuck_after if stage else None


def stuck_needs_silence(stage_code: str) -> bool:
    """Whether this stage also requires the contact window to have lapsed."""
    stage = STAGE_BY_CODE.get(stage_code)
    return bool(stage and stage.stuck_needs_silence)
