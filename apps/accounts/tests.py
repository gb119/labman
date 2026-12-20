#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the accounts app.

This module tests the Account, ResearchGroup, and Role models including
string representations, computed properties, and manager behaviour, as well
as the accounts views.
"""

# Python imports
import json

# Django imports
from django.contrib.auth.models import Group
from django.urls import reverse

# external imports
import pytest
from tablib import Dataset


class TestUserResource:
    """Tests for importing Account objects."""

    @pytest.mark.django_db
    @pytest.mark.parametrize("is_active", [False, "False", 0, "0"])
    def test_import_preserves_explicit_false_is_active(self, is_active):
        """An explicitly false is_active value imports an inactive account."""
        # external imports
        from accounts.models import Account
        from accounts.resource import UserResource

        dataset = Dataset(
            ["inactive", "Inactive", "Account", is_active],
            headers=["username", "first_name", "last_name", "is_active"],
        )

        UserResource().import_data(dataset, raise_errors=True)

        assert Account.objects.get(username="inactive").is_active is False

    @pytest.mark.django_db
    @pytest.mark.parametrize("include_blank_column", [False, True])
    def test_import_defaults_is_active_to_true(self, include_blank_column):
        """A missing or blank is_active value imports an active account."""
        # external imports
        from accounts.models import Account
        from accounts.resource import UserResource

        Account.objects.create(username="active", is_active=False)
        headers = ["username", "first_name", "last_name"]
        row = ["active", "Active", "Account"]
        if include_blank_column:
            headers.append("is_active")
            row.append("")
        dataset = Dataset(row, headers=headers)

        UserResource().import_data(dataset, raise_errors=True)

        assert Account.objects.get(username="active").is_active is True


class TestResearchGroup:
    """Tests for the ResearchGroup model."""

    @pytest.mark.django_db
    def test_create_research_group(self, research_group):
        """Creating a ResearchGroup persists it to the database."""
        # external imports
        from accounts.models import ResearchGroup

        assert ResearchGroup.objects.filter(code="TEST").exists()

    @pytest.mark.django_db
    def test_str_returns_name(self, research_group):
        """__str__ returns the group name."""
        assert str(research_group) == "Test Group"

    @pytest.mark.django_db
    def test_code_saved_uppercase(self):
        """Verify that ResearchGroup code is converted to uppercase on save."""
        # external imports
        from accounts.models import ResearchGroup

        group = ResearchGroup.objects.create(code="lower", name="Lowercase Code Group")
        assert group.code == "LOWER"

    @pytest.mark.django_db
    def test_unique_name_constraint(self, research_group):
        """Creating a second ResearchGroup with the same name raises an error."""
        # Django imports
        from django.db import IntegrityError

        # external imports
        from accounts.models import ResearchGroup

        with pytest.raises(IntegrityError):
            ResearchGroup.objects.create(code="TST2", name="Test Group")


class TestAccount:
    """Tests for the Account model."""

    @pytest.mark.django_db
    def test_create_regular_user(self, regular_user):
        """Creating a regular user persists it to the database."""
        # external imports
        from accounts.models import Account

        assert Account.objects.filter(username="testuser").exists()

    @pytest.mark.django_db
    def test_str_representation(self, regular_user):
        """__str__ returns 'LastName, FirstName (username)'."""
        assert str(regular_user) == "User, Test (testuser)"

    @pytest.mark.django_db
    def test_display_name(self, regular_user):
        """display_name returns 'FirstName LastName'."""
        assert regular_user.display_name == "Test User"

    @pytest.mark.django_db
    def test_initials_from_email_with_dots(self):
        """Verify that initials are derived from dot-separated email username."""
        # external imports
        from accounts.models import Account

        user = Account.objects.create_user(
            username="j.smith",
            email="j.smith@example.com",
            password="pw",
            first_name="John",
            last_name="Smith",
        )
        assert user.initials == "JS"

    @pytest.mark.django_db
    def test_initials_from_name_without_dots(self):
        """Verify that initials fall back to first/last name when email has no dots."""
        # external imports
        from accounts.models import Account

        user = Account.objects.create_user(
            username="jsmith",
            email="jsmith@example.com",
            password="pw",
            first_name="John",
            last_name="Smith",
        )
        assert user.initials == "JS"

    @pytest.mark.django_db
    def test_is_supervisor_false_when_no_managed_accounts(self, regular_user):
        """is_supervisor returns False when the account manages no other accounts."""
        assert regular_user.is_supervisor is False

    @pytest.mark.django_db
    def test_is_supervisor_true_when_managing(self, regular_user, superuser):
        """is_supervisor returns True when the account manages at least one other."""
        # external imports
        from accounts.models import Account

        Account.objects.filter(pk=regular_user.pk).update(manager=superuser)
        superuser.refresh_from_db()
        assert superuser.is_supervisor is True

    @pytest.mark.django_db
    def test_is_member_with_group_name(self, regular_user):
        """is_member returns True when user belongs to the named group."""
        group = Group.objects.create(name="Testers")
        regular_user.groups.add(group)
        assert regular_user.is_member("Testers") is True

    @pytest.mark.django_db
    def test_is_member_false_when_not_in_group(self, regular_user):
        """is_member returns False when user does not belong to the named group."""
        assert regular_user.is_member("NonExistent") is False

    @pytest.mark.django_db
    def test_active_manager_returns_only_active(self, regular_user):
        """Verify that ActiveUsersManager returns only active users."""
        # external imports
        from accounts.models import Account

        inactive = Account.objects.create_user(
            username="inactive",
            email="inactive@example.com",
            password="pw",
            first_name="Inactive",
            last_name="User",
            is_active=False,
        )
        active_users = Account.active.all()
        assert regular_user in active_users
        assert inactive not in active_users

    @pytest.mark.django_db
    def test_default_project_none_when_no_projects(self, regular_user):
        """default_project returns None when no projects are assigned."""
        assert regular_user.default_project is None

    @pytest.mark.django_db
    def test_primary_project_returns_first(self, regular_user, cost_centre):
        """primary_project returns the first assigned cost centre."""
        regular_user.project.add(cost_centre)
        assert regular_user.primary_project == cost_centre


class TestRole:
    """Tests for the Role model."""

    @pytest.mark.django_db
    def test_create_role(self, role_trainee):
        """Creating a Role persists it to the database."""
        # external imports
        from accounts.models import Role

        assert Role.objects.filter(name="Trainee").exists()

    @pytest.mark.django_db
    def test_str_returns_name(self, role_trainee):
        """__str__ returns the role name."""
        assert str(role_trainee) == "Trainee"

    @pytest.mark.django_db
    def test_trainee_classproperty(self, role_trainee):
        """Role.trainee classproperty returns the level-0 role."""
        # external imports
        from accounts.models import Role

        assert Role.trainee == role_trainee

    @pytest.mark.django_db
    def test_user_classproperty(self, role_user):
        """Role.user classproperty returns the level-100 role."""
        # external imports
        from accounts.models import Role

        assert Role.user == role_user


class TestAccountViews:
    """Integration tests for accounts app views."""

    @pytest.mark.django_db
    def test_userlist_autocomplete_filters_by_equipment(self, client_logged_in, regular_user, equipment, role_user):
        """Return matching users listed for the forwarded equipment."""
        equipment.userlist.create(user=regular_user, role=role_user)
        url = reverse("accounts:userlist_complete")
        query = {"q": regular_user.username, "forward": json.dumps({"equipment": equipment.pk})}

        response = client_logged_in.get(url, query)
        assert response.status_code == 200
        assert [str(option["id"]) for option in response.json()["results"]] == [str(regular_user.pk)]

        query["forward"] = json.dumps({"equipment": equipment.pk + 1})
        assert client_logged_in.get(url, query).json()["results"] == []

    @pytest.mark.django_db
    def test_local_password_login(self, client, regular_user):
        """Authenticate an active account using its local password."""
        regular_user.set_password("local-test-password")
        regular_user.save(update_fields=["password"])
        credentials = {"username": regular_user.username, "password": "local-test-password"}

        assert client.login(**credentials)
        client.logout()
        regular_user.is_active = False
        regular_user.save(update_fields=["is_active"])
        assert not client.login(**credentials)

    @pytest.mark.django_db
    def test_my_account_view_requires_login(self, client):
        """Unauthenticated requests to MyAccountView redirect to login."""
        url = reverse("accounts:my_account")
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_my_account_view_returns_200_for_authenticated_user(self, client_logged_in):
        """Verify that MyAccountView returns 200 for an authenticated user."""
        url = reverse("accounts:my_account")
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_my_account_view_context_contains_account(self, client_logged_in, regular_user):
        """Verify that MyAccountView places the current user's account into context."""
        url = reverse("accounts:my_account")
        response = client_logged_in.get(url)
        assert response.context["account"] == regular_user

    @pytest.mark.django_db
    def test_user_account_view_requires_login(self, client, regular_user):
        """Unauthenticated requests to UserAccountView redirect to login."""
        url = reverse("accounts:user_account", kwargs={"username": regular_user.username})
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_user_account_view_returns_200(self, client_logged_in, regular_user):
        """Verify that UserAccountView returns 200 for an authenticated user."""
        url = reverse("accounts:user_account", kwargs={"username": regular_user.username})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_user_account_view_context_contains_account(self, client_logged_in, regular_user):
        """Verify that UserAccountView places the requested account into context."""
        url = reverse("accounts:user_account", kwargs={"username": regular_user.username})
        response = client_logged_in.get(url)
        assert response.context["account"] == regular_user

    @pytest.mark.django_db
    def test_account_list_by_group_view_requires_login(self, client):
        """Unauthenticated requests to AccountListByGroupView redirect to login."""
        url = reverse("accounts:list_accounts_by_group", kwargs={"group": "Academic"})
        response = client.get(url)
        assert response.status_code in (302, 301)
        assert response["Location"].startswith(f"{reverse('core_login')}?")

    @pytest.mark.django_db
    def test_account_list_by_group_view_returns_200(self, client_logged_in):
        """Verify that AccountListByGroupView returns 200 for an authenticated user."""
        url = reverse("accounts:list_accounts_by_group", kwargs={"group": "Academic"})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_account_list_different_group_returns_200(self, client_logged_in):
        """Verify that AccountListByGroupView returns 200 for a 'Staff' group filter."""
        url = reverse("accounts:list_accounts_by_group", kwargs={"group": "Staff"})
        response = client_logged_in.get(url)
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_my_account_view_htmx_projects_tab(self, client_logged_in, regular_user):
        """Verify that MyAccountView returns 200 for the projecttab HTMX trigger."""
        url = reverse("accounts:my_account")
        response = client_logged_in.get(url, HTTP_HX_REQUEST="true", HTTP_HX_TRIGGER_NAME="projecttab")
        assert response.status_code == 200

    @pytest.mark.django_db
    def test_user_account_view_htmx_projects_tab(self, client_logged_in, regular_user):
        """Verify that UserAccountView returns 200 for the projecttab HTMX trigger."""
        url = reverse("accounts:user_account", kwargs={"username": regular_user.username})
        response = client_logged_in.get(url, HTTP_HX_REQUEST="true", HTTP_HX_TRIGGER_NAME="projecttab")
        assert response.status_code == 200


