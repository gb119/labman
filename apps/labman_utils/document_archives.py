"""Build archive paths for documents stored in virtual categories."""

# Python imports
from pathlib import PurePosixPath


def document_archive_path(document):
    """Return a document's path within a category-structured archive.

    Args:
        document (Document):
            Document whose category and stored filename form the archive path.

    Returns:
        (str):
            POSIX path containing the category hierarchy and physical filename.

    Examples:
        Build a nested manual path::

            >>> document_archive_path(document)
            'Manuals/Lasers/laser-manual.pdf'

    """
    category_path = document.category.full_path.replace(" / ", "/")
    file_name = PurePosixPath(document.saved_file.name).name
    return str(PurePosixPath(category_path, file_name))
