"""Validate and import document spreadsheets paired with ZIP archives."""

# Python imports
from dataclasses import dataclass
from datetime import timedelta
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile

# Django imports
from django import forms
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

# external imports
from tablib import Dataset

# app imports
from .models import Document

REQUIRED_COLUMNS = {"id", "saved_file", "title", "category"}
SUPPORTED_SPREADSHEET_FORMATS = {"csv", "ods", "xls", "xlsx"}


class DocumentBulkUploadForm(forms.Form):
    """Collect the exported document data and its corresponding file archive."""

    spreadsheet = forms.FileField(
        help_text="A CSV, ODS, XLS, or XLSX file using the columns from the document export resource."
    )
    documents = forms.FileField(help_text="A ZIP file containing the files named in the saved_file column.")

    def clean_spreadsheet(self):
        """Reject spreadsheet formats which the importer cannot read."""
        spreadsheet = self.cleaned_data["spreadsheet"]
        extension = PurePosixPath(spreadsheet.name).suffix.lower().lstrip(".")
        if extension not in SUPPORTED_SPREADSHEET_FORMATS:
            raise forms.ValidationError("Upload a CSV, ODS, XLS, or XLSX spreadsheet.")
        return spreadsheet

    def clean_documents(self):
        """Require a ZIP archive for the physical documents."""
        documents = self.cleaned_data["documents"]
        if PurePosixPath(documents.name).suffix.lower() != ".zip":
            raise forms.ValidationError("Upload a ZIP archive of documents.")
        return documents


class DocumentBulkUploadError(Exception):
    """Report one or more errors which prevent a bulk upload."""


@dataclass
class PreparedDocument:
    """Store a validated spreadsheet row and its archived file contents."""

    row_number: int
    document: Document
    file_name: str
    file_contents: bytes
    created: object = None
    updated: object = None


