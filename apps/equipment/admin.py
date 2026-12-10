# -*- coding: utf-8 -*-
"""Django admin interface configurations for laboratory equipment management.

This module provides comprehensive admin interfaces for managing laboratory
equipment, locations, user lists, documents, sign-offs, shifts, and charging rates.
It includes custom filters, inline administrators, and import/export functionality
to support equipment booking and resource management workflows.
"""

# Python imports
from shutil import copyfileobj
from tempfile import SpooledTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

# Django imports
from django.contrib import messages
from django.contrib.admin import (
    SimpleListFilter,
    TabularInline,
    action,
    register,
    site,
)
from django.core.exceptions import PermissionDenied
from django.db.models import Model, Q
from django.http import FileResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse

# external imports
import django_simple_file_handler as dsfh
from accounts.admin import AccountrAdmin, UserListFilter
from import_export.admin import ImportExportModelAdmin
from labman_utils.document_archives import document_archive_path
from labman_utils.document_bulk_upload import (
    DocumentBulkUploader,
    DocumentBulkUploadError,
    DocumentBulkUploadForm,
)
from labman_utils.models import DocumentCategory

# app imports
from .models import (
    ChargingRate,
    Document,
    DocumentSignOff,
    Equipment,
    Location,
    Shift,
    UserListEntry,
)
from .resource import (
    ChargingRateResource,
    DocumentResource,
    DocumentSignOffResource,
    EquipmentResource,
    LocationResource,
    ShiftReource,
    UserListEntryResource,
)


class LocationListFilter(SimpleListFilter):
    """Custom admin filter for hierarchical location filtering.

            Filters equipment and location objects by location code, supporting
            hierarchical location structures where child locations can be filtered
            based on parent location codes using a prefix matching approach.

    Attributes:
        title (str):
            The human-readable title displayed in the admin sidebar.
        parameter_name (str):
            The URL parameter name used for this filter.


    Examples:
        Inspect the public interface in an interactive session::

            >>> LocationListFilter.__name__
            'LocationListFilter'

    """

    title = "Location"
    parameter_name = "location"

    def lookups(self, request, model_admin):
        """Build lookup table of location IDs to location objects.

        Args:
            request (HttpRequest):
                The current HTTP request object.
            model_admin (ModelAdmin):
                The model admin instance this filter is being used with.

        Returns:
            (list):
                List of tuples containing (id, location) pairs for all locations
                ordered by tree structure.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(LocationListFilter.lookups)
                True

        """
        qs = Location.objects.all().order_by("tree_id", "lft")
        return [(loc.pk, loc) for loc in qs.all()]

    def queryset(self, request, queryset):
        """Filter queryset based on location hierarchy.

                        Applies different filtering logic based on the model being filtered:
                        - For Location model: returns descendant locations (excluding self)
                        - For Equipment model: returns equipment in the selected location and descendants
                        - For other models: returns unfiltered queryset

        Args:
            request (HttpRequest):
                The current HTTP request object.
            queryset (QuerySet):
                The queryset to be filtered.

        Returns:
            (QuerySet):
                Filtered queryset based on location hierarchy, or unfiltered
                queryset if no location is selected.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(LocationListFilter.queryset)
                True

        """
        if not self.value():
            return queryset

        try:
            # Get the location object by ID
            location = Location.objects.get(pk=self.value())
        except (Location.DoesNotExist, ValueError):
            return queryset.none()

        if queryset.model is Location:
            # Return descendants only (exclude self)
            return queryset.filter(pk__in=location.get_descendants(include_self=False))
        if queryset.model is Equipment:
            # Return equipment in this location and all descendants
            descendant_locations = location.get_descendants(include_self=True)
            return queryset.filter(location__in=descendant_locations)
        return queryset


