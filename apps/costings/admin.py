# -*- coding: utf-8 -*-
"""Django admin interface configurations for laboratory costing management.

This module provides admin interfaces for managing cost centres and cost rates
used in laboratory financial tracking and equipment charging. It includes
import/export functionality for data management and reporting.
"""

# Django imports
from django.contrib.admin import display, register
from django.utils.translation import gettext_lazy as _

# external imports
from accounts.models import Account
from import_export.admin import ImportExportModelAdmin
from labman_utils.admin_mixins import SortedResourceAdminMixin

# app imports
from .forms import CostCentreAdminForm
from .models import CostCentre, CostRate
from .resource import CostCentreResource, CostRateResource

# Register your models here.


@register(CostRate)
class CosRateAdmin(ImportExportModelAdmin):
    """Admin interface configuration for CostRate objects.

            Manages cost rate definitions that specify different charging rates for
            equipment usage. Cost rates can represent internal rates, external rates,
            academic rates, or other pricing structures used in laboratory operations.

    Attributes:
        list_display (tuple):
            Fields displayed in the admin list view.
        list_filter (tuple):
            Fields available for filtering in the admin sidebar.
        search_fields (tuple):
            Fields that can be searched in the admin search box.


    Examples:
        Inspect the public interface in an interactive session::

            >>> CosRateAdmin.__name__
            'CosRateAdmin'

    """

    list_display = ("name", "description")
    list_filter = list_display
    search_fields = ("name", "description")

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The CostRateResource class used for exporting cost rate data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(CosRateAdmin.get_export_resource_class)
                True

        """
        return CostRateResource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The CostRateResource class used for importing cost rate data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(CosRateAdmin.get_import_resource_class)
                True

        """
        return CostRateResource


@register(CostCentre)
class CostCentreAdmin(SortedResourceAdminMixin, ImportExportModelAdmin):
    """Admin interface configuration for CostCentre objects.

            Manages cost centre codes used for financial tracking and reporting of
            equipment usage charges. Cost centres typically represent departments,
            projects, or grants that are charged for resource utilisation.

    Attributes:
        list_display (tuple):
            Fields displayed in the admin list view.
        list_filter (tuple):
            Fields available for filtering in the admin sidebar.
        search_fields (tuple):
            Fields that can be searched in the admin search box.


    Examples:
        Inspect the public interface in an interactive session::

            >>> CostCentreAdmin.__name__
            'CostCentreAdmin'

    """

    list_display = ("short_name", "name", "parent")
    list_filter = ("short_name", "name")
    search_fields = ("short_name", "name", "description", "parent__name")
    form = CostCentreAdminForm
    accordion_fields = ("equipment", "locations", "people")
    fieldsets = (
        ("Details", {"fields": ("name", "description", "short_name", "account_code", "rate", "contact", "parent")}),
        ("Resources", {"fields": accordion_fields}),
    )

    @display(description=_("People"))
    def people(self, obj):
        """List the linked people on the read-only cost centre form.

        Args:
            obj (CostCentre):
                The cost centre being viewed.

        Returns:
            (str):
                The display names of the linked accounts.

        Examples:
            Django calls this method to render the People field for staff
            who can view the cost centre.
        """
        return ", ".join(map(str, obj.accounts.all())) or self.get_empty_value_display()

    def save_related(self, request, form, formsets, change):
        """Save changed memberships while preserving each person's project order.

        Args:
            request (HttpRequest):
                The current admin request.
            form (CostCentreAdminForm):
                The validated form for the saved cost centre.
            formsets (list):
                The related inline formsets.
            change (bool):
                Whether the cost centre already existed.

        Examples:
            Django calls this hook after saving the cost centre and before
            returning the result of the add or change request.
        """
        super().save_related(request, form, formsets, change)
        if "people" not in form.changed_data:
            return

        centre = form.instance
        selected_ids = {account.pk for account in form.cleaned_data["people"]}
        current_ids = set(centre.accounts.values_list("pk", flat=True))
        accounts = Account.objects.select_for_update().filter(pk__in=selected_ids ^ current_ids).order_by("pk")
        for account in accounts:
            if account.pk in selected_ids:
                account.project.add(centre)
            else:
                account.project.remove(centre)

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The CostCentreResource class used for exporting cost centre data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(CostCentreAdmin.get_export_resource_class)
                True

        """
        return CostCentreResource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The CostCentreResource class used for importing cost centre data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(CostCentreAdmin.get_import_resource_class)
                True

        """
        return CostCentreResource
