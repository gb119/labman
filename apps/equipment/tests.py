# -*- coding: utf-8 -*-
"""Tests for the equipment app.

This module tests the Location, Shift, and Equipment models including
hierarchical location structure, shift duration calculations, and equipment
properties such as bookability and URL generation, as well as the equipment views.
"""

# Python imports
from datetime import time, timedelta

# Django imports
from django.contrib.auth.models import Group
from django.urls import reverse

# external imports
import pytest


class TestLocation:
    """Tests for the Location model."""

    @pytest.mark.django_db
    def test_create_top_level_location(self, location):
        """Creating a top-level Location persists it without a parent."""
        # external imports
        from equipment.models import Location

        loc = Location.objects.get(name="Test Lab")
        assert loc.parent is None

    @pytest.mark.django_db
    def test_create_child_location(self, child_location, location):
        """Creating a child Location correctly links to its parent."""
        assert child_location.parent == location

    @pytest.mark.django_db
    def test_str_returns_name(self, location):
        """__str__ returns the location name."""
        assert str(location) == "Test Lab"

    @pytest.mark.django_db
    def test_url_property(self, location):
        """Verify that url property returns the correct detail URL."""
        expected = f"/equipment/location_detail/{location.pk}/"
        assert location.url == expected

    @pytest.mark.django_db
    def test_children_includes_descendants(self, location, child_location):
        """Verify that children property returns descendants including self."""
        children = list(location.children)
        assert child_location in children

    @pytest.mark.django_db
    def test_all_parents_includes_self_and_parent(self, child_location, location):
        """all_parents includes self and all ancestors."""
        parents = list(child_location.all_parents)
        assert location in parents
        assert child_location in parents

    @pytest.mark.django_db
    def test_unique_name_constraint(self, location):
        """Creating a second Location with the same name raises an error."""
        # Django imports
        from django.db import IntegrityError

        # external imports
        from equipment.models import Location

        with pytest.raises(IntegrityError):
            Location.objects.create(name="Test Lab")


class TestShift:
    """Tests for the Shift model."""

    @pytest.mark.django_db
    def test_create_shift(self, shift):
        """Creating a Shift persists it to the database."""
        # external imports
        from equipment.models import Shift

        assert Shift.objects.filter(name="Day Shift").exists()

    @pytest.mark.django_db
    def test_str_representation(self, shift):
        """__str__ returns name with start and end times."""
        assert "Day Shift" in str(shift)
        assert "09:00:00" in str(shift)
        assert "17:00:00" in str(shift)

    @pytest.mark.django_db
    def test_duration_standard_shift(self, shift):
        """Verify that duration returns 8 hours for a 09:00–17:00 shift."""
        assert shift.duration == timedelta(hours=8)

    @pytest.mark.django_db
    def test_duration_midnight_crossing_shift(self, db):
        """Verify that duration handles shifts that cross midnight correctly."""
        # external imports
        from equipment.models import Shift

        night_shift = Shift.objects.create(name="Night Shift", start_time=time(22, 0), end_time=time(6, 0))
        assert night_shift.duration == timedelta(hours=8)