class DocumentBulkUploader:
    """Build new and replacement documents from an export-format spreadsheet."""

    def __init__(self, spreadsheet, documents, resource):
        """Initialise the importer from uploaded files and a document resource."""
        self.spreadsheet = spreadsheet
        self.documents = documents
        self.resource = resource

    @staticmethod
    def _has_value(value):
        """Return whether an imported cell contains a usable value."""
        return value is not None and str(value).strip() != ""

    def _dataset(self):
        """Read the uploaded spreadsheet into a tablib dataset."""
        spreadsheet_format = PurePosixPath(self.spreadsheet.name).suffix.lower().lstrip(".")
        try:
            contents = self.spreadsheet.read()
            if spreadsheet_format == "csv" and isinstance(contents, bytes):
                contents = contents.decode("utf-8-sig")
            return Dataset().load(contents, format=spreadsheet_format)
        except Exception as error:
            raise DocumentBulkUploadError(f"The spreadsheet could not be read: {error}") from error

    def _clean_field(self, field_name, row, row_number, errors):
        """Clean a value with the same widget used by the import/export resource."""
        try:
            return self.resource.fields[field_name].clean(row)
        except Exception as error:
            errors.append(f"Row {row_number}: invalid {field_name}: {error}")
            return None

    def _prepare_row(self, row, row_number, archive, archive_files, seen_ids, seen_targets, errors):
        """Validate one row and return a prepared document when possible."""
        missing_values = [column for column in ("saved_file", "title", "category") if not self._has_value(row[column])]
        if missing_values:
            errors.append(f"Row {row_number}: required value(s) missing: {', '.join(missing_values)}.")
            return None

        spreadsheet_file_name = str(row["saved_file"]).strip().replace("\\", "/")
        file_name = PurePosixPath(spreadsheet_file_name).name
        archive_matches = archive_files.get(file_name, [])
        if not archive_matches:
            errors.append(f"Row {row_number}: '{file_name}' is missing from the ZIP archive.")
            return None
        if len(archive_matches) > 1:
            errors.append(f"Row {row_number}: '{file_name}' occurs more than once in the ZIP archive.")
            return None

        document_id = None
        if self._has_value(row["id"]):
            document_id = self._clean_field("id", row, row_number, errors)
            if document_id is None:
                return None
            if document_id in seen_ids:
                errors.append(f"Row {row_number}: document id {document_id} occurs more than once.")
                return None
            seen_ids.add(document_id)

        if document_id is None:
            document = Document()
        else:
            try:
                document = Document.objects.get(pk=document_id)
            except Document.DoesNotExist:
                errors.append(f"Row {row_number}: document id {document_id} does not exist.")
                return None

        category = self._clean_field("category", row, row_number, errors)
        if category is None:
            return None

        document.title = str(row["title"]).strip()
        document.category = category
        target = (category.pk, document.title)
        if target in seen_targets:
            errors.append(f"Row {row_number}: title '{document.title}' occurs more than once in this category.")
            return None
        seen_targets.add(target)
        document.review_date = (
            self._clean_field("review_date", row, row_number, errors)
            if self._has_value(row.get("review_date"))
            else timezone.localdate() + timedelta(days=365)
        )
        if self._has_value(row.get("version")):
            document.version = self._clean_field("version", row, row_number, errors)
        elif document.pk is None:
            document.version = Document._meta.get_field("version").get_default()
        if self._has_value(row.get("extra_text")):
            document.extra_text = str(row["extra_text"])
        elif document.pk is None:
            document.extra_text = ""

        created = (
            self._clean_field("created", row, row_number, errors) if self._has_value(row.get("created")) else None
        )
        updated = (
            self._clean_field("updated", row, row_number, errors) if self._has_value(row.get("updated")) else None
        )
        try:
            file_contents = archive.read(archive_matches[0])
        except (BadZipFile, RuntimeError) as error:
            errors.append(f"Row {row_number}: '{file_name}' could not be read from the ZIP archive: {error}")
            return None

        document.saved_file = PurePosixPath(file_name).name
        try:
            document.full_clean(exclude=["created", "updated"])
        except ValidationError as error:
            errors.append(f"Row {row_number}: invalid document data: {'; '.join(error.messages)}")
            return None

        return PreparedDocument(row_number, document, file_name, file_contents, created, updated)

    def prepare(self):
        """Validate every input row before any model or storage writes occur."""
        dataset = self._dataset()
        headers = set(dataset.headers or [])
        missing_columns = sorted(REQUIRED_COLUMNS - headers)
        if missing_columns:
            raise DocumentBulkUploadError(f"The spreadsheet is missing column(s): {', '.join(missing_columns)}.")

        errors = []
        prepared = []
        seen_ids = set()
        seen_targets = set()
        try:
            with ZipFile(self.documents) as archive:
                archive_files = {}
                for archive_name in archive.namelist():
                    if archive_name.endswith("/"):
                        continue
                    file_name = PurePosixPath(archive_name.replace("\\", "/")).name
                    archive_files.setdefault(file_name, []).append(archive_name)
                for row_number, row in enumerate(dataset.dict, start=2):
                    if not any(self._has_value(value) for value in row.values()):
                        continue
                    item = self._prepare_row(
                        row,
                        row_number,
                        archive,
                        archive_files,
                        seen_ids,
                        seen_targets,
                        errors,
                    )
                    if item is not None:
                        prepared.append(item)
        except BadZipFile as error:
            raise DocumentBulkUploadError("The document archive is not a valid ZIP file.") from error

        if errors:
            raise DocumentBulkUploadError("\n".join(errors))
        if not prepared:
            raise DocumentBulkUploadError("The spreadsheet does not contain any document rows.")
        return prepared

    def save(self):
        """Save all prepared documents and return created and replaced counts."""
        prepared = self.prepare()
        created_count = 0
        replaced_count = 0
        with transaction.atomic():
            for item in prepared:
                is_new = item.document.pk is None
                upload_name = PurePosixPath(item.file_name).name
                item.document.saved_file = ContentFile(item.file_contents, name=upload_name)
                item.document.save()
                date_values = {}
                if item.created is not None:
                    date_values["created"] = item.created
                if item.updated is not None:
                    date_values["updated"] = item.updated
                if date_values:
                    Document.objects.filter(pk=item.document.pk).update(**date_values)
                created_count += int(is_new)
                replaced_count += int(not is_new)
        return created_count, replaced_count
