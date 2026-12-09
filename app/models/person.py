"""Households and people. The pastoral record.

Tenant scoping is the whole risk in this file. Every query below goes through a
classmethod that takes `church_id` and puts it in the WHERE clause. There is no
bare `db.session.get(Person, id)` anywhere in the codebase, because that call
takes a primary key and nothing else: a person id from one church, pasted into
another church's URL, would load and render. `Person.get_for_church` exists so
that mistake is not available to make.

`stage_since` is the column increment 3's stuck engine reads. Increment 2 only
writes it and shows the elapsed time, but writing it correctly now is what
makes "43 days as a Guest, no contact in 3 weeks" possible later without a
backfill.
"""

from __future__ import annotations

# SQLAlchemy evaluates the annotation inside `Mapped[...]` at class-definition
# time, so `from __future__ import annotations` does not defer it. Optional[]
# resolves on every Python version; `str | None` needs 3.10 or newer.
from typing import Optional

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.extensions import db
from app.models.base import TenantScoped, TimestampMixin, UTCDateTime, utcnow
from app.stages import (
    CONTACT_WINDOW_DAYS,
    FIRST_STAGE,
    STAGE_BY_CODE,
    STAGE_CODES,
    stage_label,
    stage_order,
)

_STAGE_LIST = ", ".join(f"'{code}'" for code in STAGE_CODES)


