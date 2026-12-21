"""Tests for collapsible resources in the accounts admin."""

# Django imports
from django.contrib.auth.models import Group, Permission
from django.contrib.flatpages.models import FlatPage
from django.urls import reverse

# external imports
import pytest
from accounts.models import Role
from costings.models import CostCentre
from labman_utils.models import Document, DocumentCategory
from photologue.models import Photo


@pytest.mark.django_db
def test_account_panels_preserve_widgets_and_order(client, superuser, regular_user, cost_centre):
    """Save collapsed fields and preserve the order of sorted relations."""
    second_project = CostCentre.objects.create(
        name="Second project",
        short_name="P2",
        account_code="ACC002",
        rate=cost_centre.rate,
        contact=regular_user,
    )
    group = Group.objects.create(name="Account panel group")
    permission = Permission.objects.get(content_type__app_label="accounts", codename="view_account")
    first_photo, second_photo = Photo.objects.bulk_create(
        [
            Photo(title="First resource photo", slug="first-resource-photo", image="first.png"),
            Photo(title="Second resource photo", slug="second-resource-photo", image="second.png"),
        ]
    )
    first_page = FlatPage.objects.create(url="/first-resource-page/", title="First resource page")
    second_page = FlatPage.objects.create(url="/second-resource-page/", title="Second resource page")
    client.force_login(superuser)
    url = reverse("admin:accounts_account_change", args=[regular_user.pk])

    response = client.get(url)

    assert response.status_code == 200
    personal, _, _ = response.context["adminform"]
    assert personal.fields[-3:] == ["manager", ("last_login", "date_joined"), "project"]
    html = response.content.decode()
    assert 'id="dates-tab"' not in html
    closed_panel = '<details class="field-accordion border rounded mb-3">'
    panels = [panel.split("</details>", 1)[0] for panel in html.split(closed_panel)[1:]]
    project_panel, groups_panel, permissions_panel, photo_panel, page_panel = panels
    assert 'id="add_id_project"' in project_panel
    assert 'id="id_groups"' in groups_panel
    assert 'id="id_user_permissions"' in permissions_panel
    assert 'id="add_id_photos"' in photo_panel
    assert 'id="add_id_pages"' in page_panel

    inline_formset = response.context["inline_admin_formsets"][0].formset
    data = {
        **{f"{inline_formset.prefix}-{name}": value for name, value in inline_formset.management_form.initial.items()},
        "username": regular_user.username,
        "date_joined_0": "2026-01-01",
        "date_joined_1": "12:00:00",
        "is_active": "on",
        "project": f"{second_project.pk},{cost_centre.pk}",
        "groups": [group.pk],
        "user_permissions": [permission.pk],
        "photos": f"{second_photo.pk},{first_photo.pk}",
        "pages": f"{second_page.pk},{first_page.pk}",
        "_continue": "Save and continue editing",
    }
    invalid_response = client.post(url, {**data, "photos": "invalid"})

    assert invalid_response.status_code == 200
    open_panel = '<details class="field-accordion border rounded mb-3" open>'
    invalid_html = invalid_response.content.decode()
    _, invalid_photo_panel = invalid_html.split(open_panel)
    assert "Photos" in invalid_photo_panel.split("</details>", 1)[0]
    assert invalid_html.count(closed_panel) == 4

    saved_response = client.post(url, data)

    assert saved_response.status_code == 302
    assert list(regular_user.project.all()) == [second_project, cost_centre]
    assert list(regular_user.groups.all()) == [group]
    assert list(regular_user.user_permissions.all()) == [permission]
    assert list(regular_user.photos.all()) == [second_photo, first_photo]
    assert list(regular_user.pages.all()) == [second_page, first_page]


@pytest.mark.django_db
def test_role_admin_shows_resource_panels_and_saves_document_order(client, superuser):
    """Render role details and resources separately on add and change forms."""
    role = Role.objects.create(name="Role with resources", description="A role with attached resources.")
    category = DocumentCategory.objects.create(name="Role admin resources", document_type="manual")
    first_document = Document.objects.create(title="First role document", category=category, saved_file="")
    second_document = Document.objects.create(title="Second role document", category=category, saved_file="")
    client.force_login(superuser)
    change_url = reverse("admin:accounts_role_change", args=[role.pk])

    for url in (reverse("admin:accounts_role_add"), change_url):
        response = client.get(url)

        assert response.status_code == 200
        adminform = response.context["adminform"]
        details, resources = adminform
        assert details.fields == ("name", "description", "level", "css")
        assert resources.fields == ("photos", "pages", "files")
        assert adminform.form.fields["files"].label == "Documents"
        html = response.content.decode()
        assert 'id="details-tab"' in html and 'id="resources-tab"' in html
        assert html.count('<details class="field-accordion border rounded mb-3">') == 3
        assert "js/admin-sortedm2m.js" in html

    response = client.post(
        change_url,
        {
            "name": role.name,
            "description": role.description,
            "level": role.level,
            "css": role.css,
            "files": f"{second_document.pk},{first_document.pk}",
            "_continue": "Save and continue editing",
        },
    )

    assert response.status_code == 302
    assert list(role.files.all()) == [second_document, first_document]