class EquipmentListFilter(SimpleListFilter):
    """Custom admin filter for filtering objects by equipment.

            Provides a filter in the admin interface that allows filtering objects
            based on equipment, displaying all equipment ordered by name.

    Attributes:
        title (str):
            The human-readable title displayed in the admin sidebar.
        parameter_name (str):
            The URL parameter name used for this filter.


    Examples:
        Inspect the public interface in an interactive session::

            >>> EquipmentListFilter.__name__
            'EquipmentListFilter'

    """

    title = "Equipment"
    parameter_name = "equipment"

    def lookups(self, request, model_admin):
        """Build lookup table of equipment primary keys to equipment objects.

        Args:
            request (HttpRequest):
                The current HTTP request object.
            model_admin (ModelAdmin):
                The model admin instance this filter is being used with.

        Returns:
            (list):
                List of tuples containing (pk, equipment) pairs for all equipment
                ordered by name.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(EquipmentListFilter.lookups)
                True

        """
        qs = Equipment.objects.all().order_by("name")
        return [(loc.pk, loc) for loc in qs.all()]

    def queryset(self, request, queryset):
        """Filter queryset based on selected equipment.

        Args:
            request (HttpRequest):
                The current HTTP request object.
            queryset (QuerySet):
                The queryset to be filtered.

        Returns:
            (QuerySet):
                Filtered queryset containing only objects associated with the
                selected equipment, or unfiltered queryset if no equipment is selected.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(EquipmentListFilter.queryset)
                True

        """
        if not self.value():
            return queryset
        return queryset.filter(equipment__pk=self.value())


class UserListInlineAdmin(TabularInline):
    """Inline admin interface for UserListEntry objects.

            Provides a tabular inline interface for managing user list entries within
            equipment or account admin pages. User list entries define which users have
            access to specific equipment and their associated roles.

    Attributes:
        model (Model):
            The UserListEntry model class.
        suit_classes (str):
            CSS classes for Django Suit theme styling and tab organisation.
        extra (int):
            Number of empty forms to display for adding new entries.


    Examples:
        Inspect the public interface in an interactive session::

            >>> UserListInlineAdmin.__name__
            'UserListInlineAdmin'

    """

    model = UserListEntry
    suit_classes = "suit-tab suit-tab-userlists"
    extra = 0


class DocumentSignOffInlineAdmin(TabularInline):
    """Inline admin interface for DocumentSignOff objects.

            Provides a tabular inline interface for managing document sign-offs within
            document admin pages. Sign-offs track which users have acknowledged or approved
            specific document versions.

    Attributes:
        model (Model):
            The DocumentSignOff model class.
        suit_classes (str):
            CSS classes for Django Suit theme styling and tab organisation.
        extra (int):
            Number of empty forms to display for adding new entries.


    Examples:
        Inspect the public interface in an interactive session::

            >>> DocumentSignOffInlineAdmin.__name__
            'DocumentSignOffInlineAdmin'

    """

    model = DocumentSignOff
    suit_classes = "suit-tab suit-tab-signoffs"
    extra = 0


class ChargingRateInlineAdmin(TabularInline):
    """Inline admin interface for ChargingRate objects.

            Provides a tabular inline interface for managing charging rates within
            equipment admin pages. Charging rates define the cost structure for using
            specific equipment over time.

    Attributes:
        model (Model):
            The ChargingRate model class.
        suit_classes (str):
            CSS classes for Django Suit theme styling and tab organisation.
        extra (int):
            Number of empty forms to display for adding new entries.


    Examples:
        Inspect the public interface in an interactive session::

            >>> ChargingRateInlineAdmin.__name__
            'ChargingRateInlineAdmin'

    """

    model = ChargingRate
    suit_classes = "suit-tab suit-tab-chargingrates"
    extra = 1


