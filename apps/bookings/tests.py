# -*- coding: utf-8 -*-
"""Tests for the bookings app.

This module tests the BookingPolicy and BookingEntry models including
policy creation, string representations, and exception class hierarchy,
as well as the bookings views.
"""

# Python imports
from datetime import datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

# Django imports
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange
from django.urls import reverse

# external imports
import pytest


class TestBookingPolicy:
    """Tests for the BookingPolicy model."""

    @pytest.fixture
    def booking_policy(self, db, role_trainee):
        """Create and return a basic BookingPolicy for testing.

        Args:
            db: pytest-django database fixture.
            role_trainee (Role): The role to use for for_role and booker_role.

        Returns:
            (BookingPolicy): A saved BookingPolicy named 'Test Policy'.

        """
        # external imports
        from bookings.models import BookingPolicy

        return BookingPolicy.objects.create(
            name="Test Policy",
            for_role=role_trainee,
            booker_role=role_trainee,
        )

    @pytest.mark.django_db
    def test_create_booking_policy(self, booking_policy):
        """Creating a BookingPolicy persists it to the database."""
        # external imports
        from bookings.models import BookingPolicy

        assert BookingPolicy.objects.filter(name="Test Policy").exists()

    @pytest.mark.django_db
    def test_default_weekdays_all_true(self, booking_policy):
        """All weekday fields default to True."""
        assert booking_policy.mondays is True
        assert booking_policy.tuesdays is True
        assert booking_policy.wednesdays is True
        assert booking_policy.thursdays is True
        assert booking_policy.fridays is True
        assert booking_policy.saturdays is True
        assert booking_policy.sundays is True

    @pytest.mark.django_db
    def test_default_start_end_times(self, booking_policy):
        """Default start_time is 09:00 and end_time is 18:00."""
        assert booking_policy.start_time == time(9, 0)
        assert booking_policy.end_time == time(18, 0)

    @pytest.mark.django_db
    def test_default_quantisation(self, booking_policy):
        """Default quantisation is 3 hours."""
        assert booking_policy.quantisation == timedelta(hours=3)

    @pytest.mark.django_db
    def test_default_use_shifts_true(self, booking_policy):
        """use_shifts defaults to True."""
        assert booking_policy.use_shifts is True

    @pytest.mark.django_db
    def test_admin_groups_policy_fields_into_tabs(self, client_superuser, booking_policy):
        """Display the complete policy form across the two tabs on add and edit."""
        for url in (
            reverse("admin:bookings_bookingpolicy_add"),
            reverse("admin:bookings_bookingpolicy_change", args=[booking_policy.pk]),
        ):
            response = client_superuser.get(url)

            assert response.status_code == 200
            details, days_and_times = response.context["adminform"]
            assert details.fields == ("name", "description", "for_role", "booker_role", "use_shifts")
            assert days_and_times.fields == (
                *booking_policy.weekdays,
                "start_time",
                "end_time",
                "quantisation",
                "immutable",
                "max_forward",
                "quota",
            )
            assert b'id="details-tab"' in response.content
            assert b'id="days-and-times-tab"' in response.content


class TestBookingExceptions:
    """Tests for the booking exception class hierarchy."""

    def test_booking_error_is_validation_error(self):
        """Verify that BookingError inherits from ValidationError."""
        # Django imports
        # Django imports
        from django.core.exceptions import ValidationError

        # external imports
        from bookings.models import BookingError

        err = BookingError("test error")
        assert isinstance(err, ValidationError)

    def test_policy_does_not_apply_is_booking_error(self):
        """Verify that PolicyDoesNotApply inherits from BookingError."""
        # external imports
        from bookings.models import BookingError, PolicyDoesNotApply

        err = PolicyDoesNotApply("not applicable")
        assert isinstance(err, BookingError)

    def test_policy_not_found_is_booking_error(self):
        """Verify that PolicyNotFound inherits from BookingError."""
        # external imports
        from bookings.models import BookingError, PolicyNotFound

        err = PolicyNotFound("not found")
        assert isinstance(err, BookingError)

    def test_user_booking_held_is_booking_error(self):
        """Verify that UserBookingHeld inherits from BookingError."""
        # external imports
        from bookings.models import BookingError, UserBookingHeld

        err = UserBookingHeld("user held")
        assert isinstance(err, BookingError)

    def test_admin_booking_held_is_booking_error(self):
        """Verify that AdminBookingHeld inherits from BookingError."""
        # external imports
        from bookings.models import AdminBookingHeld, BookingError

        err = AdminBookingHeld("admin held")
        assert isinstance(err, BookingError)