@pytest.mark.django_db
class TestUserProfileFieldDialog:
    """Integration tests for editing profile details from a dialog."""

    def test_superuser_can_edit_email(self, client_superuser, regular_user, superuser):
        """Validate the email and save it independently of the manager."""
        profile_url = reverse("accounts:user_account", args=[regular_user.username])
        url = reverse("accounts:edit_user_email", args=[regular_user.username])
        profile = client_superuser.get(profile_url)
        assert f'hx-get="{url}"'.encode() in profile.content
        dialog = client_superuser.get(url, HTTP_HX_REQUEST="true")
        assert dialog.context["form"]["email"].value() == regular_user.email
        assert b'name="manager"' not in dialog.content

        response = client_superuser.post(url, {"email": "invalid"}, HTTP_HX_REQUEST="true")
        assert response.context["form"].has_error("email", "invalid")
        assert response.context["form"].instance.email == regular_user.email

        email = "updated@example.com"
        response = client_superuser.post(url, {"email": email, "manager": superuser.pk}, HTTP_HX_REQUEST="true")
        assert response.status_code == 204
        assert response["HX-Refresh"] == "true"
        regular_user.refresh_from_db()
        assert regular_user.email == email
        assert regular_user.manager_id is None
        assert email.encode() in client_superuser.get(profile_url).content

    def test_superuser_can_set_and_clear_manager(self, client_superuser, regular_user, superuser):
        """Pick an existing manager and allow the assignment to be cleared."""
        profile_url = reverse("accounts:user_account", args=[regular_user.username])
        url = reverse("accounts:edit_user_manager", args=[regular_user.username])
        assert f'hx-get="{url}"'.encode() in client_superuser.get(profile_url).content
        dialog = client_superuser.get(url, HTTP_HX_REQUEST="true")
        assert b"No manager" in dialog.content
        assert b'name="email"' not in dialog.content

        response = client_superuser.post(url, {"manager": "invalid"}, HTTP_HX_REQUEST="true")
        assert response.context["form"].has_error("manager", "invalid_choice")

        original_email = regular_user.email
        response = client_superuser.post(
            url, {"manager": superuser.pk, "email": "other@example.com"}, HTTP_HX_REQUEST="true"
        )
        assert response.status_code == 204
        assert response["HX-Refresh"] == "true"
        regular_user.refresh_from_db()
        assert regular_user.manager == superuser
        assert regular_user.email == original_email
        assert superuser.display_name.encode() in client_superuser.get(profile_url).content

        response = client_superuser.post(url, {"manager": ""}, HTTP_HX_REQUEST="true")
        assert response.status_code == 204
        regular_user.refresh_from_db()
        assert regular_user.manager_id is None

    @pytest.mark.parametrize("field", ["email", "manager"])
    def test_staff_cannot_edit_their_own_details(self, client_logged_in, regular_user, field):
        """Keep the dialog and its submit endpoint restricted to superusers."""
        regular_user.is_staff = True
        regular_user.save(update_fields=["is_staff"])
        url = reverse(f"accounts:edit_user_{field}", args=[regular_user.username])
        profile_url = reverse("accounts:user_account", args=[regular_user.username])
        assert url.encode() not in client_logged_in.get(profile_url).content
        assert client_logged_in.get(url, HTTP_HX_REQUEST="true").status_code == 403
        assert client_logged_in.post(url, {field: ""}, HTTP_HX_REQUEST="true").status_code == 403