@register(DocumentSignOff)
class DocumentSignOffAdmin(ImportExportModelAdmin):
    """Admin interface configuration for DocumentSignOff objects.

            Manages document sign-off records tracking which users have acknowledged or
            approved specific document versions. Provides filtering by user, document,
            version, and creation date along with import/export capabilities.

    Attributes:
        list_display (tuple):
            Fields displayed in the admin list view.
        list_filter (tuple):
            Fields and custom filters available in the admin sidebar.
        suit_list_filter_horizontal (tuple):
            Fields displayed as horizontal filters in Django Suit theme.
        search_fields (list):
            Fields that can be searched in the admin search box.


    Examples:
        Inspect the public interface in an interactive session::

            >>> DocumentSignOffAdmin.__name__
            'DocumentSignOffAdmin'

    """

    list_display = ("user", "document", "version", "created")
    list_filter = (UserListFilter, "document", "version", "created")
    suit_list_filter_horizontal = ("user", "document", "version", "created")
    search_fields = ["document__title", "user__last_name", "user__first_name", "username"]

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The DocumentSignOffResource class used for exporting sign-off data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(DocumentSignOffAdmin.get_export_resource_class)
                True

        """
        return DocumentSignOffResource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The DocumentSignOffResource class used for importing sign-off data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(DocumentSignOffAdmin.get_import_resource_class)
                True

        """
        return DocumentSignOffResource


