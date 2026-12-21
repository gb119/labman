"""Configure the layout and navigation of the Labman admin."""

# Django imports
from django.contrib import admin
from django.http import HttpRequest

# external imports
from jazzmin.menu import Group, Link, Model

# Each group lists model labels and app labels in sidebar order. An app label adds its remaining models.
MENU_GROUPS = (
    ("Users and Groups", "fas fa-users", ("accounts.account", "auth.group", "accounts")),
    ("Equipment", "fas fa-tools", ("equipment.equipment", "equipment.location", "equipment.userlistentry")),
    (
        "Bookings and Charges",
        "fas fa-calendar-alt",
        ("bookings.bookingentry", "bookings.bookingpolicy", "equipment.shift", "costings", "equipment.chargingrate"),
    ),
    (
        "Media",
        "fas fa-images",
        (
            "labman_utils.document",
            "labman_utils.documentcategory",
            "equipment.documentsignoff",
            "photologue.photo",
            "photologue.gallery",
            "flatpages.flatpage",
        ),
    ),
    (
        "Advanced Settings",
        "fas fa-cog",
        (
            "constance.config",
            "photologue.watermark",
            "photologue.photosize",
            "photologue.photoeffect",
            "labman_utils.groupedtree",
            "sites.site",
        ),
    ),
)

MENU_MODEL_NAMES = {"flatpages.flatpage": "Pages"}


def admin_side_menu(request: HttpRequest) -> list[Group | Link]:
    """Build the sidebar with a frontend link and accessible admin models.

    Args:
        request (HttpRequest):
            The current admin request.

    Returns:
        (list[Group | Link]):
            The frontend link and sidebar groups for the user's accessible admin models.

    Examples:
        Use the menu builder from Jazzmin's settings::

            >>> JAZZMIN_SETTINGS["side_menu"] is admin_side_menu
            True
    """
    available_labels = (
        model["model"]._meta.label_lower
        for app in admin.site.get_app_list(request)
        for model in app["models"]
        if model.get("admin_url") or model.get("add_url")
    )
    available_models = {label: Model(label, name=MENU_MODEL_NAMES.get(label)) for label in available_labels}
    menu: list[Group | Link] = [Link("View site", "home", icon="fas fa-home")]
    for name, icon, entries in MENU_GROUPS:
        items = []
        for entry in entries:
            labels = [label for label in available_models if label == entry or label.startswith(f"{entry}.")]
            items.extend(available_models.pop(label) for label in labels)
        if items:
            menu.append(Group(name, items, icon=icon))

    if available_models:
        menu.append(Group("Other administration", list(available_models.values()), icon="fas fa-th-list"))
    return menu


JAZZMIN_SETTINGS = {
    "site_brand": "Labman Management",
    "site_logo": "images/StonerLogo2.png",
    "site_logo_classes": "labman-brand-logo shadow-none",
    "site_icon": "vendor/adminlte/img/AdminLTELogo.png",
    "login_logo": "vendor/adminlte/img/AdminLTELogo.png",
    "side_menu": admin_side_menu,
    "navigation_expanded": False,
    "changeform_format": "horizontal_tabs",
    "custom_css": "css/jazzmin-admin.css",
}