@pytest.mark.django_db
class TestProfileUserListEntries:
    """Integration tests for managing equipment entries from a profile."""

    def test_superuser_can_create_edit_and_delete_entry(
        self, client_superuser, regular_user, superuser, equipment, role_trainee, role_user
    ):
        """Bind the entry to the profile, preserve sign-off rules and refresh the tab."""
        # external imports
        from equipment.models import Equipment

        other_equipment = Equipment.objects.create(
            name="Other instrument", location=equipment.location, owner=superuser
        )
        profile_url = reverse("accounts:user_account", args=[regular_user.username])
        list_url = reverse("accounts:profile_userlist", args=[regular_user.username])
        create_url = reverse("accounts:create_userlist_entry", args=[regular_user.username])
        htmx = {"HTTP_HX_REQUEST": "true"}

        profile = client_superuser.get(profile_url)
        assert f'hx-get="{list_url}"'.encode() in profile.content
        assert b"refreshProfileUserList from:body" in profile.content
        assert f'hx-get="{create_url}"'.encode() in client_superuser.get(list_url).content
        data = {"equipment": equipment.pk, "role": role_trainee.pk, "user": superuser.pk, "hold": False}
        response = client_superuser.post(create_url, data, **htmx)
        assert response.status_code == 204
        assert response["HX-Trigger"] == "refreshProfileUserList"
        entry = regular_user.equipmentlist.get(equipment=equipment)
        assert entry.role == role_trainee
        assert entry.hold
        assert not superuser.equipmentlist.exists()

        edit_url = reverse("accounts:edit_userlist_entry", args=[regular_user.username, entry.pk])
        rows = client_superuser.get(list_url).content
        assert f'hx-get="{edit_url}"'.encode() in rows
        assert f'hx-delete="{edit_url}"'.encode() in rows
        assert rows.index(edit_url.encode()) < rows.index(create_url.encode())
        assert client_superuser.get(edit_url).context["form"].fields["equipment"].disabled

        regular_user.equipmentlist.filter(pk=entry.pk).update(hold=False)
        data = {"equipment": other_equipment.pk, "role": role_user.pk, "admin_hold": "on"}
        response = client_superuser.post(edit_url, data, **htmx)
        assert response.status_code == 204
        assert response["HX-Trigger"] == "refreshProfileUserList"
        entry.refresh_from_db()
        assert entry.equipment == equipment
        assert entry.role == role_user
        assert entry.admin_hold
        assert entry.hold
        assert b"Management hold" in client_superuser.get(list_url).content

        response = client_superuser.delete(edit_url, **htmx)
        assert response.status_code == 204
        assert response["HX-Trigger"] == "refreshProfileUserList"
        assert not regular_user.equipmentlist.exists()
        assert equipment in client_superuser.get(create_url).context["form"].fields["equipment"].queryset

    def test_duplicate_and_wrong_profile_are_rejected(
        self, client_superuser, regular_user, superuser, equipment, role_user
    ):
        """Reject duplicate creates and look up edits and deletes within the profile."""
        entry = regular_user.equipmentlist.create(equipment=equipment, role=role_user)
        create_url = reverse("accounts:create_userlist_entry", args=[regular_user.username])
        assert equipment not in client_superuser.get(create_url).context["form"].fields["equipment"].queryset
        data = {"equipment": equipment.pk, "role": role_user.pk}
        response = client_superuser.post(create_url, data)
        assert response.context["form"].has_error("equipment", "invalid_choice")
        assert regular_user.equipmentlist.count() == 1

        wrong_url = reverse("accounts:edit_userlist_entry", args=[superuser.username, entry.pk])
        assert client_superuser.get(wrong_url).status_code == 404
        assert client_superuser.post(wrong_url, data).status_code == 404
        assert client_superuser.delete(wrong_url).status_code == 404
        assert regular_user.equipmentlist.filter(pk=entry.pk).exists()

    def test_can_assign_a_role_to_an_existing_entry_without_one(
        self, client_superuser, regular_user, equipment, role_user
    ):
        """Restore an entry whose former role was removed."""
        entry = regular_user.equipmentlist.create(equipment=equipment, role=role_user)
        regular_user.equipmentlist.filter(pk=entry.pk).update(role=None, hold=False)
        url = reverse("accounts:edit_userlist_entry", args=[regular_user.username, entry.pk])

        assert client_superuser.post(url, {"role": role_user.pk}, HTTP_HX_REQUEST="true").status_code == 204
        entry.refresh_from_db()
        assert entry.role == role_user
        assert entry.hold

    def test_equipment_owner_cannot_modify_entries_from_profile(
        self, client_logged_in, regular_user, equipment, role_user
    ):
        """Restrict profile actions to superusers even when the viewer owns the equipment."""
        entry = regular_user.equipmentlist.create(equipment=equipment, role=role_user)
        list_url = reverse("accounts:profile_userlist", args=[regular_user.username])
        create_url = reverse("accounts:create_userlist_entry", args=[regular_user.username])
        edit_url = reverse("accounts:edit_userlist_entry", args=[regular_user.username, entry.pk])

        response = client_logged_in.get(list_url)
        assert response.status_code == 200
        assert equipment.name.encode() in response.content
        assert create_url.encode() not in response.content
        assert edit_url.encode() not in response.content
        assert client_logged_in.get(create_url).status_code == 403
        assert client_logged_in.get(edit_url).status_code == 403
        assert client_logged_in.post(create_url).status_code == 403
        assert client_logged_in.post(edit_url).status_code == 403
        assert client_logged_in.delete(edit_url).status_code == 403