@register(Document)
class DocumentAdmin(ImportExportModelAdmin):
    """Admin interface configuration for Document objects.

            Manages equipment-related documents such as SOPs, safety procedures, and
            training materials. Provides comprehensive document management including
            versioning, categorisation, file attachments, and sign-off tracking.

    Attributes:
        actions (list):
            Actions available for downloading selected document files.
        search_fields (list):
            Fields that can be searched in the admin search box.
        readonly_fields (list):
            Fields that cannot be edited in the admin interface.
        suit_form_tabs (tuple):
            Tab definitions for Django Suit theme organisation.
        fieldsets (list):
            Field groupings and layout for the document edit form.
        list_display (list):
            Fields displayed in the admin list view.
        list_filter (list):
            Fields available for filtering in the admin sidebar.
        suit_list_filter_horizontal (tuple):
            Fields displayed as horizontal filters in Django Suit theme.
        ordering (list):
            Default ordering for the document list view.
        inlines (list):
            Inline admin classes to display related sign-off objects.


    Examples:
        Inspect the public interface in an interactive session::

            >>> DocumentAdmin.__name__
            'DocumentAdmin'

    """

    actions = ["download_documents_zip"]
    search_fields = [
        "title",
        "extra_text",
        "category__name",
        "category__parent__name",
    ]
    readonly_fields = [
        "created",
        "updated",
    ]
    suit_form_tabs = (("basic", "Details"), ("dates", "Dates"), ("signoffs", "Sign-Offs"))

    fieldsets = [
        (
            None,
            {
                "classes": ("suit-tab", "suit-tab-basic"),
                "fields": [
                    "title",
                    ("category", "version"),
                    "extra_text",
                    "saved_file",
                ],
            },
        ),
        (
            "Date and time information",
            {
                "classes": ("suit-tab", "suit-tab-dates"),
                "fields": [
                    "created",
                    "updated",
                ],
            },
        ),
    ]
    list_display = [
        "title",
        "category_path",
        "version",
        "file_link",
        "created",
        "updated",
    ]
    list_filter = [
        "title",
        "category__document_type",
        "category",
        "version",
        "created",
        "updated",
    ]
    suit_list_filter_horizontal = list_filter

    ordering = [
        "category__tree_id",
        "category__lft",
        "title",
        "version",
    ]

    inlines = [DocumentSignOffInlineAdmin]
    import_export_change_list_template = "admin/labman_utils/document/change_list.html"

    def get_urls(self):
        """Add the paired spreadsheet and ZIP upload interface."""
        custom_urls = [
            path(
                "bulk-upload/",
                self.admin_site.admin_view(self.bulk_upload_view),
                name="labman_utils_document_bulk_upload",
            )
        ]
        return custom_urls + super().get_urls()

    def changelist_view(self, request, extra_context=None):
        """Add the bulk-upload permission and toolbar context."""
        extra_context = extra_context or {}
        extra_context["has_bulk_upload_permission"] = self.has_add_permission(request) and self.has_change_permission(
            request
        )
        return super().changelist_view(request, extra_context)

    @action(description="Download selected documents as ZIP")
    def download_documents_zip(self, request, queryset):
        """Download selected files using their virtual category hierarchy."""
        archive_file = SpooledTemporaryFile(max_size=10 * 1024 * 1024)
        missing_documents = []
        with ZipFile(archive_file, "w", ZIP_DEFLATED) as archive:
            for document in queryset.select_related("category").order_by(
                "category__tree_id", "category__lft", "title"
            ):
                if not document.saved_file:
                    missing_documents.append(document.title)
                    continue
                try:
                    source = document.saved_file.open("rb")
                except (FileNotFoundError, OSError):
                    missing_documents.append(document.title)
                    continue
                with source, archive.open(document_archive_path(document), "w") as destination:
                    copyfileobj(source, destination)

        if missing_documents:
            self.message_user(
                request,
                "The following documents had no readable stored file and were omitted: "
                + ", ".join(missing_documents),
                level=messages.WARNING,
            )

        archive_file.seek(0)
        return FileResponse(
            archive_file,
            as_attachment=True,
            filename="documents.zip",
            content_type="application/zip",
        )

    def bulk_upload_view(self, request):
        """Create or replace documents from an export spreadsheet and ZIP archive."""
        if not self.has_add_permission(request) or not self.has_change_permission(request):
            raise PermissionDenied

        form = DocumentBulkUploadForm(request.POST or None, request.FILES or None)
        if request.method == "POST" and form.is_valid():
            uploader = DocumentBulkUploader(
                form.cleaned_data["spreadsheet"],
                form.cleaned_data["documents"],
                self.get_import_resource_class()(),
            )
            try:
                created_count, replaced_count = uploader.save()
            except DocumentBulkUploadError as error:
                form.add_error(None, str(error))
            else:
                self.message_user(
                    request,
                    f"Bulk upload complete: {created_count} document(s) created and "
                    f"{replaced_count} document(s) replaced.",
                )
                return HttpResponseRedirect(reverse("admin:labman_utils_document_changelist"))

        context = {
            **self.admin_site.each_context(request),
            "form": form,
            "opts": self.model._meta,
            "title": "Bulk upload documents",
        }
        return TemplateResponse(request, "admin/labman_utils/document/bulk_upload.html", context)

    def category_path(self, document):
        """Display the document's complete virtual directory path."""
        return document.category.full_path

    category_path.short_description = "Category"
    category_path.admin_order_field = "category__tree_id"

    def get_search_results(self, request, queryset, search_term):
        """Include documents below categories whose ancestor name matches the search."""
        queryset, use_distinct = super().get_search_results(request, queryset, search_term)
        descendants = Q()
        for category in DocumentCategory.objects.filter(name__icontains=search_term):
            descendants |= Q(
                category__tree_id=category.tree_id,
                category__lft__gte=category.lft,
                category__lft__lte=category.rght,
            )
        if descendants:
            queryset |= self.model.objects.filter(descendants)
        return queryset, use_distinct

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The DocumentResource class used for exporting document data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(DocumentAdmin.get_export_resource_class)
                True

        """
        return DocumentResource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The DocumentResource class used for importing document data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(DocumentAdmin.get_import_resource_class)
                True

        """
        return DocumentResource


@register(Location)
class LocationAdmin(ImportExportModelAdmin):
    """Admin interface configuration for Location objects.

            Manages hierarchical laboratory locations such as buildings, rooms, and
            specific areas. Supports nested location structures with code-based
            organisation and parent-child relationships.

    Attributes:
        list_display (list):
            Fields displayed in the admin list view.
        list_filter (list):
            Fields and custom filters available in the admin sidebar.
        suit_list_filter_horizontal (list):
            Fields displayed as horizontal filters in Django Suit theme.
        search_fields (tuple):
            Fields that can be searched in the admin search box.
        ordering (list):
            Default ordering for the location list view.


    Examples:
        Inspect the public interface in an interactive session::

            >>> LocationAdmin.__name__
            'LocationAdmin'

    """

    list_display = ["name", "parent"]
    list_filter = ["name", LocationListFilter]
    suit_list_filter_horizontal = ["name", "parent"]
    search_fields = (
        "name",
        "description",
        "parent__name",
    )
    ordering = ["tree_id", "lft"]

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The LocationResource class used for exporting location data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(LocationAdmin.get_export_resource_class)
                True

        """
        return LocationResource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The LocationResource class used for importing location data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(LocationAdmin.get_import_resource_class)
                True

        """
        return LocationResource


