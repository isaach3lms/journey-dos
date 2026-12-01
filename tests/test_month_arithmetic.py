"""Stepping a month forward across a year boundary.

**The incident.** 2026-12-01, found while fixing something else. The roster
PDF and the volunteer report both returned 500 all day, for everybody, with
`ValueError: month must be in 1..12`.

`_month_start(day, back)` subtracts `back` months. The backward wrap past
January was written from the start. The forward wrap past December was not,
and `trend_for` passes `back=-1` to get the exclusive end of the month in
progress. In December that asks for month 13.

So the function worked for eleven months of the year and took two reports down
for the twelfth. It had been latent since the feature was written and went off
at midnight on the 1st.

**Why nothing caught it.** This is the second time this class of failure has
cost this project a day, which is why it has a file to itself:

  * The tests that pin a date pinned one in a month where it works. A fixed
    date is not the same as a considered one.
  * The tests that pin nothing read the real clock, so they agreed with the
    bug until the clock disagreed. They were green yesterday and red today
    without a line of code changing.

Every test here names its dates. None of them reads the clock, so this file
gives the same answer on the 1st of December as on the 14th of June, which is
the only way a calendar bug stays fixed.
"""

from datetime import date

import pytest

from app.volunteers import _month_start


class TestSteppingBackward:
    """Already worked. Here so the fix cannot break what it was built on."""

    def test_no_step_is_the_first_of_this_month(self):
        assert _month_start(date(2026, 6, 14)) == date(2026, 6, 1)

    def test_one_month_back(self):
        assert _month_start(date(2026, 6, 14), 1) == date(2026, 5, 1)

    def test_back_across_a_year_boundary(self):
        assert _month_start(date(2026, 1, 15), 1) == date(2025, 12, 1)

    def test_back_more_than_a_year(self):
        assert _month_start(date(2026, 1, 15), 13) == date(2024, 12, 1)

    def test_back_several_years(self):
        assert _month_start(date(2026, 3, 9), 27) == date(2023, 12, 1)


class TestSteppingForward:
    """The half that was missing. `trend_for` asks for this on every call."""

    def test_one_month_forward_inside_a_year(self):
        assert _month_start(date(2026, 6, 14), -1) == date(2026, 7, 1)

    def test_one_month_forward_from_december(self):
        """The exact call that broke it: December, stepping forward one, which
        asked for month 13."""
        assert _month_start(date(2026, 12, 1), -1) == date(2027, 1, 1)

    def test_from_the_end_of_december(self):
        """The bug lasted the whole month, not just the 1st."""
        assert _month_start(date(2026, 12, 31), -1) == date(2027, 1, 1)

    def test_forward_more_than_a_year(self):
        assert _month_start(date(2026, 12, 1), -13) == date(2028, 1, 1)

    def test_forward_from_november_does_not_wrap(self):
        """The month either side of the boundary, so an off-by-one in the
        wrap shows up as a wrong answer rather than no answer."""
        assert _month_start(date(2026, 11, 1), -1) == date(2026, 12, 1)


class TestEveryMonthOfTheYear:
    """The property, rather than the cases somebody thought of.

    A calendar bug that only appears in one month is exactly the thing a
    handful of hand-picked dates misses, and picking those dates is what
    failed here the first time."""

    @pytest.mark.parametrize("month", range(1, 13))
    def test_stepping_forward_one_month_always_lands_somewhere_real(self, month):
        result = _month_start(date(2026, month, 1), -1)

        assert result.day == 1
        if month == 12:
            assert (result.year, result.month) == (2027, 1)
        else:
            assert (result.year, result.month) == (2026, month + 1)

    @pytest.mark.parametrize("month", range(1, 13))
    def test_stepping_back_one_month_always_lands_somewhere_real(self, month):
        result = _month_start(date(2026, month, 1), 1)

        assert result.day == 1
        if month == 1:
            assert (result.year, result.month) == (2025, 12)
        else:
            assert (result.year, result.month) == (2026, month - 1)

    @pytest.mark.parametrize("month", range(1, 13))
    def test_the_window_for_any_month_is_the_whole_month(self, month):
        """What `trend_for` actually builds: a start and an exclusive end.
        The end must be the first of the following month for all twelve."""
        day = date(2026, month, 15)

        start = _month_start(day)
        end = _month_start(day, -1)

        assert start < end
        assert start.day == end.day == 1
        months_apart = (end.year - start.year) * 12 + (end.month - start.month)
        assert months_apart == 1


class TestTheReportItself:
    """The unit tests above would pass against a function nothing calls in
    December. This is the trend, with December pinned."""

    def test_the_trend_builds_in_december(self, db):
        """The call that raised. December is passed explicitly, so this test
        means the same thing in June."""
        from app.models import Church
        from app.volunteers import trend_for

        church = db.session.scalar(db.select(Church).where(Church.slug == "journey"))

        months = trend_for(church, today=date(2026, 12, 1))

        assert months, "the trend came back empty"
        assert months[-1].month == 12

    @pytest.mark.parametrize("month", range(1, 13))
    def test_the_trend_builds_in_every_month(self, db, month):
        from app.models import Church
        from app.volunteers import trend_for

        church = db.session.scalar(db.select(Church).where(Church.slug == "journey"))

        months = trend_for(church, today=date(2026, month, 15))

        assert months[-1].month == month

    def test_the_roster_report_downloads_in_december(self, db, staff,
                                                     monkeypatch):
        """End to end, through the route that returned 500 all day.

        The route takes no date: `trend_for` reads the church's local clock,
        which is exactly how this reached production without a failing test.
        So the clock is what gets pinned, and this test means the same thing
        in June as it does today."""
        import datetime as dt

        import app.timeutil as timeutil
        from tests.conftest import JOURNEY_HOST

        december = dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.timezone.utc)
        monkeypatch.setattr(timeutil, "now_local", lambda church: december)

        response = staff.get(
            "/people/report.pdf", headers={"Host": JOURNEY_HOST})

        assert response.status_code == 200
        assert response.mimetype == "application/pdf"
