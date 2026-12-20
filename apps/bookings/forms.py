# -*- coding: utf-8 -*-
"""Bookings forms module.

This module provides Django form classes for managing equipment bookings,
including booking entry forms, filtering forms, and custom widgets for
date-time range selection.
"""

# Python imports
from datetime import datetime
from functools import reduce
from operator import or_

# Django imports
from django import forms
from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.postgres.forms import RangeWidget
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange
from django.db.models import Q

# external imports
import pytz
from accounts.autocomplete import AllUsersComplete, UserListAutoComplete
from accounts.models import Account
from autocomplete import AutocompleteWidget
from costings.autocomplete import CostCentreAutocomplete
from costings.models import CostCentre
from equipment.autocomplete import EquipmentAutocomplete
from equipment.models import Equipment
from labman_utils.forms import DateCustomInput, DateTimeCustomInput

# app imports
from .models import BookingEntry


class CustomSlotWidget(RangeWidget):
    """A custom widget for entering booking time slots using date-time pickers.

            This widget extends Django's RangeWidget to provide two Bootstrap
            DateTimePickers for entering start and end times of booking slots.
            It handles the decomposition of datetime ranges into separate date
            and time components for display.

    Attributes:
        input_type (str): The HTML input type, inherited from DateTimeCustomInput.


    Examples:
        Inspect the public interface in an interactive session::

            >>> CustomSlotWidget.__name__
            'CustomSlotWidget'

    """

    input_type = DateTimeCustomInput.input_type

    def __init__(self, *args, **kargs):
        """Construct the widget with custom date-time input sub-widgets.

                This constructor ensures that the widget uses DateTimeCustomInput
                widgets for both the start and end of the range, even if different
                widgets are specified.

        Args:
            *args: Variable length argument list, first argument should be
                a widget class for the sub-widgets.
            **kargs: Arbitrary keyword arguments passed to parent class.

        """
        if len(args) < 1:
            args = (DateTimeCustomInput,)
        if not issubclass(args[0], DateTimeCustomInput):
            args = list(args)
            args[0] = DateTimeCustomInput
        super().__init__(*args, **kargs)

    def decompress(self, value):
        """Convert a date-time range to separate date and time components.

                        This method decomposes a datetime range into a format suitable for
                        display in the two DateTimePickers, splitting each datetime into
                        separate date and time values.

        Args:
            value: A datetime range object with lower and upper bounds, or None.

        Returns:
            (list): A list containing two sublists, each with [date, time]
                for the start and end of the range. Returns [[None, None],
                [None, None]] if value is None or empty.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(CustomSlotWidget.decompress)
                True

        """
        if value:
            start, end = value.lower, value.upper
            return ([start.date(), start.time()], [end.date(), end.time()])
        return [[None, None], [None, None]]


class BookingEntryAdminForm(forms.ModelForm):
    """A form for editing booking slots in the Django admin interface.

            This ModelForm provides a comprehensive interface for administrators to
            manage booking entries, including all fields from the BookingEntry model.
            It uses the CustomSlotWidget for entering the time slot range and includes
            necessary JavaScript and CSS resources for the date-time pickers.

    Attributes:
        Meta.model (BookingEntry): The model class for this form.
        Meta.exclude (list): Fields excluded from the form (empty list, all
            fields included).
        Meta.widgets (dict): Custom widgets for form fields, specifically the
            CustomSlotWidget for the slot field.
        Media.js (list): JavaScript files required for the form functionality,
            including jQuery and jQuery UI.
        Media.css (dict): CSS files required for styling the date-time pickers.


    Examples:
        Inspect the public interface in an interactive session::

            >>> BookingEntryAdminForm.__name__
            'BookingEntryAdminForm'

    """

    class Meta:
        """Configure the Meta class."""

        model = BookingEntry
        exclude = []
        widgets = {
            "slot": CustomSlotWidget(),
        }

    class Media:
        """Configure the Media class."""

        js = ["https://code.jquery.com/jquery-3.7.1.min.js", "https://code.jquery.com/ui/1.14.1/jquery-ui.min.js"]
        css = {
            "all": [
                "https://code.jquery.com/ui/1.14.1/themes/smoothness/jquery-ui.css",
                "https://code.jquery.com/ui/1.14.1/themes/base/jquery-ui.css",
            ]
        }


class BookinngDialogForm(forms.ModelForm):
    """A form for creating and editing booking entries in the front-end interface.

            This ModelForm provides a user-friendly interface for managing bookings
            directly from the front-end application. It includes autocomplete for
            user selection and uses the CustomSlotWidget for time slot entry. The
            equipment and ID fields are hidden as they are typically pre-populated.

    Attributes:
        Meta.model (BookingEntry): The model class for this form.
        Meta.fields (list): Fields included in the form (equipment, id, user,
            booker, slot, cost_centre).
        Meta.widgets (dict): Custom widgets for form fields, including
            autocomplete for user selection, hidden fields for equipment and
            id, and CustomSlotWidget for the time slot.


    Examples:
        Inspect the public interface in an interactive session::

            >>> BookinngDialogForm.__name__
            'BookinngDialogForm'

    """

    class Meta:
        """Configure the Meta class."""

        model = BookingEntry
        fields = ["equipment", "id", "user", "booker", "slot", "cost_centre"]
        widgets = {
            "user": AutocompleteWidget(ac_class=UserListAutoComplete),
            "equipment": forms.HiddenInput(),
            "id": forms.HiddenInput(),
            "slot": CustomSlotWidget(),
        }