@register(Shift)
class ShiftAdmin(ImportExportModelAdmin):
    """Admin interface configuration for Shift objects.

            Manages time shift definitions for equipment booking, including start and
            end times and weighting factors for different time periods (e.g., day shifts,
            night shifts, weekend shifts).

    Attributes:
        list_display (list):
            Fields displayed in the admin list view.
        list_filter (list):
            Fields available for filtering in the admin sidebar.
        suit_list_filter_horizontal (list):
            Fields displayed as horizontal filters in Django Suit theme.
        search_fields (list):
            Fields that can be searched in the admin search box.


    Examples:
        Inspect the public interface in an interactive session::

            >>> ShiftAdmin.__name__
            'ShiftAdmin'

    """

    list_display = ["name", "start_time", "end_time", "weighting"]
    list_filter = list_display
    suit_list_filter_horizontal = list_display
    search_fields = ["name", "description"]

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The ShiftReource class used for exporting shift data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(ShiftAdmin.get_export_resource_class)
                True

        """
        return ShiftReource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The ShiftReource class used for importing shift data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(ShiftAdmin.get_import_resource_class)
                True

        """
        return ShiftReource


@register(Equipment)
class EquipmentAdmin(ImportExportModelAdmin):
    """Admin interface configuration for Equipment objects.

            Manages laboratory equipment including details, location, ownership, booking
            policies, charging rates, and user access lists. Provides comprehensive equipment
            administration with tabbed interface for different aspects of equipment management.

    Attributes:
        list_display (list):
            Fields displayed in the admin list view.
        list_filter (list):
            Fields and custom filters available in the admin sidebar.
        list_editable (list):
            Fields that can be edited directly in the list view.
        suit_list_filter_horizontal (list):
            Fields displayed as horizontal filters in Django Suit theme.
        search_fields (tuple):
            Fields that can be searched in the admin search box.
        suit_form_tabs (tuple):
            Tab definitions for Django Suit theme organisation.
        fieldsets (tuple):
            Field groupings and layout for the equipment edit form.
        inlines (list):
            Inline admin classes to display related objects.


    Examples:
        Inspect the public interface in an interactive session::

            >>> EquipmentAdmin.__name__
            'EquipmentAdmin'

    """

    list_display = ["name", "category", "location", "owner", "offline"]
    list_filter = ["name", "category", LocationListFilter, "owner", "offline"]
    list_editable = ["category", "offline"]
    suit_list_filter_horizontal = ["name", "category", "location", "owner", "offline"]

    search_fields = (
        "name",
        "description",
        "location__name",
        "owner__first_name",
        "owner__last_name",
    )
    suit_form_tabs = (
        ("basic", "Details"),
        ("resources", "Resources"),
        ("userlists", "Userlist"),
        ("shifts", "Shifts"),
        ("policies", "Booking Policies"),
        ("chargingrates", "Charging Rates"),
    )
    fieldsets = (
        (
            "Details",
            {
                "classes": ("suit-tab", "suit-tab-basic"),
                "fields": [
                    ("name", "offline"),
                    ("category", "location"),
                    "owner",
                    "description",
                ],
            },
        ),
        (
            "Files and Images",
            {
                "classes": ("suit-tab", "suit-tab-resources"),
                "fields": [
                    "photos",
                    "files",
                    "pages",
                ],
            },
        ),
        (
            "Booking Policies",
            {
                "classes": ("suit-tab", "suit-tab-policies"),
                "fields": [
                    "policies",
                ],
            },
        ),
        (
            "Shifts",
            {
                "classes": ("suit-tab", "suit-tab-shifts"),
                "fields": ["shifts"],
            },
        ),
    )
    inlines = [UserListInlineAdmin, ChargingRateInlineAdmin]

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The EquipmentResource class used for exporting equipment data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(EquipmentAdmin.get_export_resource_class)
                True

        """
        return EquipmentResource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The EquipmentResource class used for importing equipment data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(EquipmentAdmin.get_import_resource_class)
                True

        """
        return EquipmentResource


