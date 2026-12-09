import pytest

from app import create_app
from app.extensions import db as _db
from app.models import Church, User

# Reserved TLDs like .test and .local are rejected by email validation on
# principle, so fixtures use a realistic domain. Hostnames are unaffected.
PASSWORD = "correct-horse-battery"

JOURNEY_HOST = "journey.dos.test"
RIVERBEND_HOST = "riverbend.dos.test"


@pytest.fixture
def app():
    """Build the app and seed it, then release the application context.

    Holding an app context open across the whole test would make every request
    reuse one `g`, and Flask-Login caches the signed-in user on `g._login_user`.
    That cache would survive from one request to the next and quietly defeat
    any test about session handling: a cross-tenant replay would look like it
    was accepted when in reality the loader was never consulted. Requests get
    their own context, exactly as they do in production.
    """
    app = create_app("testing")
    ctx = app.app_context()
    ctx.push()
    try:
        _db.create_all()

        journey = Church(
            slug="journey",
            name="The Journey Church",
            city="Jackson, MO",
            palette_key="journey",
            accent_hex="#485B38",
            logo_reversed_path="img/journey-logo-white.png",
            app_name="The Journey Church",
            app_domain="app.thejourneychurchsemo.com",
        )
        riverbend = Church(
            slug="riverbend",
            name="Riverbend Fellowship",
            city="Aurora, IL",
            palette_key="between-sundays",
        )
        closed = Church(
            slug="closed", name="Closed Church", palette_key="journey", is_active=False
        )
        _db.session.add_all([journey, riverbend, closed])
        _db.session.flush()

        def make(church, email, name, role, active=True, verified=True):
            u = User(
                church_id=church.id,
                email=email,
                name=name,
                role=role,
                is_active_account=active,
            )
            u.set_password(PASSWORD)
            # These stand in for accounts a staff member created, which are
            # verified on creation. `email_verified_at` is fail-closed, so a
            # fixture that skips this is locked out, which is the intended
            # behaviour rather than an inconvenience to work around.
            if verified:
                u.mark_verified()
            u.accept_community()
            return u

        _db.session.add_all(
            [
                make(journey, "pastor@journeychurchsemo.com", "Pastor Reed", "staff"),
                make(journey, "leader@journeychurchsemo.com", "Dana Webb", "leader"),
                make(journey, "member@journeychurchsemo.com", "Alicia Romero", "member"),
                make(journey, "gone@journeychurchsemo.com", "Former Staff", "staff", active=False),
                # The same address at a different church. Proves the uniqueness
                # constraint is scoped per tenant rather than globally.
                make(riverbend, "pastor@journeychurchsemo.com", "Other Pastor", "staff"),
            ]
        )
        _db.session.commit()
    finally:
        ctx.pop()

    yield app

    ctx.push()
    _db.session.remove()
    _db.drop_all()
    ctx.pop()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    """An application context for tests that query directly.

    Careful: this holds one application context open for the whole test, so
    every request the test client makes reuses the same `g`. Flask-Login
    caches the signed-in user there, which means a test using *two* clients
    will find the second one inheriting the first one's identity. Any test
    about sessions across clients should skip this fixture and open its own
    `app.app_context()` around the queries it needs.
    """
    with app.app_context():
        yield _db


@pytest.fixture
def sign_in(client):
    """Sign a user in. Defaults to Journey's host."""

    def _sign_in(email, password=PASSWORD, host=JOURNEY_HOST, follow=True):
        return client.post(
            "/auth/login",
            data={"email": email, "password": password},
            headers={"Host": host},
            follow_redirects=follow,
        )

    return _sign_in


@pytest.fixture
def staff(client, sign_in):
    sign_in("pastor@journeychurchsemo.com")
    return client


@pytest.fixture
def leader(client, sign_in):
    sign_in("leader@journeychurchsemo.com")
    return client


@pytest.fixture
def member(client, sign_in):
    sign_in("member@journeychurchsemo.com")
    return client


# The policy the engine ran under until 2026-12-09, kept here so the engine
# stays exercised while the live feature is switched off.
WAS_LIVE = {
    "visitor": {"stuck_after": 30, "stuck_needs_silence": False},
    "member": {"stuck_after": 30, "stuck_needs_silence": True},
}


@pytest.fixture
def stuck_on(monkeypatch):
    """Run the engine against a policy, whatever the live one says.

    The stuck list was switched off on 2026-12-09 while a better way of
    spotting who needs attention is designed. Every test below would have
    become vacuous or been deleted, and the engine is the expensive part: the
    boundary arithmetic and the sweep that keeps the SQL and the Python
    property agreeing have each cost a day already.

    So the engine tests now supply their own policy and keep proving it
    works. `TestTheFeatureIsSwitchedOff` in test_stuck.py is the one place
    that asserts what the live policy currently is. When the replacement
    lands, this fixture is what it should be built against.

    Lives in conftest rather than in test_stuck.py because test_dashboard.py
    needs the same policy, and two copies of a patch list that has to name
    every module holding a stale `stuck_enabled` is how one of them gets
    missed.
    """
    import dataclasses
    from types import SimpleNamespace

    from app import stages as stages_module
    from app.blueprints import people as people_module
    from app.blueprints import shell as shell_module
    from app.models import person as person_module

    patched = {
        code: dataclasses.replace(stage, **WAS_LIVE.get(code, {}))
        for code, stage in stages_module.STAGE_BY_CODE.items()
    }
    flagging = tuple(s for s in patched.values() if s.stuck_after is not None)

    monkeypatch.setattr(stages_module, "STAGE_BY_CODE", patched)
    monkeypatch.setattr(person_module, "STAGE_BY_CODE", patched)
    monkeypatch.setattr(stages_module, "FLAGGING_STAGES", flagging)
    monkeypatch.setattr(stages_module, "stuck_enabled", True)
    # Both blueprints did `from app.stages import stuck_enabled`, so they hold
    # their own copy of the flag and the module patch above does not reach
    # them. Missing these two is how the screens would go on 404ing while the
    # engine tests passed.
    monkeypatch.setattr(people_module, "stuck_enabled", True)
    monkeypatch.setattr(shell_module, "stuck_enabled", True)
    return SimpleNamespace(by_code=patched, flagging=flagging)