@pytest.mark.django_db
class TestManagedAccountLinks:
    """Integration tests for managing account links from a profile."""

    def test_superuser_can_link_and_unlink_an_eligible_account(self, client_superuser, superuser, regular_user):
        """Refresh the Manages tab and restore self-management on unlink."""
        regular_user.manager = regular_user
        regular_user.save(update_fields=["manager"])
        profile_url = reverse("accounts:user_account", args=[superuser.username])
        list_url = reverse("accounts:user_managed_accounts", args=[superuser.username])
        link_url = reverse("accounts:link_managed_account", args=[superuser.username])
        unlink_url = reverse("accounts:unlink_managed_account", args=[superuser.username, regular_user.pk])

        profile = client_superuser.get(profile_url)
        assert f'hx-get="{list_url}"'.encode() in profile.content
        assert b"refreshProfileManagedAccounts from:body" in profile.content
        accounts = client_superuser.get(list_url)
        assert f'hx-get="{link_url}"'.encode() in accounts.content
        assert b"bi bi-link" in accounts.content

        response = client_superuser.post(link_url, {"account": regular_user.pk}, HTTP_HX_REQUEST="true")
        assert response.status_code == 204
        assert response["HX-Trigger"] == "refreshProfileManagedAccounts"
        regular_user.refresh_from_db()
        assert regular_user.manager == superuser
        accounts = client_superuser.get(list_url)
        assert f'hx-post="{unlink_url}"'.encode() in accounts.content
        assert b"fa-link-slash" in accounts.content
        assert accounts.content.index(unlink_url.encode()) < accounts.content.index(link_url.encode())

        response = client_superuser.post(unlink_url, HTTP_HX_REQUEST="true")
        assert response.status_code == 204
        assert response["HX-Trigger"] == "refreshProfileManagedAccounts"
        regular_user.refresh_from_db()
        assert regular_user.manager == regular_user
        assert unlink_url.encode() not in client_superuser.get(list_url).content
        dialog = client_superuser.get(link_url)
        assert regular_user in dialog.context["form"].fields["account"].queryset

    def test_eligibility_limits_picker_and_post(self, client_superuser, superuser, regular_user):
        """Reject inactive, unassigned and already managed accounts and other managers."""
        # external imports
        from accounts.models import Account

        superuser.manager = superuser
        superuser.save(update_fields=["manager"])
        eligible = Account.objects.create(username="eligible")
        inactive = Account.objects.create(username="inactive", is_active=False)
        supervisor = Account.objects.create(username="supervisor")
        report = Account.objects.create(username="report", manager=supervisor)
        for account in (eligible, inactive, supervisor):
            account.manager = account
            account.save(update_fields=["manager"])

        url = reverse("accounts:link_managed_account", args=[superuser.username])
        dialog = client_superuser.get(url)
        assert list(dialog.context["form"].fields["account"].queryset) == [eligible]
        for account in (superuser, regular_user, inactive, supervisor, report):
            response = client_superuser.post(url, {"account": account.pk})
            assert response.context["form"].has_error("account", "invalid_choice")
            assert Account.objects.get(pk=account.pk).manager_id == account.manager_id

    def test_unlink_only_affects_accounts_managed_by_the_profile(self, client_superuser, superuser, regular_user):
        """Ignore stale requests for an account that reports elsewhere."""
        # external imports
        from accounts.models import Account

        manager = Account.objects.create(username="manager")
        regular_user.manager = manager
        regular_user.save(update_fields=["manager"])
        url = reverse("accounts:unlink_managed_account", args=[superuser.username, regular_user.pk])

        assert client_superuser.post(url).status_code == 204
        regular_user.refresh_from_db()
        assert regular_user.manager == manager

    def test_staff_cannot_manage_account_links(self, client_logged_in, regular_user, superuser):
        """Keep the account picker and link changes restricted to superusers."""
        regular_user.is_staff = True
        regular_user.save(update_fields=["is_staff"])
        superuser.manager = regular_user
        superuser.save(update_fields=["manager"])
        list_url = reverse("accounts:user_managed_accounts", args=[regular_user.username])
        link_url = reverse("accounts:link_managed_account", args=[regular_user.username])
        unlink_url = reverse("accounts:unlink_managed_account", args=[regular_user.username, superuser.pk])

        accounts = client_logged_in.get(list_url)
        assert accounts.status_code == 200
        assert link_url.encode() not in accounts.content
        assert unlink_url.encode() not in accounts.content
        assert client_logged_in.get(link_url).status_code == 403
        assert client_logged_in.post(link_url, {"account": superuser.pk}).status_code == 403
        assert client_logged_in.post(unlink_url).status_code == 403
        superuser.refresh_from_db()
        assert superuser.manager == regular_user


