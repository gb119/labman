# -*- coding: utf-8 -*-
"""Tests for hierarchical document categories."""

# Python imports
from types import SimpleNamespace
from unittest.mock import Mock

# Django imports
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models.deletion import ProtectedError

# external imports
import pytest
from labman_utils.models import DOCUMENT_TYPES, Document, DocumentCategory


@pytest.mark.django_db
class TestDocumentCategoryRoots:
    """Tests for the initial document category roots."""

    def test_migration_seeds_one_root_for_each_document_type(self):
        """Every existing document type has one initial root category."""
        roots = DocumentCategory.objects.filter(parent=None)

        assert roots.count() == len(DOCUMENT_TYPES)
        assert set(roots.values_list("document_type", flat=True)) == {code for code, _name in DOCUMENT_TYPES}

    def test_msds_root_uses_the_user_facing_plural_name(self):
        """The seeded MSDS root has the intended virtual-directory name."""
        msds = DocumentCategory.objects.get(parent=None, document_type="msds")

        assert msds.name == "Materials Safety Datasheets"


@pytest.mark.django_db
class TestDocumentCategoryHierarchy:
    """Tests for document category tree behaviour and integrity."""

    @pytest.fixture
    def msds(self):
        """Return the seeded MSDS root category."""
        return DocumentCategory.objects.get(parent=None, document_type="msds")

    def test_category_supports_immediate_and_recursive_descendants(self, msds):
        """MPTT exposes immediate children and the complete descendant tree."""
        solvents = DocumentCategory.objects.create(name="Solvents", parent=msds, document_type="msds")
        target_materials = DocumentCategory.objects.create(name="Target materials", parent=msds, document_type="msds")
        flammable = DocumentCategory.objects.create(name="Flammable", parent=solvents, document_type="msds")

        assert list(msds.direct_children.all()) == [solvents, target_materials]
        assert list(msds.get_descendants()) == [solvents, flammable, target_materials]

    def test_full_path_contains_every_ancestor(self, msds):
        """A category exposes its complete virtual-directory path."""
        solvents = DocumentCategory.objects.create(name="Solvents", parent=msds, document_type="msds")

        assert solvents.full_path == "Materials Safety Datasheets / Solvents"

    def test_child_must_share_its_parent_document_type(self, msds):
        """A category cannot be created beneath a different document type."""
        with pytest.raises(ValidationError, match="same document type"):
            DocumentCategory.objects.create(name="Invalid", parent=msds, document_type="manual")

    def test_document_type_is_immutable(self, msds):
        """An existing category cannot silently change business classification."""
        msds.document_type = "manual"

        with pytest.raises(ValidationError, match="cannot be changed"):
            msds.save()

    def test_sibling_names_are_case_insensitively_unique(self, msds):
        """Sibling directory names cannot differ only in letter case."""
        DocumentCategory.objects.create(name="Solvents", parent=msds, document_type="msds")

        with pytest.raises(ValidationError):
            DocumentCategory.objects.create(name="solvents", parent=msds, document_type="msds")

    def test_root_names_are_case_insensitively_unique(self):
        """Root directory names cannot differ only in letter case."""
        with pytest.raises(ValidationError):
            DocumentCategory.objects.create(name="other", document_type="other")

    def test_same_name_is_allowed_under_different_parents(self, msds):
        """Directories in separate branches may share a name."""
        solvents = DocumentCategory.objects.create(name="Solvents", parent=msds, document_type="msds")
        targets = DocumentCategory.objects.create(name="Target materials", parent=msds, document_type="msds")

        first = DocumentCategory.objects.create(name="Archived", parent=solvents, document_type="msds")
        second = DocumentCategory.objects.create(name="Archived", parent=targets, document_type="msds")

        assert first.name == second.name
        assert first.parent != second.parent

    def test_parent_with_children_is_protected_from_deletion(self, msds):
        """Deleting a category cannot cascade into deleting its subtree."""
        DocumentCategory.objects.create(name="Solvents", parent=msds, document_type="msds")

        with pytest.raises(ProtectedError):
            msds.delete()


