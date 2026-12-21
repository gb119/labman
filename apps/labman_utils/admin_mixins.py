"""Provide shared behaviour for Labman's model admins."""

# Django imports
from django import forms
from django.utils.translation import gettext_lazy as _

RESOURCE_FIELDS = ("photos", "pages", "files")


class _ResourceAdminForm(forms.ModelForm):
    """Use the document label for resource attachments."""

    class Meta:
        """Set labels for the resource admin form."""

        labels = {"files": _("Documents")}


class SortedResourceAdminMixin:
    """Support related-object popups in expandable sorted resource fields.

    Examples:
        Put this mixin before ``ModelAdmin`` and use ``RESOURCE_FIELDS`` for
        the Resources fieldset.
    """

    form = _ResourceAdminForm
    accordion_fields = RESOURCE_FIELDS

    class Media:
        """Load the sorted widget popup compatibility script after the widget."""

        js = ("sortedm2m/widget.js", "js/admin-sortedm2m.js")