class Household(TenantScoped, TimestampMixin, db.Model):
    """A family unit. Optional: a person does not need one."""

    __tablename__ = "household"
    __table_args__ = (
        # One code per household per church. This constraint is what makes the
        # generator's retry loop correct rather than hopeful.
        UniqueConstraint("church_id", "checkin_pin", name="uq_household_checkin_pin"),
        Index("ix_household_church_name", "church_id", "name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)

    # Kiosk check-in code. Identification, not authorization: it answers which
    # family you are, never whether you may collect a child. See
    # app/checkin_pin.py. VARCHAR(6) so widening past four digits is a config
    # change rather than a migration.
    checkin_pin: Mapped[Optional[str]] = mapped_column(String(6), index=True)

    address_line: Mapped[Optional[str]] = mapped_column(String(200))
    city: Mapped[Optional[str]] = mapped_column(String(80))
    postal_code: Mapped[Optional[str]] = mapped_column(String(20))

    members: Mapped[list["Person"]] = relationship(
        back_populates="household",
        order_by="Person.last_name, Person.first_name",
    )

    def __repr__(self) -> str:
        return f"<Household {self.name!r} church={self.church_id}>"

    @classmethod
    def get_for_church(cls, church_id: int, household_id: int) -> "Household | None":
        return db.session.scalar(
            db.select(cls).where(cls.id == household_id, cls.church_id == church_id)
        )

    def ensure_checkin_pin(self) -> str:
        """Assign a PIN if this household has none. Callers must commit."""
        from app.checkin_pin import generate_pin

        if self.checkin_pin:
            return self.checkin_pin

        def is_taken(code: str) -> bool:
            return db.session.scalar(
                db.select(Household.id).where(
                    Household.church_id == self.church_id,
                    Household.checkin_pin == code,
                )
            ) is not None

        self.checkin_pin = generate_pin(is_taken)
        return self.checkin_pin

    def regenerate_checkin_pin(self) -> str:
        """Rotate the code.

        Needed for custody situations and for a family who believe their code
        is known to someone it should not be. Audit logging arrives with the
        audit surface at increment 15.
        """
        self.checkin_pin = None
        return self.ensure_checkin_pin()

    # -- the kiosk code -----------------------------------------------------
    #
    # Two ways a family is recognised at a kiosk. Which one is live is the
    # church's `phone_checkin` setting; see app/phonecode.py for what the
    # phone option costs.

    @property
    def phone_code(self) -> str | None:
        """The last four digits of a parent's phone.

        Adults only, and the first one with a usable number wins. A child's
        phone is not the family's code: a nine year old's number changes when
        they get a new one and the family would silently stop being able to
        check in.
        """
        from app.phonecode import last4

        for person in self.members:
            if person.is_child or person.is_archived:
                continue
            code = last4(person.phone)
            if code:
                return code
        return None

    def kiosk_code(self, church) -> str | None:
        """What this family types in, under whichever scheme is on.

        Falls back to the generated PIN when the church has turned phone
        codes on but this family has no adult phone number on file. A family
        without a code cannot check in at all, which is worse than a family on
        the older scheme.
        """
        if getattr(church, "phone_checkin", False):
            return self.phone_code or self.checkin_pin
        return self.checkin_pin

    @classmethod
    def matching_code(cls, church, code: str, last_name: str | None = None):
        """Every household a typed code could mean. Always a list.

        A list even when the scheme guarantees one, because the caller that
        assumes one is the caller that shows two families' children on the
        same screen the first Sunday two parents share the last four digits of
        their phone number. 10,000 possible codes makes that a question of
        when, not whether.
        """
        from app.phonecode import matches_last_name

        code = (code or "").strip()
        if not code:
            return []

        found = list(db.session.scalars(
            db.select(cls).where(cls.church_id == church.id, cls.checkin_pin == code)
        ))

        if getattr(church, "phone_checkin", False):
            by_phone = db.session.scalars(
                db.select(cls)
                .join(Person, Person.household_id == cls.id)
                .where(
                    cls.church_id == church.id,
                    Person.phone_last4 == code,
                    Person.is_child.is_(False),
                    Person.is_archived.is_(False),
                )
                .distinct()
            )
            seen = {h.id for h in found}
            for household in by_phone:
                if household.id not in seen:
                    found.append(household)
                    seen.add(household.id)

        if last_name:
            found = [h for h in found if matches_last_name(h, last_name)]

        return sorted(found, key=lambda h: (h.name or "").lower())

    @classmethod
    def find_or_create(cls, church_id: int, name: str) -> "Household":
        name = (name or "").strip()
        existing = db.session.scalar(
            db.select(cls).where(cls.church_id == church_id, cls.name == name)
        )
        if existing:
            return existing
        household = cls(church_id=church_id, name=name)
        db.session.add(household)
        return household


class Person(TenantScoped, TimestampMixin, db.Model):
    """Someone the church is responsible for knowing.

    A person is not a login. Most people in this table will never have one:
    guests, children, and anyone who simply attends. `User.person_id` links the
    two when a login exists.
    """

    __tablename__ = "person"
    __table_args__ = (
        CheckConstraint(f"stage IN ({_STAGE_LIST})", name="ck_person_stage"),
        # Deliberately NOT unique.
        #
        # A married couple sharing one address is the normal case in a church,
        # not an edge case, and a unique constraint here means the second
        # spouse cannot be entered at all. That is a wall a church hits on its
        # first afternoon of data entry.
        #
        # The cost is that email is no longer an identifier, so every lookup
        # through it has to decide what to do with more than one row. They all
        # refuse rather than guess: see User.link_person_by_email and
        # app/matching.py. Guessing which spouse gave a gift is exactly the
        # error the matching module exists to prevent.
        Index("ix_person_church_email", "church_id", "email"),
        Index("ix_person_church_stage", "church_id", "stage"),
        Index("ix_person_church_last_first", "church_id", "last_name", "first_name"),
    Index("ix_person_church_stage_since", "church_id", "stage", "stage_since"),
        Index("ix_person_church_contact", "church_id", "last_contact_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)

    # Nullable on purpose. A visitor who filled in nothing but a name on a
    # connect card is still a person the church is responsible for.
    email: Mapped[Optional[str]] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(40))
    # The last four digits, kept alongside the number so a kiosk lookup is an
    # index hit rather than a scan of everybody in the church. Maintained by
    # the validator below rather than by callers: there are a dozen places a
    # phone number gets set, and one of them forgetting would be a family that
    # cannot check in. See app/phonecode.py.
    phone_last4: Mapped[Optional[str]] = mapped_column(String(4), index=True)
    birthdate: Mapped[Optional[date]] = mapped_column(Date)

    household_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("household.id", ondelete="SET NULL"), index=True
    )
    household: Mapped[Optional["Household"]] = relationship(back_populates="members")

    stage: Mapped[str] = mapped_column(
        String(20), nullable=False, default=FIRST_STAGE, index=True
    )
    # When they entered the stage they are in now. Increment 3 reads this.
    stage_since: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow
    )

    first_seen_on: Mapped[Optional[date]] = mapped_column(Date)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    # Denormalized from contact_log. See app/models/contact.py for why, and
    # `flask recompute-contact` for how it is rebuilt if it ever drifts.
    last_contact_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)

    # The staff member or leader responsible for this person. Nullable, and
    # the dashboard counts the nulls on purpose: a person nobody owns is the
    # most common way someone quietly stops being anyone's problem.
    owner_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("user.id", ondelete="SET NULL"), index=True
    )
    owner_name: Mapped[Optional[str]] = mapped_column(String(120))

    # A global opt-out. Set from the one-click unsubscribe link, and it
    # outranks every per-category preference. Transactional mail still sends;
    # see app/categories.py for why that is not a loophole.
    email_opt_out_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)

    # The secret in an unsubscribe URL. Random and per person, so a link
    # cannot be guessed from an id and one person cannot unsubscribe another.
    # Generated lazily, because most people never need one.
    unsubscribe_token: Mapped[Optional[str]] = mapped_column(String(64), index=True)

    # Whether this person created their own account rather than being added
    # by staff. Recorded because it is the only thing that distinguishes a
    # stranger who signed up from somebody the church already knew.
    self_registered: Mapped[bool] = mapped_column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )

    # Null means a self-registered person is waiting for a human to confirm
    # they are real. Staff-created people are approved on creation, so this is
    # set for everybody the church entered themselves.
    #
    # Until it is set, the person's own record works normally and church-wide
    # announcements are hidden. The gate is deliberately narrow: somebody
    # waiting should be able to read a plan and see their own details, because
    # the alternative is an app that looks broken to the person who just
    # decided to engage.
    approved_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)

    # Flags a human sets, all about things the system cannot work out for
    # itself.
    #
    # Giving is mirrored from an outside platform and arrives incomplete: a
    # family who gives by bank transfer, or in an envelope, looks like
    # somebody who gives nothing. So this is what staff know rather than what
    # the gift rows add up to, and nothing derives it.
    is_regular_giver: Mapped[bool] = mapped_column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )

    # Serving regularly, which is also not the same as the schedule.
    #
    # The schedule knows who was asked and who accepted. It does not know the
    # man who runs the sound desk every week and has never been in the roster
    # because nobody has ever needed to ask him. Counting assignments would
    # miss him and would also count somebody who filled in twice in March, so
    # like the giving flag this is what staff know, set by hand, derived from
    # nothing.
    #
    # Beside the giving flag rather than anywhere else because the two of
    # them are what `app/stage_rules.py` reads: this one on its own moves
    # somebody to Volunteer, and the two together move them to Disciple.
    is_regular_volunteer: Mapped[bool] = mapped_column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )

    # A date rather than a boolean, and it is still one checkbox on screen.
    #
    # "Ordered" is a step in a process, and the question staff actually have
    # is how long ago. A tick with no date cannot tell a check ordered on
    # Friday from one that has been sitting since March, which is the only
    # thing anybody wants to know about a background check that has not come
    # back yet.
    background_check_ordered_on: Mapped[Optional[date]] = mapped_column(Date)

    @property
    def background_check_ordered(self) -> bool:
        return self.background_check_ordered_on is not None

    is_child: Mapped[bool] = mapped_column(db.Boolean, nullable=False, default=False)

    # Which side of the kids/youth line, when the birthday is not the answer.
    #
    # Null is the normal state and means "work it out from the age", so a
    # child becomes a youth on their thirteenth birthday with nobody doing
    # anything. Set, it wins: a church keeping a thirteen year old with the
    # kids, moving a twelve year old up, or classifying one of the many
    # children whose birthday nobody ever recorded.
    youth_override: Mapped[Optional[bool]] = mapped_column(db.Boolean)

    @property
    def age_group(self) -> str:
        """kid, youth or adult. The one answer; see app/ages.py."""
        from app.ages import group_for

        return group_for(self)

    @property
    def is_youth(self) -> bool:
        from app.ages import YOUTH

        return self.age_group == YOUTH

    @property
    def is_kid(self) -> bool:
        from app.ages import KID

        return self.age_group == KID
    is_archived: Mapped[bool] = mapped_column(db.Boolean, nullable=False, default=False)

    notification_preferences: Mapped[list["NotificationPreference"]] = relationship(  # noqa: F821
        back_populates="person",
        cascade="all, delete-orphan",
    )

    contacts: Mapped[list["ContactLog"]] = relationship(  # noqa: F821
        back_populates="person",
        cascade="all, delete-orphan",
        order_by="ContactLog.occurred_at.desc()",
    )
    next_steps: Mapped[list["NextStep"]] = relationship(  # noqa: F821
        back_populates="person",
        cascade="all, delete-orphan",
    )

    events: Mapped[list["PersonEvent"]] = relationship(
        back_populates="person",
        cascade="all, delete-orphan",
        order_by="PersonEvent.occurred_at.desc(), PersonEvent.id.desc()",
    )

    def __repr__(self) -> str:
        return f"<Person {self.full_name!r} {self.stage} church={self.church_id}>"

    @validates("phone")
    def _keep_last4(self, _key, value):
        """Derive the kiosk lookup digits whenever the number changes.

        A validator rather than a rule callers follow. Setting `phone` from an
        import, a member editing their own profile, or a staff screen all go
        through here, and any of them forgetting would be a family standing at
        a kiosk that does not know them.
        """
        from app.phonecode import last4

        self.phone_last4 = last4(value)
        return value

    # -- presentation -------------------------------------------------------

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def initials(self) -> str:
        return (self.first_name[:1] + self.last_name[:1]).upper()

    @property
    def stage_label(self) -> str:
        return stage_label(self.stage)

    @property
    def stage_order(self) -> int:
        return stage_order(self.stage)

    @property
    def age(self) -> int | None:
        """Whole years, or None when nobody recorded a birthday.

        On the roster this is only shown for children, where it is the thing
        the kids team actually needs: which room they are in.
        """
        from datetime import date as _date

        if self.birthdate is None:
            return None
        today = _date.today()
        years = today.year - self.birthdate.year
        if (today.month, today.day) < (self.birthdate.month, self.birthdate.day):
            years -= 1
        return max(0, years)

    @property
    def days_known(self) -> int:
        """Whole days since the church first met them.

        `first_seen_on` when staff recorded a first Sunday, otherwise the day
        the record was created. Shown on the member's own profile, so it reads
        as "Member, 176 days" rather than a date nobody remembers.
        """
        from datetime import date as _date

        start = self.first_seen_on or (self.created_at.date() if self.created_at else None)
        if start is None:
            return 0
        return max(0, (_date.today() - start).days)

    @property
    def days_in_stage(self) -> int:
        """Whole days since entering the current stage.

        Both sides of this subtraction are aware UTC, which is the entire
        point of the UTCDateTime decorator. On SQLite without it, stage_since
        would come back naive and this would raise, but only in production,
        where Postgres returns aware values.
        """
        return max(0, (utcnow() - self.stage_since).days)

    # -- lookups. Every one of these takes church_id. ------------------------

    @classmethod
    def get_for_church(cls, church_id: int, person_id: int) -> "Person | None":
        """The only way to load one person. Never `db.session.get`."""
        return db.session.scalar(
            db.select(cls).where(cls.id == person_id, cls.church_id == church_id)
        )

    @classmethod
    def for_church(cls, church_id: int, include_archived: bool = False):
        """Base select for a church. Every list view starts here."""
        query = db.select(cls).where(cls.church_id == church_id)
        if not include_archived:
            query = query.where(cls.is_archived.is_(False))
        return query

    @classmethod
    def search(
        cls,
        church_id: int,
        term: str | None = None,
        stage: str | None = None,
        include_archived: bool = False,
        children: bool | None = None,
        group: str | None = None,
    ):
        """`children` is a third state on purpose.

        None is everybody, True is the children on their own, and False is
        the adults. A stage filter passes False, because a five year old
        whose family are Members is not a Member the church is discipling.

        `group` is the finer cut, one of kid, youth or adult, and it wins
        when both are given: a caller asking for youth has already said
        something about children.
        """
        query = cls.for_church(church_id, include_archived)

        if group is not None:
            query = query.where(cls.in_group(group))
        elif children is not None:
            query = query.where(cls.is_child.is_(children))

        if stage:
            query = query.where(cls.stage == stage)

        if term:
            needle = f"%{term.strip().lower()}%"
            query = query.where(
                db.or_(
                    func.lower(cls.first_name).like(needle),
                    func.lower(cls.last_name).like(needle),
                    func.lower(cls.email).like(needle),
                    func.lower(cls.first_name + " " + cls.last_name).like(needle),
                )
            )

        return query.order_by(cls.last_name, cls.first_name)

    @classmethod
    def in_group(cls, group: str):
        """The kids/youth/adults rule as something the database can answer.

        It has to mean exactly what `app.ages.group_for` means, which is why
        the shape is the same three branches in the same order. Keeping it in
        SQL is what makes the roster filter and the rail counts a query
        rather than a loop over every person in the church.
        """
        from app.ages import ADULT, KID, YOUTH, born_on_or_before

        if group == ADULT:
            return cls.is_child.is_(False)

        cutoff = born_on_or_before()
        by_age = db.and_(
            cls.youth_override.is_(None),
            cls.birthdate.is_not(None),
            cls.birthdate <= cutoff,
        )

        if group == YOUTH:
            return db.and_(
                cls.is_child.is_(True),
                db.or_(cls.youth_override.is_(True), by_age),
            )

        if group == KID:
            return db.and_(
                cls.is_child.is_(True),
                db.not_(db.or_(cls.youth_override.is_(True), by_age)),
            )

        raise ValueError(f"{group!r} is not an age group.")

    @classmethod
    def group_count(cls, church_id: int, group: str) -> int:
        return db.session.scalar(
            db.select(func.count(cls.id)).where(
                cls.church_id == church_id,
                cls.is_archived.is_(False),
                cls.in_group(group),
            )
        ) or 0

    @classmethod
    def stage_counts(cls, church_id: int) -> dict[str, int]:
        """Counts per stage for the rail. One query, not seven.

        Stages with nobody in them are returned as 0 rather than missing, so
        the rail renders every stage whether or not anyone is standing on it.

        Children are not in these numbers. They carry their family's stage so
        that check-in and the roster have something to sort by, but a rail
        that counts them as Members is telling staff that 32 adults have
        committed to the church when 9 of them are in the kids room.
        """
        rows = db.session.execute(
            db.select(cls.stage, func.count(cls.id))
            .where(
                cls.church_id == church_id,
                cls.is_archived.is_(False),
                cls.is_child.is_(False),
            )
            .group_by(cls.stage)
        ).all()
        counts = {code: 0 for code in STAGE_CODES}
        for code, count in rows:
            if code in counts:
                counts[code] = count
        return counts

    @classmethod
    def child_count(cls, church_id: int) -> int:
        """Every child on the roster. The last segment of the rail."""
        return db.session.scalar(
            db.select(func.count(cls.id)).where(
                cls.church_id == church_id,
                cls.is_archived.is_(False),
                cls.is_child.is_(True),
            )
        ) or 0

    @classmethod
    def total_for_church(cls, church_id: int) -> int:
        return db.session.scalar(
            db.select(func.count(cls.id)).where(
                cls.church_id == church_id, cls.is_archived.is_(False)
            )
        ) or 0


    # -- the stuck engine ---------------------------------------------------
    #
    # Stuck is computed, never stored. A stored flag is wrong the moment
    # somebody logs a phone call, and a nightly job to fix that would mean a
    # pastor sees yesterday's answer. Computing it means the answer is always
    # current, and expressing it in SQL means the dashboard asks the database
    # for four rows rather than loading the roster and looping.

    @property
    def days_since_contact(self) -> int | None:
        if self.last_contact_at is None:
            return None
        return max(0, (utcnow() - self.last_contact_at).days)

    @property
    def is_overdue_in_stage(self) -> bool:
        """Been in this stage longer than the stage allows before a look.

        Always False on a stage with no `stuck_after`, which is every stage
        past Member: somebody who is volunteering, in a group, or leading is
        not somewhere staff need to chase.
        """
        limit = STAGE_BY_CODE[self.stage].stuck_after if self.stage in STAGE_BY_CODE else None
        return limit is not None and self.days_in_stage > limit

    @property
    def is_out_of_contact(self) -> bool:
        """Nobody has spoken to them inside the contact window."""
        days = self.days_since_contact
        return days is None or days > CONTACT_WINDOW_DAYS

    @property
    def is_stuck(self) -> bool:  # noqa: D401 - see _stuck_clause for the SQL twin
        """Time in stage always, and silence only where the stage says so.

        Which conditions apply is a property of the stage, not of this
        method. See `Stage.stuck_needs_silence`:

          * Visitor flags on time alone. Somebody who has been a Visitor for
            two months is stuck whether or not a volunteer rang them last
            week, because the call did not move them.
          * Member flags on time and silence together. Sitting at Member is
            where the church wants people, so the thing worth surfacing is
            the relationship going quiet. Logging a real conversation clears
            it until it goes quiet again.

        Never a child: see `_stuck_clause`, whose SQL this has to agree with
        exactly.
        """
        if self.is_child:
            return False

        stage = STAGE_BY_CODE.get(self.stage)
        if stage is None or stage.stuck_after is None:
            return False
        if self.days_in_stage <= stage.stuck_after:
            return False

        return self.is_out_of_contact if stage.stuck_needs_silence else True

    @property
    def stage_needs_silence_to_flag(self) -> bool:
        """Whether this person's stage requires silence as well as time.

        Read by the detail banner to decide whether logging a conversation
        is a way out of the flag. False on Visitor, where it is not.
        """
        stage = STAGE_BY_CODE.get(self.stage)
        return bool(stage and stage.stuck_needs_silence)

    @property
    def stuck_reason(self) -> str | None:
        """Why this person is on the list, in the terms that flagged them.

        A Visitor is flagged on time alone, so quoting their contact history
        at a pastor reads as the reason they are listed when it is not, and
        sends somebody to log a call that will not clear the flag.
        """
        if not self.is_stuck:
            return None

        in_stage = f"{self.days_in_stage} days as a {self.stage_label}"
        stage = STAGE_BY_CODE.get(self.stage)
        if not (stage and stage.stuck_needs_silence):
            return in_stage

        days = self.days_since_contact
        contact = "never contacted" if days is None else f"no contact in {days} days"
        return f"{in_stage}, {contact}"

    @classmethod
    def _stuck_clause(cls, now=None):
        """The SQL behind `is_stuck`, as one OR of per-stage conditions.

        Seven clauses rather than a CASE expression, because this shape is
        what the `(church_id, stage, stage_since)` index can actually serve.
        """
        from datetime import timedelta

        from app.stages import FLAGGING_STAGES

        now = now or utcnow()
        # `+ 1` and `<=`, matching `days_since_contact > CONTACT_WINDOW_DAYS`
        # exactly. See the note on the stage clause below: truncated whole
        # days and exact timestamps disagree for one day unless both sides
        # count the same way.
        contact_cutoff = now - timedelta(days=CONTACT_WINDOW_DAYS + 1)
        silent = db.or_(
            cls.last_contact_at.is_(None),
            cls.last_contact_at <= contact_cutoff,
        )

        # One branch per stage that can flag, each carrying its own
        # conditions, because the conditions differ by stage: Visitor flags
        # on time alone, Member on time and silence together.
        #
        # Silence sits inside the branch rather than being ANDed across the
        # whole clause, which is what it used to be. Pulled outside, a
        # recently contacted Visitor would drop off the list, and a Visitor
        # is stuck because the contact did not move them.
        if not FLAGGING_STAGES:
            # No stage flags anybody, so nobody is stuck. Said explicitly
            # because `or_()` with nothing in it renders as no condition at
            # all, which left the clause as `is_child = false` and returned
            # every adult on the roster. Switching the feature off in
            # `app/stages.py` would have put all 54 people on the dashboard
            # as needing follow-up, which is the opposite of off.
            return db.false()

        branches = []
        for stage in FLAGGING_STAGES:
            conditions = [
                cls.stage == stage.code,
                # `+ 1` and `<=` so this matches `days_in_stage > limit`
                # exactly. Whole days elapsed >= limit + 1 is the same
                # condition the Python property tests.
                cls.stage_since <= now - timedelta(days=stage.stuck_after + 1),
            ]
            if stage.stuck_needs_silence:
                conditions.append(silent)
            branches.append(db.and_(*conditions))

        # Children are never "stuck". A five year old is not somebody staff
        # failed to follow up with, and parents now add their own children
        # from the app, so without this every family that signs up would put
        # its kids on the follow-up list a few weeks later.
        return db.and_(db.or_(*branches), cls.is_child.is_(False))

    @classmethod
    def stuck(cls, church_id: int, limit: int | None = None):
        query = (
            cls.for_church(church_id)
            .where(cls._stuck_clause())
            .order_by(cls.stage_since)
        )
        return query.limit(limit) if limit else query

    @classmethod
    def stuck_count(cls, church_id: int) -> int:
        return db.session.scalar(
            db.select(func.count(cls.id)).where(
                cls.church_id == church_id,
                cls.is_archived.is_(False),
                cls._stuck_clause(),
            )
        ) or 0

    @classmethod
    def unowned_count(cls, church_id: int) -> int:
        return db.session.scalar(
            db.select(func.count(cls.id)).where(
                cls.church_id == church_id,
                cls.is_archived.is_(False),
                cls.owner_user_id.is_(None),
            )
        ) or 0

    @classmethod
    def contacted_since(cls, church_id: int, days: int = 7) -> int:
        from datetime import timedelta

        return db.session.scalar(
            db.select(func.count(cls.id)).where(
                cls.church_id == church_id,
                cls.is_archived.is_(False),
                cls.last_contact_at >= utcnow() - timedelta(days=days),
            )
        ) or 0


    # -- email permission ---------------------------------------------------

    @property
    def has_opted_out(self) -> bool:
        return self.email_opt_out_at is not None

    def ensure_unsubscribe_token(self) -> str:
        """Mint the token on first use. Callers must commit."""
        import secrets

        if not self.unsubscribe_token:
            self.unsubscribe_token = secrets.token_urlsafe(32)
        return self.unsubscribe_token

    def allows(self, category_code: str) -> bool:
        """May this person be emailed about this category, right now?

        Order matters. Transactional first, because a password reset has to
        reach someone who unsubscribed from the newsletter. Then the global
        opt-out, which outranks per-category settings. Then the stored
        preference, then the category default.
        """
        from app.categories import default_on, is_transactional

        if is_transactional(category_code):
            return True
        if self.has_opted_out:
            return False
        for preference in self.notification_preferences:
            if preference.category == category_code:
                return preference.allowed
        return default_on(category_code)

    def set_preference(self, category_code: str, allowed: bool) -> None:
        from app.categories import CATEGORY_BY_CODE
        from app.models.outbox import NotificationPreference

        if category_code not in CATEGORY_BY_CODE:
            raise ValueError(f"{category_code!r} is not a notification category.")

        for preference in self.notification_preferences:
            if preference.category == category_code:
                preference.allowed = allowed
                return

        self.notification_preferences.append(
            NotificationPreference(
                church_id=self.church_id,
                person_id=self.id,
                category=category_code,
                allowed=allowed,
            )
        )



    # -- approval -----------------------------------------------------------

    @property
    def is_approved(self) -> bool:
        """May this person see anything the church posts to everyone?

        Deliberately not "approved_at is set". Approval exists only for people
        who signed themselves up; somebody staff entered was never in the
        queue. Defining it the other way would mean every new staff-created
        person started invisible to announcements unless somebody remembered
        to stamp a column, and forgetting would be silent.
        """
        return not self.is_waiting_for_approval

    @property
    def is_waiting_for_approval(self) -> bool:
        return self.self_registered and self.approved_at is None

    def approve(self, actor=None) -> bool:
        """Confirm a self-registered person is real. Caller commits."""
        if self.approved_at is not None:
            return False
        self.approved_at = utcnow()
        return True

    @classmethod
    def waiting_for_approval(cls, church_id: int):
        return (
            db.select(cls)
            .where(
                cls.church_id == church_id,
                cls.is_archived.is_(False),
                cls.self_registered.is_(True),
                cls.approved_at.is_(None),
            )
            .order_by(cls.created_at)
        )

    @classmethod
    def waiting_count(cls, church_id: int) -> int:
        from sqlalchemy import func as sa_func

        return db.session.scalar(
            db.select(sa_func.count(cls.id)).where(
                cls.church_id == church_id,
                cls.is_archived.is_(False),
                cls.self_registered.is_(True),
                cls.approved_at.is_(None),
            )
        ) or 0


    # -- archiving ----------------------------------------------------------

    def archive(self) -> bool:
        """Take somebody off the roster without destroying the record.

        Archive rather than delete, always. A person row is referenced by
        check-in history, matched giving, service assignments, and messages.
        Deleting one erases a child's check-in record, which a church has to
        keep, and rewrites who said what in a room. Archiving removes them from
        the roster, the counts, the stuck engine, and every sequence, and
        leaves the history intact.
        """
        if self.is_archived:
            return False
        self.is_archived = True
        return True

    def unarchive(self) -> bool:
        if not self.is_archived:
            return False
        self.is_archived = False
        return True

    @classmethod
    def archived_for_church(cls, church_id: int):
        return (
            db.select(cls)
            .where(cls.church_id == church_id, cls.is_archived.is_(True))
            .order_by(cls.last_name, cls.first_name)
        )

    @classmethod
    def archived_count(cls, church_id: int) -> int:
        from sqlalchemy import func as sa_func

        return db.session.scalar(
            db.select(sa_func.count(cls.id)).where(
                cls.church_id == church_id, cls.is_archived.is_(True)
            )
        ) or 0

    @classmethod
    def get_many_for_church(cls, church_id: int, ids: list[int]) -> list["Person"]:
        """Load several people, tenant-scoped.

        Takes the ids and returns only the ones that belong to this church,
        silently dropping the rest. A bulk action is exactly where a stray id
        from another tenant would otherwise slip through unnoticed.
        """
        if not ids:
            return []
        return list(
            db.session.scalars(
                db.select(cls).where(cls.church_id == church_id, cls.id.in_(ids))
            )
        )
