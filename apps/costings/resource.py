# -*- coding: utf-8 -*-
"""Resources for the account app."""

# Python imports

# Django imports

# external imports
from import_export import fields, resources, widgets

# app imports
from .models import CostCentre, CostRate


class CostCentreResource(resources.ModelResource):
    """Import-export resource for CostCentre code objects.

            Uses name as the primary import/export identifier. The code field is
            maintained for backwards compatibility during migration.


    Examples:
        Inspect the public interface in an interactive session::

            >>> CostCentreResource.__name__
            'CostCentreResource'

    """

    parent = fields.Field(
        column_name="parent",
        attribute="parent",
        widget=widgets.ForeignKeyWidget(CostCentre, "name"),
    )

    class Meta:
        """Configure the Meta class."""

        model = CostCentre
        import_id_fields = ["name"]
        # Exclude MPTT fields - they are auto-managed by django-mptt
        # Note: 'rght' is the correct field name (abbreviation of 'right')
        exclude = ["lft", "rght", "tree_id", "level"]


class CostRateResource(resources.ModelResource):
    """Import-Export admin for CostRates.

    Examples:
        Inspect the public interface in an interactive session::

            >>> CostRateResource.__name__
            'CostRateResource'

    """

    class Meta:
        """Configure the Meta class."""

        model = CostRate
        import_id_fields = ["id"]
