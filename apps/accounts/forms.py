#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Form definitions for the accounts apps."""

# Django imports
from django import forms
from django.db.models import Exists, F, OuterRef
from django.forms.widgets import Select

# external imports
from costings.models import CostCentre
from equipment.models import UserListEntry

# app imports
from .models import Account, ResearchGroup


class AccountListFilterForm(forms.Form):
    """Filter the accounts shown in the Lists page.

    Examples:
        >>> form = AccountListFilterForm({"is_active": "false"})

    """

    is_active = forms.TypedChoiceField(
        label="Active status",
        choices=[("", "Any status"), ("true", "Active"), ("false", "Inactive")],
        coerce=lambda value: value == "true",
        empty_value=None,
        required=False,
    )
    manager = forms.ModelChoiceField(
        queryset=Account.objects.filter(managing__isnull=False).distinct(),
        empty_label="Any manager",
        required=False,
    )
    project = forms.ModelChoiceField(
        label="Project / Cost Centre",
        queryset=CostCentre.objects.order_by("name"),
        empty_label="Any cost centre",
        required=False,
    )
    research_group = forms.ModelChoiceField(
        queryset=ResearchGroup.objects.all(),
        empty_label="Any research group",
        required=False,
    )

    def filter_accounts(self, queryset):
        """Apply the selected filters to the account queryset.

        Args:
            queryset (QuerySet):
                Accounts to filter.

        Returns:
            (QuerySet):
                Matching accounts, or an empty queryset for invalid filters.

        Examples:
            >>> form = AccountListFilterForm({"is_active": "true"})
            >>> active_accounts = form.filter_accounts(Account.objects.all())

        """
        if not self.is_valid():
            return queryset.none()
        return queryset.filter(**{name: value for name, value in self.cleaned_data.items() if value is not None})


class ProfileManagerForm(forms.ModelForm):
    """Choose or clear a profile's manager.

    Examples:
        >>> form = ProfileManagerForm(instance=account)  # doctest: +SKIP

    """

    manager = forms.ModelChoiceField(queryset=Account.objects.all(), required=False, empty_label="No manager")

    class Meta:
        """Edit the manager field on the account."""

        model = Account
        fields = ("manager",)


class LinkCostCentreForm(forms.Form):
    """Select a cost centre that is not already linked to the account.

    Args:
        account (Account):
            Account receiving the new link.
        data (dict or None):
            Submitted form data, if any.

    Examples:
        >>> form = LinkCostCentreForm(account)  # doctest: +SKIP

    """

    cost_centre = forms.ModelChoiceField(
        queryset=CostCentre.objects.none(),
        empty_label="Select a cost centre",
    )

    def __init__(self, account, data=None):
        super().__init__(data)
        self.fields["cost_centre"].queryset = CostCentre.objects.exclude(accounts=account).order_by("name")


class LinkManagedAccountForm(forms.Form):
    """Select an active account whose only report is itself.

    Args:
        manager (Account):
            Profile account receiving the link.
        data (dict or None):
            Submitted form data, if any.

    Examples:
        >>> form = LinkManagedAccountForm(manager)  # doctest: +SKIP

    """

    account = forms.ModelChoiceField(queryset=Account.objects.none(), empty_label="Select an account")

    def __init__(self, manager, data=None):
        super().__init__(data)
        other_reports = Account.objects.filter(manager_id=OuterRef("pk")).exclude(pk=OuterRef("pk"))
        self.fields["account"].queryset = Account.objects.filter(
            ~Exists(other_reports), is_active=True, manager_id=F("pk")
        ).exclude(pk=manager.pk)


class ProfileUserListEntryForm(forms.ModelForm):
    """Manage a profile's equipment access, keeping each existing entry on its equipment.

    Examples:
        >>> form = ProfileUserListEntryForm(instance=entry)  # doctest: +SKIP

    """

    class Meta:
        """Expose the profile's editable user-list fields."""

        model = UserListEntry
        fields = ("equipment", "role", "admin_hold")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        equipment = self.fields["equipment"]
        if self.instance.pk:
            equipment.disabled = True
            equipment.queryset = equipment.queryset.filter(pk=self.instance.equipment_id)
        else:
            equipment.queryset = equipment.queryset.exclude(userlist__user_id=self.instance.user_id).order_by("name")


class StaffSelectForm(forms.Form):
    """Restrict selection of user accounts to staff user accounts.

    Examples:
        Inspect the public interface in an interactive session::

            >>> StaffSelectForm.__name__
            'StaffSelectForm'

    """

    staff = forms.ModelChoiceField(
        queryset=Account.objects.filter(is_staff=True).order_by("last_name"),
        widget=Select(attrs={"onChange": "this.form.submit();"}),
    )


class UserAdminForm(forms.ModelForm):
    """Model form definition for user accounts.

    Examples:
        Inspect the public interface in an interactive session::

            >>> UserAdminForm.__name__
            'UserAdminForm'

    """

    class Meta:
        """Configure the Meta class."""

        model = Account
        widgets = {
            "first_name": forms.TextInput(attrs={"size": 20}),
            "last_name": forms.TextInput(attrs={"size": 20}),
        }
        fields = "__all__"