class TestBookingViews:
    """Integration tests for bookings app views."""

    @pytest.mark.django_db
    def test_calendar_view_requires_login(self, client, equipment):
        """Unauthenticated requests to CalendarView redirect to login."""
        url = reverse("bookings:equipment_calendar", kwargs={"equipment": equipment.pk, "date": 20240101})
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_calendar_view_returns_200(self, client_logged_in, equipment):
        """Verify that CalendarView returns 200 for an authenticated user."""
        url = reverse("bookings:equipment_calendar", kwargs={"equipment": equipment.pk, "date": 20240101})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_calendar_view_context_contains_equipment(self, client_logged_in, equipment):
        """Verify that CalendarView places the equipment object into context."""
        url = reverse("bookings:equipment_calendar", kwargs={"equipment": equipment.pk, "date": 20240101})
        response = client_logged_in.get(url)
        assert response.context["equipment"] == equipment

    @pytest.mark.django_db
    def test_all_calendar_view_requires_login(self, client):
        """Unauthenticated requests to AllCalendarView redirect to login."""
        url = reverse("bookings:all_equipment_calendar")
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_all_calendar_view_returns_200(self, client_logged_in, equipment):
        """Verify that AllCalendarView returns 200 for an authenticated user."""
        url = reverse("bookings:all_equipment_calendar")
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_category_calendar_populates_each_equipment(
        self,
        client_logged_in,
        equipment,
        role_trainee,
        shift,
    ):
        """The category calendar eagerly fills the table for every matching item."""
        # external imports
        from bookings.models import BookingPolicy

        policy = BookingPolicy.objects.create(
            name="Calendar policy",
            for_role=role_trainee,
            booker_role=role_trainee,
        )
        equipment.policies.add(policy)
        equipment.shifts.add(shift)
        url = reverse("bookings:equipment_calendar_cat", kwargs={"cat": equipment.category})

        with patch("bookings.views.CalTable.fill_entries", autospec=True, return_value=[]) as fill_entries:
            response = client_logged_in.get(url)

        assert response.status_code == 200
        fill_entries.assert_called_once()
        assert fill_entries.call_args.args[1] == equipment

    @pytest.mark.django_db
    def test_booking_records_view_requires_login(self, client):
        """Unauthenticated requests to BookingRecordsView redirect to login."""
        url = reverse("bookings:reporting")
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_booking_records_view_returns_200(self, client_logged_in):
        """Verify that BookingRecordsView returns 200 for an authenticated user."""
        url = reverse("bookings:reporting")
        response = client_logged_in.get(url)
        assert response.status_code == 200

    def test_rejected_booking_delete_returns_not_modified(self):
        """A policy-rejected booking deletion is not reported as successful."""
        # external imports
        from bookings.models import BookingError
        from bookings.views import BookingDialog

        user = Mock()
        equipment = Mock(category="characterisation")
        equipment.can_edit.return_value = False
        booking = Mock(user=user, equipment=equipment)
        booking.delete.side_effect = BookingError("Deletion is not permitted")
        view = BookingDialog()
        view.request = SimpleNamespace(GET={"booking": "42"}, user=user)

        with patch("bookings.views.models.BookingEntry.objects.get", return_value=booking):
            response = view.htmx_delete_booking(view.request)

        assert response.status_code == 304