@pytest.mark.django_db
class TestUserCostCentresView:
    """Integration tests for managing cost centre links from the profile."""

    def test_superuser_can_link_reorder_and_unlink(self, client_superuser, regular_user, cost_centre):
        """Update only the profile's links and keep the default in project order."""
        # external imports
        from costings.models import CostCentre

        second = CostCentre.objects.create(name="Second project", short_name="SP", account_code="ACC002")
        third = CostCentre.objects.create(name="Third project", short_name="TH", account_code="ACC003")
        profile_url = reverse("accounts:user_account", args=[regular_user.username])
        list_url = reverse("accounts:user_cost_centres", args=[regular_user.username])
        link_url = reverse("accounts:link_user_cost_centre", args=[regular_user.username])
        edit_url = reverse("accounts:edit_user_cost_centre", args=[regular_user.username, third.pk])

        profile = client_superuser.get(profile_url)
        assert f'hx-get="{list_url}"'.encode() in profile.content
        assert b"refreshProfileCostCentres from:body" in profile.content
        response = client_superuser.get(list_url, HTTP_HX_REQUEST="true")
        assert b"No cost centres are linked" in response.content
        assert f'hx-get="{link_url}"'.encode() in response.content
        assert b"bi bi-link" in response.content

        for centre in (cost_centre, second, third):
            dialog = client_superuser.get(link_url, HTTP_HX_REQUEST="true")
            assert centre in dialog.context["link_form"].fields["cost_centre"].queryset
            response = client_superuser.post(link_url, {"cost_centre": centre.pk}, HTTP_HX_REQUEST="true")
            assert response.status_code == 204
            assert response["HX-Trigger"] == "refreshProfileCostCentres"
        assert list(regular_user.project.all()) == [cost_centre, second, third]
        assert regular_user.default_project == cost_centre
        response = client_superuser.get(list_url, HTTP_HX_REQUEST="true")
        assert f'hx-get="{edit_url}"'.encode() in response.content
        assert f'hx-post="{edit_url}"'.encode() in response.content
        assert b"bi bi-pencil" in response.content
        assert b"fa-link-slash" in response.content
        dialog = client_superuser.get(edit_url, HTTP_HX_REQUEST="true")
        assert b"Make default" in dialog.content

        response = client_superuser.post(edit_url, {"action": "make_default"}, HTTP_HX_REQUEST="true")
        assert response.status_code == 204
        assert response["HX-Trigger"] == "refreshProfileCostCentres"
        assert list(regular_user.project.all()) == [third, cost_centre, second]
        assert regular_user.default_project == third
        prefetched_user = type(regular_user).objects.prefetch_related("project").get(pk=regular_user.pk)
        assert list(prefetched_user.project.all()) == [third, cost_centre, second]
        assert prefetched_user.default_project == third
        dialog = client_superuser.get(edit_url, HTTP_HX_REQUEST="true")
        assert b"Default" in dialog.content
        assert b"Make default" not in dialog.content

        response = client_superuser.post(edit_url, {"action": "unlink"}, HTTP_HX_REQUEST="true")
        assert response.status_code == 204
        assert response["HX-Trigger"] == "refreshProfileCostCentres"
        assert list(regular_user.project.all()) == [cost_centre, second]
        assert regular_user.default_project == cost_centre
        dialog = client_superuser.get(link_url, HTTP_HX_REQUEST="true")
        assert third in dialog.context["link_form"].fields["cost_centre"].queryset
        assert CostCentre.objects.filter(pk=third.pk).exists()

    def test_staff_can_read_but_cannot_change_links(self, client_logged_in, regular_user, cost_centre):
        """Staff cannot manage cost centres on their own profile."""
        regular_user.is_staff = True
        regular_user.save(update_fields=["is_staff"])
        regular_user.project.add(cost_centre)
        list_url = reverse("accounts:user_cost_centres", args=[regular_user.username])
        link_url = reverse("accounts:link_user_cost_centre", args=[regular_user.username])
        edit_url = reverse("accounts:edit_user_cost_centre", args=[regular_user.username, cost_centre.pk])

        response = client_logged_in.get(list_url, HTTP_HX_REQUEST="true")
        assert response.status_code == 200
        assert cost_centre.name.encode() in response.content
        assert link_url.encode() not in response.content
        assert edit_url.encode() not in response.content
        for url in (link_url, edit_url):
            assert client_logged_in.get(url).status_code == 403
            assert client_logged_in.post(url).status_code == 403
        assert list(regular_user.project.all()) == [cost_centre]

    def test_duplicate_link_and_stale_row_leave_links_unchanged(
        self, client_superuser, regular_user, superuser, cost_centre
    ):
        """Validate duplicate links and scope row actions to the profile account."""
        regular_user.project.add(cost_centre)
        link_url = reverse("accounts:link_user_cost_centre", args=[regular_user.username])

        response = client_superuser.post(link_url, {"cost_centre": cost_centre.pk}, HTTP_HX_REQUEST="true")
        assert response.context["link_form"].has_error("cost_centre", "invalid_choice")

        edit_url = reverse("accounts:edit_user_cost_centre", args=[superuser.username, cost_centre.pk])
        assert b"no longer linked" in client_superuser.get(edit_url).content
        for action in ("make_default", "unlink"):
            response = client_superuser.post(edit_url, {"action": action})
            assert response.status_code == 204
        assert list(regular_user.project.all()) == [cost_centre]
        assert not superuser.project.exists()
