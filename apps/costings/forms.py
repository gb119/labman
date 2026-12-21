# -*- coding: utf-8 -*-
"""Forms for the costings app.

This module provides form classes for managing cost centres and related
financial tracking objects within the labman application.
"""

# Django imports
from django import forms
from django.apps import apps
from django.contrib.admin.widgets import FilteredSelectMultiple
from django.utils.translation import gettext_lazy as _

# external imports
from labman_utils.fields import ObfuscatedCharField
from labman_utils.forms import SortedCheckboxMultipleChoiceField
from labman_utils.widgets import ObfuscatedTinyMCE

# app imports
from .models import CostCentre

Account = apps.get_model(app_label="accounts", model_name="account")


class CostCentreAdminForm(forms.ModelForm):
    """Edit a cost centre and select the accounts linked to it.

    Examples:
        Use ``CostCentreAdminForm`` on a model admin to expose the reverse
        account project relation as a People field.
    """

    people = forms.ModelMultipleChoiceField(
        queryset=Account.objects.order_by("last_name", "first_name", "username"),
        required=False,
        label=_("People"),
        widget=FilteredSelectMultiple(_("People"), is_stacked=False),
    )

    class Meta:
        """Configure the model for the cost centre admin form."""

        model = CostCentre
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and "people" in self.fields and "people" not in self.initial:
            self.initial["people"] = list(self.instance.accounts.values_list("pk", flat=True))


class CostCentreDialogForm(forms.ModelForm):
    """Form for creating and editing cost centres.

            This form allows users to add or modify cost centre information including
            name, description, short name, account code, parent, rate, contact, and
            associated accounts (people).

            The description field uses ObfuscatedTinyMCE widget and ObfuscatedCharField to
            handle ROT13 and Base64 encoding/decoding, allowing safe transmission of HTML
            content through the web application firewall.

    Attributes:
        accounts (SortedCheckboxMultipleChoiceField): Field for selecting multiple
            accounts to associate with this cost centre.
        Meta (class): Meta configuration for the ModelForm.


    Examples:
        Inspect the public interface in an interactive session::

            >>> CostCentreDialogForm.__name__
            'CostCentreDialogForm'

    """

    accounts = SortedCheckboxMultipleChoiceField(
        Account.objects.filter(is_active=True).order_by("last_name", "first_name"), required=False, label="People"
    )

    class Meta:
        """Configure the Meta class."""

        model = CostCentre
        fields = ["name", "short_name", "account_code", "description", "parent", "rate", "contact"]
        widgets = {"description": ObfuscatedTinyMCE()}
        field_classes = {"description": ObfuscatedCharField}