class TestBookingEditor:
    """Exercise reassignment and confirmed bulk deletion through the booking editor."""

    @pytest.fixture
    def entries(self, equipment, regular_user):
        """Create historical bookings, including rows without a recorded booker."""
        # external imports
        from bookings.models import BookingEntry

        start = datetime(2024, 1, 1, 9, tzinfo=timezone.utc)
        return BookingEntry.objects.bulk_create(
            [
                BookingEntry(
                    equipment=equipment,
                    user=regular_user,
                    slot=DateTimeTZRange(start + timedelta(days=day), start + timedelta(days=day, hours=3)),
                    charge=38.0,
                    comment="Historical charge",
                )
                for day in range(3)
            ]
        )

    @pytest.fixture
    def search_url(self):
        """Return a search whose date range includes the first two bookings."""
        return reverse("bookings:edit_bookings", query={"from_date": "2024-01-01", "to_date": "2024-01-02"})

    def test_requires_login(self, client, search_url):
        """Redirect an anonymous visitor to the login page."""
        assert client.get(search_url).status_code == 302

    def test_rejects_regular_user(self, client_logged_in, search_url):
        """Reject an authenticated regular user on both request methods."""
        assert client_logged_in.get(search_url).status_code == 403
        for action in ("save", "review_delete", "confirm_delete"):
            assert client_logged_in.post(search_url, {"action": action}).status_code == 403

    def test_search_matches_groups_and_descendant_cost_centres(self, client_superuser, entries, cost_centre):
        """Use the report's group, equipment, user and cost-centre filtering."""
        # Django imports
        from django.contrib.auth.models import Group

        # external imports
        from bookings.models import BookingEntry
        from costings.models import CostCentre

        first, second, _ = entries
        groups = [Group.objects.create(name=name) for name in ("Group A", "Group B")]
        first.user.groups.add(*groups)
        child = CostCentre.objects.create(
            name="Subproject", short_name="SP", account_code="ACC002", parent=cost_centre
        )
        BookingEntry.objects.filter(pk=first.pk).update(cost_centre=child)
        filters = {
            "from_date": "2024-01-01",
            "to_date": "2024-01-02",
            "user": second.user_id,
            "user_group": [group.pk for group in groups],
            "equipment": first.equipment_id,
            "cost_centre": cost_centre.pk,
        }
        response = client_superuser.get(reverse("bookings:edit_bookings"), filters)
        assert response.status_code == 200
        assert list(response.context["page"]) == [first]

    def test_save_updates_assignments_for_matching_rows(
        self, client_superuser, search_url, entries, superuser, cost_centre
    ):
        """Update one row and preserve historical data and other bookings."""
        first, second, outside = entries
        response = client_superuser.get(search_url)
        assert response.status_code == 200
        assert list(response.context["page"]) == [first, second]
        assert b'id="bookings-0-user__textinput"' in response.content
        data = {
            "action": "save",
            "snapshot": response.context["snapshot"],
            "bookings-TOTAL_FORMS": "2",
            "bookings-INITIAL_FORMS": "2",
            "bookings-0-user": superuser.pk,
            "bookings-0-cost_centre": cost_centre.pk,
            "bookings-1-user": second.user_id,
            "bookings-1-cost_centre": "",
        }
        response = client_superuser.post(search_url, data)
        assert response.status_code == 302
        assert response.url == search_url

        first.refresh_from_db()
        assert first.user_id == superuser.pk
        assert first.cost_centre_id == cost_centre.pk
        assert first.booker_id is None
        assert first.charge == 38.0
        assert first.comment == "Historical charge"
        second.refresh_from_db()
        outside.refresh_from_db()
        assert second.user_id == outside.user_id
        assert second.cost_centre_id is None

        assert client_superuser.post(search_url, data).status_code == 409

    def test_delete_requires_confirmation_for_entire_selection(self, client_superuser, search_url, entries):
        """Delete exactly the selected matches after confirmation."""
        # external imports
        from bookings.models import BookingEntry

        first, second, outside = entries
        response = client_superuser.get(search_url)
        snapshot = response.context["snapshot"]
        assert b'form="delete-bookings"' in response.content
        response = client_superuser.post(
            search_url, {"action": "review_delete", "snapshot": snapshot, "delete_booking": [first.pk, outside.pk]}
        )
        assert response.status_code == 400
        response = client_superuser.post(
            search_url, {"action": "review_delete", "snapshot": snapshot, "delete_booking": [first.pk, second.pk]}
        )
        assert response.status_code == 200
        assert response.context["bookings"] == [first, second]
        data = {"action": "confirm_delete", "delete_token": response.context["token"]}
        response = client_superuser.post(search_url, data)
        assert response.status_code == 200
        assert response.context["form"].errors["confirm"]
        assert BookingEntry.objects.filter(pk__in=[first.pk, second.pk]).count() == 2

        response = client_superuser.post(search_url, {**data, "confirm": "on"})
        assert response.status_code == 302
        assert response.url == search_url
        assert not BookingEntry.objects.filter(pk__in=[first.pk, second.pk]).exists()
        outside.refresh_from_db()
        assert client_superuser.post(search_url, {**data, "confirm": "on"}).status_code == 409
