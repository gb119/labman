"""Tests for the saved image preview on the Photo admin."""

# Python imports
from io import BytesIO

# Django imports
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

# external imports
import pytest
from photologue.models import Photo
from PIL import Image


@pytest.mark.django_db
def test_photo_admin_shows_the_saved_image_beside_the_edit_form(client_superuser, settings, tmp_path):
    """Use the saved image even when a replacement upload fails validation."""
    settings.MEDIA_ROOT = tmp_path
    saved_image = tmp_path / "saved.png"
    Image.new("RGB", (40, 24), "blue").save(saved_image)
    (photo,) = Photo.objects.bulk_create([Photo(title="Saved photo", slug="saved-photo", image=saved_image.name)])
    change_url = reverse("admin:photologue_photo_change", args=[photo.pk])

    response = client_superuser.get(change_url)

    assert response.status_code == 200
    html = response.content.decode()
    assert html.index('id="jazzy-actions"') < html.index('id="photo-preview"')
    assert f'src="{photo.image.url}"' in html
    media_response = client_superuser.get(photo.image.url)
    assert media_response.status_code == 200
    assert b"".join(media_response.streaming_content) == saved_image.read_bytes()

    replacement = BytesIO()
    Image.new("RGB", (30, 50), "red").save(replacement, format="PNG")
    response = client_superuser.post(
        change_url,
        {"title": "", "slug": photo.slug, "image": SimpleUploadedFile("replacement.png", replacement.getvalue())},
    )

    assert response.status_code == 200
    assert f'src="{photo.image.url}"' in response.content.decode()
    assert b'src="/media/replacement.png"' not in response.content

    add_response = client_superuser.get(reverse("admin:photologue_photo_add"))
    assert add_response.status_code == 200
    assert b'id="photo-preview"' not in add_response.content
