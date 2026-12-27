"""Match the title lengths inherited from django-sitetree 1.20."""

# Django imports
from django.db import migrations, models


class Migration(migrations.Migration):
    """Widen the menu and menu item title columns."""

    dependencies = [
        ("labman_utils", "0010_document_category_tree"),
    ]

    operations = [
        migrations.AlterField(
            model_name="groupedtree",
            name="title",
            field=models.CharField(
                blank=True,
                help_text="Site tree title for presentational purposes.",
                max_length=256,
                verbose_name="Title",
            ),
        ),
        migrations.AlterField(
            model_name="groupedtreeitem",
            name="title",
            field=models.CharField(
                help_text="Site tree item title. Can contain template variables E.g.: {{ mytitle }}.",
                max_length=256,
                verbose_name="Title",
            ),
        ),
    ]
