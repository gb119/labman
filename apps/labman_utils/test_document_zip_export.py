"""Tests for category-structured document ZIP exports."""

# Python imports
from io import BytesIO
from zipfile import ZipFile

# Django imports
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

# external imports
import pytest
from equipment.resource import DocumentResource
from labman_utils.models import Document, DocumentCategory


@pytest.mark.django_db
def test_zip_action_and_resource_export_form_a_round_trip_pair(client, superuser, tmp_path, settings):
    """The ZIP uses category paths while the spreadsheet exports the matching basename."""
    settings.MEDIA_ROOT = tmp_path
    root = DocumentCategory.objects.create(name="ZIP export manuals", document_type="manual")
    lasers = DocumentCategory.objects.create(name="Lasers", parent=root, document_type="manual")
    document = Document.objects.create(
        title="Laser manual",
        category=lasers,
        saved_file=SimpleUploadedFile("source.pdf", b"manual contents"),
    )
    client.force_login(superuser)
    response = client.post(
        reverse("admin:labman_utils_document_changelist"),
        {
            "action": "download_documents_zip",
            "index": "0",
            "_selected_action": document.pk,
        },
    )
    assert response.status_code == 200
    archive_contents = b"".join(response.streaming_content)

    expected_path = f"{root.name}/Lasers/laser-manual.pdf"
    exported_row = DocumentResource().export(Document.objects.filter(pk=document.pk)).dict[0]
    with ZipFile(BytesIO(archive_contents)) as archive:
        assert archive.namelist() == [expected_path]
        assert archive.read(expected_path) == b"manual contents"
    assert exported_row["saved_file"] == "laser-manual.pdf"


@pytest.mark.django_db
def test_zip_action_warns_and_omits_missing_files(client, superuser, settings, tmp_path):
    """A missing physical file does not prevent other selected files downloading."""
    settings.MEDIA_ROOT = tmp_path
    category = DocumentCategory.objects.create(name="ZIP export manuals", document_type="manual")
    missing = Document.objects.create(title="Missing manual", category=category, saved_file="missing.pdf")
    client.force_login(superuser)
    response = client.post(
        reverse("admin:labman_utils_document_changelist"),
        {
            "action": "download_documents_zip",
            "index": "0",
            "_selected_action": missing.pk,
        },
    )
    assert response.status_code == 200
    archive_contents = b"".join(response.streaming_content)

    with ZipFile(BytesIO(archive_contents)) as archive:
        assert archive.namelist() == []
    assert any("Missing manual" in message.message for message in get_messages(response.wsgi_request))
