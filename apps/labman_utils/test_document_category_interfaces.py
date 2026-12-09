# -*- coding: utf-8 -*-
"""Tests for document category forms, imports, administration, and browsing."""

# Django imports
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

# external imports
import pytest
from equipment.models import Equipment, Location
from labman_utils.forms import DocumentDialogForm
from labman_utils.models import Document, DocumentCategory
from labman_utils.resource import DocumentCategoryPathWidget
from labman_utils.views import DocumentDialog
from mptt.forms import TreeNodeChoiceField


@pytest.fixture
def msds_tree(db):
    """Create a small MSDS category hierarchy."""
    root = DocumentCategory.objects.get(parent=None, document_type="msds")
    solvents = DocumentCategory.objects.create(name="Solvents", parent=root, document_type="msds")
    flammable = DocumentCategory.objects.create(name="Flammable", parent=solvents, document_type="msds")
    return root, solvents, flammable


def create_document(title, category):
    """Create a document without writing a physical file."""
    return Document.objects.create(title=title, category=category, saved_file="")


@pytest.mark.django_db
class TestDocumentCategoryFormsAndImports:
    """Tests for tree-aware selection and path serialisation."""

    def test_document_form_uses_tree_ordered_category_field(self, msds_tree):
        """The upload form presents categories as an indented tree."""
        _root, solvents, flammable = msds_tree
        field = DocumentDialogForm().fields["category"]

        assert isinstance(field, TreeNodeChoiceField)
        choices = dict(field.choices)
        assert "Solvents" in choices[solvents.pk]
        assert choices[flammable.pk].count("---") > choices[solvents.pk].count("---")

    def test_document_dialog_initialises_category_from_query_string(self, msds_tree):
        """Uploads opened within a directory retain that directory selection."""
        _root, solvents, _flammable = msds_tree
        view = DocumentDialog()
        view.request = RequestFactory().get("/new_document/", {"category": solvents.pk})
        view.kwargs = {}

        assert view.get_initial()["category"] == str(solvents.pk)

    def test_category_widget_round_trips_nested_path(self, msds_tree):
        """Nested category paths export and resolve to the same category."""
        _root, _solvents, flammable = msds_tree
        widget = DocumentCategoryPathWidget(DocumentCategory)

        path = widget.render(flammable)

        assert path == "Materials Safety Datasheets/Solvents/Flammable"
        assert widget.clean(path) == flammable

    def test_category_widget_rejects_missing_path(self):
        """Imports do not silently create categories for unknown paths."""
        widget = DocumentCategoryPathWidget(DocumentCategory)

        with pytest.raises(ValueError, match="does not exist"):
            widget.clean("Materials Safety Datasheets/Unknown")


@pytest.mark.django_db
class TestDocumentCategoryBrowser:
    """Tests for the shared virtual-directory browser."""

    def test_global_browser_requires_superuser(self, client_logged_in):
        """The global document collection is not exposed to regular accounts."""
        response = client_logged_in.get(reverse("equipment:document_browser"))

        assert response.status_code == 403

    def test_root_lists_root_categories(self, client_superuser):
        """The browser root contains category directories but no document rows."""
        response = client_superuser.get(reverse("equipment:document_browser"))

        assert response.status_code == 200
        assert b"Materials Safety Datasheets" in response.content
        assert b"Include documents in subcategories" not in response.content

    def test_category_lists_children_and_immediate_documents(self, client_superuser, msds_tree):
        """Opening a category lists its direct children and direct documents."""
        root, solvents, _flammable = msds_tree
        immediate = create_document("General handling", root)
        descendant = create_document("Acetone", solvents)

        response = client_superuser.get(reverse("equipment:document_browser"), {"category": root.pk})

        assert immediate.title.encode() in response.content
        assert descendant.title.encode() not in response.content
        assert solvents.name.encode() in response.content

    def test_recursive_category_lists_descendant_documents(self, client_superuser, msds_tree):
        """The recursive toggle includes documents at every descendant level."""
        root, _solvents, flammable = msds_tree
        descendant = create_document("Ethanol", flammable)

        response = client_superuser.get(reverse("equipment:document_browser"), {"category": root.pk, "recursive": "1"})

        assert descendant.title.encode() in response.content
        assert b"Materials Safety Datasheets / Solvents / Flammable" in response.content

    def test_equipment_browser_preserves_equipment_scope(
        self, client_logged_in, equipment, location, regular_user, msds_tree
    ):
        """Category recursion cannot include a document linked only to other equipment."""
        root, solvents, _flammable = msds_tree
        included = create_document("Included solvent", solvents)
        excluded = create_document("Unrelated solvent", solvents)
        equipment.files.add(included)
        other = Equipment.objects.create(
            name="Other instrument",
            location=location,
            owner=regular_user,
            category="characterisation",
        )
        other.files.add(excluded)

        response = client_logged_in.get(
            reverse("equipment:equipment_document_browser", args=(equipment.pk,)),
            {"category": root.pk, "recursive": "1"},
        )

        assert included.title.encode() in response.content
        assert excluded.title.encode() not in response.content

    def test_location_browser_preserves_location_scope(self, client_logged_in, location, msds_tree):
        """Category recursion cannot include a document linked only to another location."""
        root, solvents, _flammable = msds_tree
        included = create_document("Local solvent", solvents)
        excluded = create_document("Remote solvent", solvents)
        location.files.add(included)
        other = Location.objects.create(name="Other laboratory")
        other.files.add(excluded)

        response = client_logged_in.get(
            reverse("equipment:location_document_browser", args=(location.pk,)),
            {"category": root.pk, "recursive": "1"},
        )

        assert included.title.encode() in response.content
        assert excluded.title.encode() not in response.content

    def test_recursive_browser_has_bounded_query_count(self, client_superuser, msds_tree):
        """Directory rendering does not issue a query for every category or document."""
        root, solvents, flammable = msds_tree
        create_document("Root document", root)
        create_document("Child document", solvents)
        create_document("Grandchild document", flammable)

        with CaptureQueriesContext(connection) as queries:
            response = client_superuser.get(
                reverse("equipment:document_browser"), {"category": root.pk, "recursive": "1"}
            )

        assert response.status_code == 200
        assert len(queries) <= 20

    def test_selected_category_is_carried_into_upload_link(self, client_superuser, msds_tree):
        """Upload actions default to the directory currently being browsed."""
        _root, solvents, _flammable = msds_tree

        response = client_superuser.get(reverse("equipment:document_browser"), {"category": solvents.pk})

        expected = f"{reverse('labman_utils:new_document')}?category={solvents.pk}".encode()
        assert expected in response.content
