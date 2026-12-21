"""Provide opt-in layouts for Django admin form fields."""

# Django imports
from django import template
from django.contrib.admin.helpers import Fieldline
from django.forms import BoundField

register = template.Library()


@register.simple_tag
def accordion_field(line: Fieldline) -> BoundField | None:
    """Return the editable field configured to collapse as a whole row.

    Args:
        line (Fieldline):
            A row from a Django admin fieldset.

    Returns:
        (BoundField | None):
            The visible field when the model admin lists it in ``accordion_fields``, or
            ``None`` for a standard row.

    Examples:
        Get the field from a row in a fieldset template::

            {% accordion_field line as collapsible_field %}
    """
    if len(line.fields) != 1 or not line.has_visible_field:
        return None
    (field_name,) = line.fields
    if field_name in getattr(line.model_admin, "accordion_fields", ()) and field_name not in line.readonly_fields:
        return line.form[field_name]
    return None
