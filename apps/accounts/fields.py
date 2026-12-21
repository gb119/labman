"""Model fields for account relations."""

# Python imports
from functools import cached_property

# Django imports
from django.db.models.fields.related_descriptors import ManyToManyDescriptor

# external imports
from sortedm2m.fields import SortedManyToManyDescriptor, SortedManyToManyField


class _ProjectDescriptor(SortedManyToManyDescriptor):
    """Read cost centres in the order saved on the account's links."""

    def __init__(self, field):
        # The sorted descriptor's constructor changed in django-sortedm2m 4.1.
        ManyToManyDescriptor.__init__(self, field.remote_field)

    @cached_property
    def related_manager_cls(self):
        """Return the ordered project manager for direct and prefetched queries."""

        class ProjectManager(super().related_manager_cls):
            """Give the stored link position priority over cost-centre tree order."""

            def _apply_rel_ordering(self, queryset):
                """Replace the model's ordering with the saved link order."""
                position_field = self.through._meta.get_field(self.through._sort_field_name)
                position = position_field.get_col(self.through._meta.db_table)
                return queryset.order_by(position)

        return ProjectManager


class ProjectField(SortedManyToManyField):
    """Store ordered cost-centre links on an account.

    Examples:
        Declare the ordered account relation::

            project = ProjectField("costings.CostCentre", related_name="accounts")

    """

    def contribute_to_class(self, cls, name, **kwargs):
        """Install the project descriptor on the owning model.

        Args:
            cls (type):
                Model declaring the field.
            name (str):
                Attribute name of the relation.

        Keyword Parameters:
            **kwargs (object):
                Options forwarded to the parent field.

        Examples:
            Access a model's project manager via ``account.project``.

        """
        super().contribute_to_class(cls, name, **kwargs)
        if self.sorted:
            setattr(cls, self.name, _ProjectDescriptor(self))

    def deconstruct(self):
        """Serialise the field using its existing migration representation.

        Returns:
            (tuple):
                Field name, original field class path, arguments and options.

        Examples:
            Inspect the class path recorded by migrations::

                >>> ProjectField("costings.CostCentre").deconstruct()[1]
                'sortedm2m.fields.SortedManyToManyField'

        """
        name, _, args, kwargs = super().deconstruct()
        # The descriptor changes how the relation is read at runtime only.
        path = f"{SortedManyToManyField.__module__}.{SortedManyToManyField.__qualname__}"
        return name, path, args, kwargs
