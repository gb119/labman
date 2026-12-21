"""Configure changelist defaults for Labman's Django admin."""

# Django imports
from django.contrib.admin import ModelAdmin
from django.contrib.admin.apps import AdminConfig


class LabmanAdminConfig(AdminConfig):
    """Retain Labman's changelist pagination and action placement.

    Examples:
        Use ``labman.admin_config.LabmanAdminConfig`` in ``INSTALLED_APPS``.
    """

    def ready(self):
        """Apply the changelist defaults and discover admin registrations."""
        ModelAdmin.list_per_page = 150
        ModelAdmin.actions_on_bottom = True
        super().ready()