class TestEquipment:
    """Tests for the Equipment model."""

    @pytest.mark.django_db
    def test_create_equipment(self, equipment):
        """Creating Equipment persists it to the database."""
        # external imports
        from equipment.models import Equipment

        assert Equipment.objects.filter(name="Test Instrument").exists()

    @pytest.mark.django_db
    def test_str_returns_name(self, equipment):
        """__str__ returns the equipment name."""
        assert str(equipment) == "Test Instrument"

    @pytest.mark.django_db
    def test_url_property(self, equipment):
        """Verify that url property returns the correct detail URL."""
        expected = f"/equipment/equipment_detail/{equipment.pk}/"
        assert equipment.url == expected

    @pytest.mark.django_db
    def test_not_bookable_without_policies(self, equipment):
        """Verify that bookable returns False when no booking policies are defined."""
        assert equipment.bookable is False

    @pytest.mark.django_db
    def test_not_bookable_when_offline(self, equipment, db):
        """Verify that bookable returns False when equipment is marked offline."""
        # external imports
        from accounts.models import Role
        from bookings.models import BookingPolicy

        role, _ = Role.objects.get_or_create(name="Trainee", defaults={"level": 0})
        policy = BookingPolicy.objects.create(name="Test Policy", for_role=role, booker_role=role)
        equipment.policies.add(policy)
        equipment.offline = True
        equipment.save()
        assert equipment.bookable is False

    @pytest.mark.django_db
    def test_bookable_with_policy_and_online(self, equipment, db):
        """Verify that bookable returns True when policies exist and equipment is online."""
        # external imports
        from accounts.models import Role
        from bookings.models import BookingPolicy

        role, _ = Role.objects.get_or_create(name="Trainee", defaults={"level": 0})
        policy = BookingPolicy.objects.create(name="Test Policy 2", for_role=role, booker_role=role)
        equipment.policies.add(policy)
        assert equipment.bookable is True

    @pytest.mark.django_db
    def test_schedule_url(self, equipment):
        """Verify that schedule property returns a URL containing the equipment pk."""
        assert str(equipment.pk) in equipment.schedule
        assert "/bookings/cal/" in equipment.schedule


@pytest.mark.django_db
def test_location_admin_uses_details_and_resource_tabs(client, superuser, location):
    """Render Location details and each resource panel on add and edit."""
    client.force_login(superuser)

    for url in (
        reverse("admin:equipment_location_add"),
        reverse("admin:equipment_location_change", args=[location.pk]),
    ):
        response = client.get(url)

        assert response.status_code == 200
        adminform = response.context["adminform"]
        details, resources = adminform
        assert details.fields == ("name", "description", "parent")
        assert resources.fields == ("photos", "pages", "files")
        assert adminform.form.fields["files"].label == "Documents"
        html = response.content.decode()
        assert 'id="details-tab"' in html
        assert 'id="resources-tab"' in html
        assert html.count('<details class="field-accordion border rounded mb-3">') == 3
        assert "js/admin-sortedm2m.js" in html


@pytest.mark.django_db
def test_equipment_admin_wraps_each_resource_field(client, superuser, equipment):
    """Render each sorted Resources widget in its own collapsible panel."""
    client.force_login(superuser)

    for url in (
        reverse("admin:equipment_equipment_add"),
        reverse("admin:equipment_equipment_change", args=[equipment.pk]),
    ):
        response = client.get(url)

        assert response.status_code == 200
        html = response.content.decode()
        resources = html.split('id="resources-tab"', 1)[1].split('id="shifts-tab"', 1)[0]
        closed_panel = '<details class="field-accordion border rounded mb-3">'
        panels = [panel.split("</details>", 1)[0] for panel in resources.split(closed_panel)[1:]]
        assert len(panels) == 3
        for field, panel in zip(("photos", "pages", "files"), panels, strict=True):
            assert f'id="add_id_{field}"' in panel
        assert "js/admin-sortedm2m.js" in html


