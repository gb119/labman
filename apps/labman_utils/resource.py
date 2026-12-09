# -*- coding: utf-8 -*-
"""Import and export resources for shared Labman utility models."""

# external imports
from import_export import fields, resources, widgets

# app imports
from .models import DocumentCategory


class DocumentCategoryPathWidget(widgets.ForeignKeyWidget):
    """Import and export document categories using their complete paths."""

    def clean(self, value, row=None, **kwargs):
        """Resolve a slash-separated category path without creating categories."""
        path = str(value or "").strip()
        if not path:
            return None

        parts = [part.strip() for part in path.split("/") if part.strip()]
        category = self.model.objects.filter(parent=None, name=parts[0]).first()
        for part in parts[1:]:
            if category is None:
                break
            category = category.direct_children.filter(name=part).first()
        if category is None:
            raise ValueError(f"Document category path '{path}' does not exist.")
        return category

    def render(self, value, obj=None, **kwargs):
        """Render a category as a slash-separated display path."""
        if value is None:
            return ""
        return value.full_path.replace(" / ", "/")


class DocumentCategoryResource(resources.ModelResource):
    """Import and export document categories without MPTT-managed fields."""

    parent = fields.Field(
        column_name="parent",
        attribute="parent",
        widget=DocumentCategoryPathWidget(DocumentCategory),
    )

    class Meta:
        """Configure category identity and omit generated tree coordinates."""

        model = DocumentCategory
        fields = ["name", "parent", "document_type"]
        import_id_fields = ["name", "parent"]
        exclude = ["lft", "rght", "tree_id", "level"]
