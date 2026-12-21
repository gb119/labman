"""Tests for the document spreadsheet and ZIP bulk upload interface."""

# Python imports
from datetime import timedelta
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

# Django imports
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

# external imports
import pytest
from equipment.resource import DocumentResource
from labman_utils.document_bulk_upload import (
    DocumentBulkUploader,
    DocumentBulkUploadError,
)
from labman_utils.models import Document, DocumentCategory
from tablib import Dataset


def spreadsheet_upload(rows):
    """Return an XLSX upload containing document export columns."""
    dataset = Dataset(headers=DocumentResource().get_export_headers())
    for values in rows:
        dataset.append([values.get(header, "") for header in dataset.headers])
    return SimpleUploadedFile(
        "documents.xlsx",
        dataset.export("xlsx"),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def archive_upload(files):
    """Return a ZIP upload populated from a name-to-content mapping."""
    archive_buffer = BytesIO()
    with ZipFile(archive_buffer, "w", ZIP_DEFLATED) as archive:
        for name, contents in files.items():
            archive.writestr(name, contents)
    return SimpleUploadedFile("documents.zip", archive_buffer.getvalue(), content_type="application/zip")


@pytest.mark.django_db
class TestDocumentBulkUploader:
    """Tests for validation and persistence of paired bulk uploads."""

    @pytest.fixture
    def category(self):
        """Return an existing category addressable by its exported path."""
        return DocumentCategory.objects.get(parent=None, document_type="manual")

    def uploader(self, rows, files):
        """Build an uploader from compact test data."""
        return DocumentBulkUploader(spreadsheet_upload(rows), archive_upload(files), DocumentResource())

    def test_blank_id_creates_document_with_defaults_and_ignores_extra_archive_files(
        self, category, tmp_path, settings
    ):
        """New documents receive model defaults while unrelated archive members are ignored."""
        settings.MEDIA_ROOT = tmp_path
        uploader = self.uploader(
            [{"title": "Laser manual", "category": category.full_path, "saved_file": "source.pdf"}],
            {"Manuals/Lasers/source.pdf": b"manual contents", "not-imported.txt": b"ignored"},
        )

        before_upload = timezone.now()
        assert uploader.save() == (1, 0)
        after_upload = timezone.now()

        document = Document.objects.get(title="Laser manual")
        assert document.category == category
        assert before_upload <= document.created <= after_upload
        assert before_upload <= document.updated <= after_upload
        assert document.version == 0
        assert document.generated_name == "laser-manual"
        assert document.review_date == timezone.localdate() + timedelta(days=365)
        assert document.saved_file.read() == b"manual contents"

    def test_existing_id_replaces_file_and_updates_supplied_fields(self, category, tmp_path, settings):
        """A populated ID targets an existing document rather than creating another row."""
        settings.MEDIA_ROOT = tmp_path
        existing = Document.objects.create(
            title="Old title",
            category=category,
            version=2,
            saved_file=SimpleUploadedFile("old.pdf", b"old contents"),
        )
        uploader = self.uploader(
            [
                {
                    "id": existing.pk,
                    "title": "Replacement title",
                    "category": category.full_path,
                    "saved_file": "replacement.pdf",
                    "version": 3,
                    "extra_text": "Imported note",
                }
            ],
            {"replacement.pdf": b"replacement contents"},
        )

        assert uploader.save() == (0, 1)

        existing.refresh_from_db()
        assert Document.objects.count() == 1
        assert existing.title == "Replacement title"
        assert existing.version == 3
        assert existing.extra_text == "Imported note"
        assert existing.saved_file.read() == b"replacement contents"

    def test_missing_required_archive_file_prevents_all_rows_being_saved(self, category):
        """A missing file is reported before otherwise valid rows are persisted."""
        uploader = self.uploader(
            [
                {"title": "Present", "category": category.full_path, "saved_file": "present.pdf"},
                {"title": "Missing", "category": category.full_path, "saved_file": "missing.pdf"},
            ],
            {"present.pdf": b"contents"},
        )

        with pytest.raises(DocumentBulkUploadError, match="missing.pdf.*missing from the ZIP"):
            uploader.save()

        assert not Document.objects.filter(title__in=["Present", "Missing"]).exists()

    def test_unknown_category_is_reported(self):
        """Category values must resolve to an existing exported category path."""
        uploader = self.uploader(
            [{"title": "Manual", "category": "Not/A/Category", "saved_file": "manual.pdf"}],
            {"manual.pdf": b"contents"},
        )

        with pytest.raises(DocumentBulkUploadError, match="category.*does not exist"):
            uploader.save()

    def test_duplicate_filenames_in_different_directories_are_rejected(self, category):
        """Recursive filename matching reports ambiguous archive contents."""
        uploader = self.uploader(
            [{"title": "Manual", "category": category.full_path, "saved_file": "manual.pdf"}],
            {"First/manual.pdf": b"first", "Second/manual.pdf": b"second"},
        )

        with pytest.raises(DocumentBulkUploadError, match="manual.pdf.*more than once"):
            uploader.save()


@pytest.mark.django_db
def test_document_admin_exposes_bulk_upload_page(client, superuser):
    """Authorised administrators can open the custom bulk upload interface."""
    client.force_login(superuser)

    response = client.get(reverse("admin:labman_utils_document_bulk_upload"))

    assert response.status_code == 200
    assert b"Upload documents" in response.content


@pytest.mark.django_db
def test_document_admin_changelist_links_to_bulk_upload(client, superuser):
    """The document changelist displays bulk upload with its other object tools."""
    client.force_login(superuser)

    response = client.get(reverse("admin:labman_utils_document_changelist"))

    assert response.status_code == 200
    html = response.content.decode()
    assert "Bulk upload documents" in html
    toolbar = html[html.index('id="change-list-filters"') : html.index('id="changelist-form"')]
    assert 'id="changelist-search"' in toolbar
    assert reverse("admin:labman_utils_document_bulk_upload") in toolbar
    assert reverse("admin:labman_utils_document_import") in toolbar
    assert reverse("admin:labman_utils_document_export") in toolbar
    assert toolbar.count(reverse("admin:labman_utils_document_add")) == 1


@pytest.mark.django_db
@pytest.mark.parametrize("search_term", ["", "Admin filters root"])
def test_document_admin_filters_apply_to_category_search(client, superuser, search_term):
    """Category search matches respect the active changelist filters."""
    root = DocumentCategory.objects.create(name="Admin filters root", document_type="manual")
    child = DocumentCategory.objects.create(name="Admin filters child", parent=root, document_type="manual")
    matching = Document.objects.create(title="Matching document", category=child, saved_file="")
    Document.objects.create(title="Excluded document", category=child, saved_file="")
    client.force_login(superuser)

    response = client.get(
        reverse("admin:labman_utils_document_changelist"),
        {"title": matching.title, "q": search_term},
    )

    assert response.status_code == 200
    assert list(response.context["cl"].result_list) == [matching]
