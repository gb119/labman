# Django imports
from django.db import migrations

ROOT_CATEGORIES = (
    ("ra", "Risk Assessments"),
    ("sop", "Standard Operating Procedures"),
    ("coshh", "COSHH Forms"),
    ("msds", "Materials Safety Datasheets"),
    ("manual", "Manuals and Instructions"),
    ("other", "Other"),
)


def create_root_categories(apps, schema_editor):
    """Create the initial document category roots."""
    DocumentCategory = apps.get_model("labman_utils", "DocumentCategory")

    for tree_id, (document_type, name) in enumerate(ROOT_CATEGORIES, start=1):
        DocumentCategory.objects.get_or_create(
            document_type=document_type,
            parent=None,
            defaults={"name": name, "tree_id": tree_id, "level": 0, "lft": 1, "rght": 2},
        )


def remove_root_categories(apps, schema_editor):
    """Remove empty root categories created by this migration."""
    DocumentCategory = apps.get_model("labman_utils", "DocumentCategory")

    for document_type, name in ROOT_CATEGORIES:
        DocumentCategory.objects.filter(
            document_type=document_type,
            name=name,
            parent=None,
            direct_children__isnull=True,
        ).delete()


class Migration(migrations.Migration):
    """Seed one document category root for every existing document type."""

    dependencies = [
        ("labman_utils", "0007_documentcategory"),
    ]

    operations = [
        migrations.RunPython(create_root_categories, remove_root_categories),
    ]
