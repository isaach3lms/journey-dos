"""Consent to receive text messages, and the church's messaging contact.

Twilio rejected Journey's campaign registration on 2026-12-09. One of the two
reasons was that consent for marketing messages cannot be bundled with a
privacy policy or terms of service: it has to be a standalone, optional
agreement, and the church has to be able to produce, for a given number, when
that number's owner agreed and the exact words they were shown.

That is a row per act of consent, not a flag on `person`. `sms_consent`
carries the number, the programme, the moment, where it came from, the IP and
user agent, and a full copy of the disclosure text with a version string. The
copy is deliberate: the page's wording will change and an audit asks what
that person saw.

`revoked_at` rather than a delete. A revoked row is what proves a STOP was
honoured, and deleting it destroys the evidence that the church was allowed
to send for the period it did.

The two `church` columns are the customer care contact a carrier requires on
the opt-in page. Nothing is seeded, including for Journey, because these are
the church's own phone and address and a placeholder would make the page look
compliant while giving a member nobody to call.

Revision ID: d3f81a2c74b6
Revises: c7e091a4b53d
"""

import sqlalchemy as sa
from alembic import op

revision = "d3f81a2c74b6"
down_revision = "c7e091a4b53d"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("church", sa.Column("sms_support_phone", sa.String(40), nullable=True))
    op.add_column("church", sa.Column("sms_support_email", sa.String(255), nullable=True))

    op.create_table(
        "sms_consent",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("church_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.Integer(), nullable=True),
        sa.Column("phone_e164", sa.String(16), nullable=False),
        sa.Column("program", sa.String(40), nullable=False),
        sa.Column("first_name", sa.String(80), nullable=True),
        sa.Column("last_name", sa.String(80), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("ip", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("disclosure_version", sa.String(20), nullable=False),
        sa.Column("disclosure_text", sa.Text(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.String(20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["church_id"], ["church.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["person_id"], ["person.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sms_consent_church_id", "sms_consent", ["church_id"])
    op.create_index("ix_sms_consent_person_id", "sms_consent", ["person_id"])
    # Looking up one number's agreement, which happens before every send.
    op.create_index(
        "ix_sms_consent_church_phone", "sms_consent", ["church_id", "phone_e164"]
    )
    # Listing who may be texted about a programme right now.
    op.create_index(
        "ix_sms_consent_live", "sms_consent", ["church_id", "program", "revoked_at"]
    )


def downgrade():
    op.drop_index("ix_sms_consent_live", table_name="sms_consent")
    op.drop_index("ix_sms_consent_church_phone", table_name="sms_consent")
    op.drop_index("ix_sms_consent_person_id", table_name="sms_consent")
    op.drop_index("ix_sms_consent_church_id", table_name="sms_consent")
    op.drop_table("sms_consent")
    op.drop_column("church", "sms_support_email")
    op.drop_column("church", "sms_support_phone")