@pytest.mark.django_db
class TestDocumentCategoryQueries:
    """Tests for immediate and recursive document queries."""

    @pytest.fixture
    def msds_categories(self):
        """Create an MSDS root with two nested category levels."""
        root = DocumentCategory.objects.get(parent=None, document_type="msds")
        solvents = DocumentCategory.objects.create(name="Solvents", parent=root, document_type="msds")
        flammable = DocumentCategory.objects.create(name="Flammable", parent=solvents, document_type="msds")
        return root, solvents, flammable

    @staticmethod
    def _document(title, category):
        """Create a document without writing a physical test file."""
        return Document.objects.create(title=title, category=category, saved_file="")

    def test_immediate_documents_use_reverse_relation(self, msds_categories):
        """A category's documents relation excludes descendant documents."""
        root, solvents, _flammable = msds_categories
        root_document = self._document("General MSDS", root)
        self._document("Acetone", solvents)

        assert list(root.documents.all()) == [root_document]

    def test_non_recursive_query_returns_only_immediate_documents(self, msds_categories):
        """The default category query excludes descendants."""
        root, solvents, _flammable = msds_categories
        root_document = self._document("General MSDS", root)
        self._document("Acetone", solvents)

        assert list(Document.objects.in_category(root)) == [root_document]

    def test_recursive_query_returns_documents_from_complete_subtree(self, msds_categories):
        """Recursive category queries include every descendant level."""
        root, solvents, flammable = msds_categories
        documents = {
            self._document("General MSDS", root),
            self._document("Acetone", solvents),
            self._document("Ethanol", flammable),
        }

        assert set(Document.objects.in_category(root, recursive=True)) == documents

    def test_recursive_query_can_be_applied_to_prefiltered_queryset(self, msds_categories):
        """Tree filtering preserves filters already applied to the queryset."""
        root, solvents, flammable = msds_categories
        self._document("General MSDS", root)
        acetone = self._document("Acetone", solvents)
        self._document("Ethanol", flammable)

        result = Document.objects.filter(title__startswith="A").in_category(root, recursive=True)

        assert list(result) == [acetone]

    def test_same_title_is_allowed_in_different_categories(self, msds_categories):
        """Virtual directories may contain documents with matching titles."""
        _root, solvents, flammable = msds_categories

        first = self._document("Safety data", solvents)
        second = self._document("Safety data", flammable)

        assert first.title == second.title

    def test_same_title_is_rejected_in_one_category(self, msds_categories):
        """A virtual directory cannot contain duplicate document titles."""
        _root, solvents, _flammable = msds_categories
        self._document("Safety data", solvents)

        with pytest.raises(ValidationError):
            self._document("Safety data", solvents)

    def test_document_protects_its_category_from_deletion(self, msds_categories):
        """Deleting a category cannot cascade into deleting its documents."""
        _root, solvents, _flammable = msds_categories
        self._document("Acetone", solvents)

        with pytest.raises(ProtectedError):
            solvents.delete()

    def test_nested_ra_document_remains_a_sign_off_document(self, equipment):
        """RA business rules use the inherited type rather than the directory name."""
        # external imports
        from equipment.models import UserListEntry

        root = DocumentCategory.objects.get(parent=None, document_type="ra")
        lasers = DocumentCategory.objects.create(name="Lasers", parent=root, document_type="ra")
        document = self._document("Laser risk assessment", lasers)
        equipment.files.add(document)

        entry = UserListEntry(equipment=equipment)

        assert list(entry.sign_off_docs) == [document]


class TestDocumentStorageNames:
    """Tests for collision-safe physical document names."""

    @staticmethod
    def _document():
        """Return an unsaved document with a multi-dot uploaded filename."""
        category = DocumentCategory(name="Materials Safety Datasheets", document_type="msds")
        upload = SimpleUploadedFile("source.material.pdf", b"contents", content_type="application/pdf")
        return Document(title="Acetone Data", category=category, saved_file=upload)

    def test_preferred_name_is_unsuffixed_when_available(self, monkeypatch):
        """The first stored file receives the plain slugified title."""
        document = self._document()
        exists = Mock(return_value=False)
        monkeypatch.setattr(document._meta.get_field("saved_file").storage, "exists", exists)

        assert document._available_generated_name() == "acetone-data"
        exists.assert_called_once_with(f"{document.subdirectory_path}acetone-data.pdf")

    def test_collision_appends_short_uuid(self, monkeypatch):
        """An occupied preferred name receives an eight-character UUID suffix."""
        document = self._document()
        exists = Mock(side_effect=[True, False])
        monkeypatch.setattr(document._meta.get_field("saved_file").storage, "exists", exists)
        monkeypatch.setattr("labman_utils.models.uuid4", Mock(return_value=SimpleNamespace(hex="a1b2c3d4e5f6")))

        assert document._available_generated_name() == "acetone-data-a1b2c3d4"
        assert exists.call_count == 2

    def test_repeated_uuid_collision_is_retried(self, monkeypatch):
        """A colliding generated suffix is discarded and regenerated."""
        document = self._document()
        exists = Mock(side_effect=[True, True, False])
        monkeypatch.setattr(document._meta.get_field("saved_file").storage, "exists", exists)
        monkeypatch.setattr(
            "labman_utils.models.uuid4",
            Mock(
                side_effect=[
                    SimpleNamespace(hex="a1b2c3d4e5f6"),
                    SimpleNamespace(hex="112233445566"),
                ]
            ),
        )

        assert document._available_generated_name() == "acetone-data-11223344"
        assert exists.call_count == 3