class TestEquipmentViews:
    """Integration tests for equipment app views."""

    @pytest.mark.django_db
    def test_equipment_detail_view_requires_login(self, client, equipment):
        """Unauthenticated requests to EquipmentDetailView redirect to login."""
        url = reverse("equipment:equipment_detail", kwargs={"pk": equipment.pk})
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_equipment_detail_view_returns_200(self, client_logged_in, equipment):
        """Verify that EquipmentDetailView returns 200 for an authenticated user."""
        url = reverse("equipment:equipment_detail", kwargs={"pk": equipment.pk})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_equipment_detail_view_context_contains_equipment(self, client_logged_in, equipment):
        """Verify that EquipmentDetailView places the equipment object into context."""
        url = reverse("equipment:equipment_detail", kwargs={"pk": equipment.pk})
        response = client_logged_in.get(url)
        assert response.context["equipment"] == equipment

    @pytest.mark.django_db
    def test_location_detail_view_requires_login(self, client, location):
        """Unauthenticated requests to LocationDetailView redirect to login."""
        url = reverse("equipment:location_detail", kwargs={"pk": location.pk})
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_location_detail_view_returns_200(self, client_logged_in, location):
        """Verify that LocationDetailView returns 200 for an authenticated user."""
        url = reverse("equipment:location_detail", kwargs={"pk": location.pk})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_model_list_view_requires_login(self, client):
        """Unauthenticated requests to ModelListView redirect to login."""
        url = reverse("equipment:lists")
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_model_list_view_returns_200(self, client_logged_in):
        """Verify that ModelListView returns 200 for an authenticated user."""
        url = reverse("equipment:lists")
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_toggle_account_active_requires_superuser(self, client_logged_in, regular_user):
        """Verify that ToggleAccountActiveView redirects non-superusers."""
        url = reverse("equipment:toggle_account_active", kwargs={"pk": regular_user.pk})
        response = client_logged_in.post(url)
        assert response.status_code in (302, 301, 403)

    @pytest.mark.django_db
    def test_toggle_account_active_toggles_flag(self, client_superuser, regular_user):
        """Verify that ToggleAccountActiveView toggles the is_active flag for superusers."""
        url = reverse("equipment:toggle_account_active", kwargs={"pk": regular_user.pk})
        original_active = regular_user.is_active
        response = client_superuser.post(url)
        regular_user.refresh_from_db()
        assert regular_user.is_active is not original_active
        assert response["HX-Trigger-After-Swap"] == "refreshAccountList"

    @pytest.mark.django_db
    def test_account_list_filters_apply_to_open_and_collapsed_groups(
        self, client_logged_in, regular_user, superuser, research_group, cost_centre
    ):
        """Combine the filters and keep them when opening another account group."""
        # external imports
        from accounts.models import Account
        from costings.models import CostCentre

        academic = Group.objects.create(name="Academic")
        staff = Group.objects.create(name="Staff")
        other_centre = CostCentre.objects.create(name="Other cost centre", short_name="OC", account_code="ACC002")
        regular_user.manager = superuser
        regular_user.save(update_fields=["manager"])
        regular_user.groups.add(academic)
        regular_user.project.add(other_centre, cost_centre)

        matching = Account.objects.create(username="matching-staff", manager=superuser, research_group=research_group)
        inactive = Account.objects.create(
            username="inactive-staff", manager=superuser, research_group=research_group, is_active=False
        )
        wrong_manager = Account.objects.create(username="wrong-manager", research_group=research_group)
        wrong_group = Account.objects.create(username="wrong-group", manager=superuser)
        wrong_project = Account.objects.create(
            username="wrong-project", manager=superuser, research_group=research_group
        )
        for account in (matching, inactive, wrong_manager, wrong_group, wrong_project):
            account.groups.add(staff)
        for account in (matching, inactive, wrong_manager, wrong_group):
            account.project.add(cost_centre)

        url = reverse("equipment:lists")
        filters = {
            "is_active": "true",
            "manager": superuser.pk,
            "project": cost_centre.pk,
            "research_group": research_group.pk,
        }
        response = client_logged_in.get(url, filters, HTTP_HX_REQUEST="true", HTTP_HX_TRIGGER="accounts-tab")
        assert response.context["accounts"] == {"Academic": 1, "Staff": 1}
        assert list(response.context["account_list"]) == [regular_user]
        group_url = reverse("accounts:list_accounts_by_group", args=["Staff"])
        assert f"{group_url}?is_active=true&amp;manager={superuser.pk}".encode() in response.content
        response = client_logged_in.get(group_url, filters, HTTP_HX_REQUEST="true")
        assert list(response.context["account_list"]) == [matching]

        response = client_logged_in.get(
            url, {**filters, "open_group": "Staff"}, HTTP_HX_REQUEST="true", HTTP_HX_TARGET="accounts"
        )
        assert response.context["open_account_group"] == "Staff"
        assert list(response.context["account_list"]) == [matching]

        response = client_logged_in.get(
            url, {**filters, "is_active": "false"}, HTTP_HX_REQUEST="true", HTTP_HX_TARGET="accounts"
        )
        assert response.context["accounts"] == {"Staff": 1}
        assert list(response.context["account_list"]) == [inactive]

    @pytest.mark.django_db
    def test_account_list_filters_handle_invalid_and_empty_results(self, client_logged_in, regular_user):
        """Show filter errors and retain an empty state for valid searches without matches."""
        regular_user.groups.add(Group.objects.create(name="Academic"))
        url = reverse("equipment:lists")
        response = client_logged_in.get(url, {"is_active": "false"}, HTTP_HX_REQUEST="true", HTTP_HX_TARGET="accounts")
        assert b"No accounts match the filters." in response.content
        assert not response.context["accounts"]

        response = client_logged_in.get(url, {"manager": "invalid"}, HTTP_HX_REQUEST="true", HTTP_HX_TARGET="accounts")
        assert response.context["account_filter_form"].has_error("manager", "invalid_choice")
        assert not response.context["accounts"]

        response = client_logged_in.get(url, HTTP_HX_REQUEST="true", HTTP_HX_TARGET="accounts")
        assert response.context["accounts"] == {"Academic": 1}
        assert list(response.context["account_list"]) == [regular_user]

    @pytest.mark.django_db
    def test_sign_off_view_requires_login(self, client, equipment):
        """Verify that SignOffFormSetView redirects unauthenticated users to login."""
        url = reverse("equipment:sign-off", kwargs={"equipment": equipment.pk})
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_sign_off_view_returns_200_for_authenticated_user(self, client_logged_in, equipment):
        """Verify that SignOffFormSetView returns 200 for an authenticated user."""
        url = reverse("equipment:sign-off", kwargs={"equipment": equipment.pk})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_userlist_new_view_requires_login(self, client, equipment):
        """Verify that UserlisttDialog (new) redirects unauthenticated users to login."""
        url = reverse("equipment:userlist_new", kwargs={"equipment": equipment.pk})
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_userlist_new_view_returns_200_for_authenticated_user(self, client_logged_in, equipment):
        """Verify that UserlisttDialog (new) returns 200 for an authenticated user."""
        url = reverse("equipment:userlist_new", kwargs={"equipment": equipment.pk})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_equipment_edit_view_requires_login(self, client, equipment):
        """Verify that EquipmentDialog (edit) redirects unauthenticated users to login."""
        url = reverse("equipment:edit_equipment", kwargs={"pk": equipment.pk})
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_equipment_edit_view_forbids_ordinary_user(self, client_logged_in, equipment):
        """Verify that EquipmentDialog forbids an ordinary authenticated user."""
        url = reverse("equipment:edit_equipment", kwargs={"pk": equipment.pk})
        response = client_logged_in.get(url)
        assert response.status_code == 403

    @pytest.mark.django_db
    def test_equipment_edit_view_returns_200_for_academic_user(self, client_logged_in, equipment, regular_user):
        """Verify that EquipmentDialog permits an authenticated Academic user."""
        academic, _ = Group.objects.get_or_create(name="Academic")
        regular_user.groups.add(academic)
        url = reverse("equipment:edit_equipment", kwargs={"pk": equipment.pk})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_location_detail_view_context_contains_location(self, client_logged_in, location):
        """Verify that LocationDetailView places the location object into the template context."""
        url = reverse("equipment:location_detail", kwargs={"pk": location.pk})
        response = client_logged_in.get(url)
        assert response.status_code == 200
        assert response.context["location"] == location

    @pytest.mark.django_db
    def test_location_detail_htmx_location_tab_returns_200(self, client_logged_in, location):
        """The location-specific HTMX context handler returns its context."""
        url = reverse("equipment:location_detail", kwargs={"pk": location.pk})

        response = client_logged_in.get(
            url,
            HTTP_HX_REQUEST="true",
            HTTP_HX_TRIGGER_NAME="locationtab",
        )

        assert response.status_code == 200
        assert response.context["location"] == location

    @pytest.mark.django_db
    def test_equipment_detail_htmx_tab_returns_200(self, client_logged_in, equipment):
        """Verify that EquipmentDetailView returns 200 for an HTMX request with a tab trigger."""
        url = reverse("equipment:equipment_detail", kwargs={"pk": equipment.pk})
        response = client_logged_in.get(
            url,
            HTTP_HX_REQUEST="true",
            HTTP_HX_TRIGGER_NAME="signofftab",
        )
        assert response.status_code == 200