@register(UserListEntry)
class UserListAdmin(ImportExportModelAdmin):
    """Admin interface configuration for UserListEntry objects.

            Manages user access lists for equipment, defining which users have permission
            to use specific equipment, their roles, and any access restrictions or holds.
            Supports bulk editing of roles and administrative holds.

    Attributes:
        list_display (list):
            Fields displayed in the admin list view.
        list_filter (list):
            Fields and custom filters available in the admin sidebar.
        list_editable (list):
            Fields that can be edited directly in the list view.
        suit_list_filter_horizontal (list):
            Fields displayed as horizontal filters in Django Suit theme.
        search_fields (tuple):
            Fields that can be searched in the admin search box.


    Examples:
        Inspect the public interface in an interactive session::

            >>> UserListAdmin.__name__
            'UserListAdmin'

    """

    list_display = ["user", "equipment", "role", "hold", "admin_hold"]
    list_filter = [UserListFilter, EquipmentListFilter, "role", "hold", "admin_hold"]
    list_editable = ["role", "admin_hold"]
    suit_list_filter_horizontal = ["user", "equipment", "role", "hold", "admin_hold"]
    search_fields = (
        "user__first_name",
        "user__last_name",
        "equipment__name",
        "equipment__description",
        "role__name",
        "role__description",
    )

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The UserListEntryResource class used for exporting user list data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(UserListAdmin.get_export_resource_class)
                True

        """
        return UserListEntryResource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The UserListEntryResource class used for importing user list data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(UserListAdmin.get_import_resource_class)
                True

        """
        return UserListEntryResource


@register(ChargingRate)
class ChargingRateAdmin(ImportExportModelAdmin):
    """Admin interface configuration for ChargingRate objects.

            Manages equipment charging rates that define costs for equipment usage.
            Associates cost rates with equipment and tracks rate validity periods.
            Supports bulk editing of charge rates directly in the list view.

    Attributes:
        list_display (list):
            Fields displayed in the admin list view.
        list_filter (list):
            Fields available for filtering in the admin sidebar.
        list_editable (list):
            Fields that can be edited directly in the list view.
        suit_list_filter_horizontal (list):
            Fields displayed as horizontal filters in Django Suit theme.
        search_fields (list):
            Fields that can be searched in the admin search box.


    Examples:
        Inspect the public interface in an interactive session::

            >>> ChargingRateAdmin.__name__
            'ChargingRateAdmin'

    """

    list_display = ["equipment", "cost_rate", "charge_rate", "dates", "comment"]
    list_filter = list_display
    list_editable = ["charge_rate"]
    suit_list_filter_horizontal = list_display
    search_fields = ["equipment__name", "cost_rate_name", "comment"]

    def get_export_resource_class(self):
        """Return the import-export resource class for data export.

        Returns:
            (type):
                The ChargingRateResource class used for exporting charging rate data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(ChargingRateAdmin.get_export_resource_class)
                True

        """
        return ChargingRateResource

    def get_import_resource_class(self):
        """Return the import-export resource class for data import.

        Returns:
            (type):
                The ChargingRateResource class used for importing charging rate data.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(ChargingRateAdmin.get_import_resource_class)
                True

        """
        return ChargingRateResource


# Monkey patch the extra inlines for user lists
AccountrAdmin.inlines.append(UserListInlineAdmin)

# Unregister all the django-simple-file-handler admins
for model in dir(dsfh.models):
    model = getattr(dsfh.models, model)
    if isinstance(model, type) and issubclass(model, Model):
        if model in site._registry:
            site.unregister(model)
