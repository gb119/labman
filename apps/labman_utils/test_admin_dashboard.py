"""Tests for the Jazzmin dashboard layout."""

# Python imports
import re

# Django imports
from django.urls import reverse

# external imports
import pytest
from labman_utils.templatetags.admin_dashboard import dashboard_columns


@pytest.mark.parametrize(
    ("row_counts", "column_sizes"),
    [
        ([], []),
        ([3], [1]),
        ([0, 3, 1], [1, 1]),
        ([5, 2, 2, 1], [1, 3]),
        ([4, 3, 6, 6, 6], [3, 2]),
    ],
)
def test_dashboard_columns_keeps_groups_whole_and_minimises_row_difference(row_counts, column_sizes):
    """Choose the closest split and preserve the order of visible groups."""
    groups = [
        {"name": f"Group {index}", "children": [{"name": f"Item {row}"} for row in range(rows)]}
        for index, rows in enumerate(row_counts)
    ]

    columns = dashboard_columns(groups)

    assert [len(column) for column in columns] == column_sizes
    assert [group for column in columns for group in column] == [group for group in groups if group["children"]]


@pytest.mark.django_db
def test_admin_dashboard_balances_columns_by_visible_items(client, superuser):
    """Place the smaller user and equipment groups beside bookings."""
    client.force_login(superuser)

    response = client.get(reverse("admin:index"))

    assert response.status_code == 200
    dashboard, _, _ = response.content.decode().partition('id="recent-actions-module"')
    columns = dashboard.split('<div class="col-md-6 col-sm-12">')[1:]
    titles = [re.findall(r'<h3 class="card-title">([^<]+)</h3>', column) for column in columns]
    assert titles == [
        ["Users and Groups", "Equipment", "Bookings and Charges"],
        ["Media", "Advanced Settings"],
    ]