class BookingEntrySearchForm(forms.Form):
    """Filter bookings by date range, user, user group, equipment and cost centre.

    Examples:
        >>> BookingEntrySearchForm().is_bound
        False
    """

    from_date = forms.DateField(required=True, widget=DateCustomInput())
    to_date = forms.DateField(required=True, widget=DateCustomInput())
    user = forms.ModelMultipleChoiceField(
        Account.objects.all(),
        required=False,
        widget=AutocompleteWidget(options={"multiselect": True}, ac_class=AllUsersComplete),
    )
    user_group = forms.ModelMultipleChoiceField(
        Group.objects.all(),
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "form-control"}),
    )
    equipment = forms.ModelMultipleChoiceField(
        Equipment.objects.all(),
        required=False,
        widget=AutocompleteWidget(options={"multiselect": True}, ac_class=EquipmentAutocomplete),
    )

    cost_centre = forms.ModelMultipleChoiceField(
        CostCentre.objects.all(),
        required=False,
        widget=AutocompleteWidget(options={"multiselect": True}, ac_class=CostCentreAutocomplete),
    )

    def clean(self):
        """Validate the order of the search dates.

        Returns:
            (dict):
                The cleaned search fields.

        Examples:
            >>> form = BookingEntrySearchForm(
            ...     {"from_date": "2026-02-01", "to_date": "2026-01-01"}
            ... )
            >>> form.is_valid()
            False
        """
        data = super().clean()
        if data.get("from_date") and data.get("to_date") and data["from_date"] > data["to_date"]:
            self.add_error("to_date", "Enter an end date on or after the start date.")
        return data

    def filter_queryset(self, queryset):
        """Apply the validated search fields to a booking queryset.

        Args:
            queryset (QuerySet):
                The bookings available to search.

        Returns:
            (QuerySet):
                The matching bookings, or an empty queryset for an invalid form.

        Examples:
            >>> form = BookingEntrySearchForm()
            >>> matches = form.filter_queryset(BookingEntry.objects.all())
        """
        if not self.is_valid():
            return queryset.none()

        data = self.cleaned_data
        timezone = pytz.timezone(settings.TIME_ZONE)
        start = timezone.localize(datetime.combine(data["from_date"], datetime.min.time()))
        end = timezone.localize(datetime.combine(data["to_date"], datetime.max.time()))
        queryset = queryset.filter(slot__overlap=DateTimeTZRange(start, end))

        for field in ("equipment", "user"):
            if data[field]:
                queryset = queryset.filter(**{f"{field}__in": data[field]})
        if data["user_group"]:
            queryset = queryset.filter(user__groups__in=data["user_group"]).distinct()
        if data["cost_centre"]:
            subtrees = (
                Q(cost_centre__tree_id=centre.tree_id, cost_centre__lft__range=(centre.lft, centre.rght))
                for centre in data["cost_centre"]
            )
            queryset = queryset.filter(reduce(or_, subtrees))
        return queryset


class BookingEntryFilterForm(BookingEntrySearchForm):
    """Add grouping, sort direction and export options to the booking search.

    Examples:
        >>> "output" in BookingEntryFilterForm().fields
        True
    """

    order = forms.ChoiceField(
        choices=[
            ("user,equipment,cost_Centre", "User, Equipment & Project"),
            ("user,cost_centre,equipment", "User, Project & Equipment"),
            ("cost_centre,user,equipment", "Project, User & Equipment"),
            ("user_group,user,equipment", "User Group, User & Equipment"),
            ("user_group,equipment,cost_centre", "User Group, Equipment & Project"),
            ("user,equipment", "User & Equipment"),
            ("user,cost_centre", "User & Project"),
            ("equipment,cost_centre", "Equipment & Project"),
            ("user_group,user", "User Group & User"),
        ],
        help_text="Select the levels to sub-total usage",
    )
    reverse = forms.BooleanField(help_text="Reverse the order for subtotals", required=False)
    output = forms.ChoiceField(
        choices=[
            ("html", "Web page"),
            ("csv", "CSV File"),
            ("xlsx", "Excel Spreadsheet"),
            ("pdf", "PDF file"),
            ("raw", "Raw records (Excel)"),
        ],
        help_text="Output Format",
    )


class BookingAssignmentForm(forms.Form):
    """Edit the user and optional cost centre of an existing booking.

    Examples:
        >>> list(BookingAssignmentForm().fields)
        ['user', 'cost_centre']
    """

    user = forms.ModelChoiceField(Account.objects.all(), widget=AutocompleteWidget(ac_class=AllUsersComplete))
    cost_centre = forms.ModelChoiceField(
        CostCentre.objects.all(), required=False, widget=AutocompleteWidget(ac_class=CostCentreAutocomplete)
    )


class BookingDeleteForm(forms.Form):
    """Require explicit confirmation before deleting the selected bookings.

    Examples:
        >>> BookingDeleteForm({"confirm": "on"}).is_valid()
        True
    """

    confirm = forms.BooleanField(label="I confirm that I want to delete the selected bookings.")
