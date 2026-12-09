# -*- coding: utf-8 -*-
"""Migration tests for document category trees."""

# Django imports
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

# external imports
import pytest


@pytest.mark.django_db(transaction=True)
def test_legacy_document_category_is_mapped_to_seeded_root():
    """The tree migration preserves a legacy document's category type."""
    executor = MigrationExecutor(connection)
    latest_targets = executor.loader.graph.leaf_nodes()

    try:
        executor.migrate([("labman_utils", "0009_alter_document_category")])
        old_apps = executor.loader.project_state([("labman_utils", "0009_alter_document_category")]).apps
        OldDocument = old_apps.get_model("labman_utils", "Document")
        document = OldDocument.objects.create(title="Acetone", category="msds", saved_file="")

        executor = MigrationExecutor(connection)
        executor.migrate([("labman_utils", "0010_document_category_tree")])
        new_apps = executor.loader.project_state([("labman_utils", "0010_document_category_tree")]).apps
        NewDocument = new_apps.get_model("labman_utils", "Document")
        migrated = NewDocument.objects.select_related("category").get(pk=document.pk)

        assert migrated.category.document_type == "msds"
        assert migrated.category.name == "Materials Safety Datasheets"
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(latest_targets)
