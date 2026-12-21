"""Provide layout tags for the admin dashboard."""

# Python imports
from itertools import accumulate

# Django imports
from django import template

# external imports
from jazzmin.utils import MenuItem

register = template.Library()


@register.simple_tag
def dashboard_columns(groups: list[MenuItem]) -> list[list[MenuItem]]:
    """Split visible dashboard groups into columns with similar row counts.

    Args:
        groups (list[MenuItem]):
            Permission-filtered groups in menu order.

    Returns:
        (list[list[MenuItem]]):
            Up to two columns of whole groups, preserving menu order.

    Examples:
        A dashboard with no visible groups has no columns::

            >>> dashboard_columns([])
            []
    """
    visible_groups = [group for group in groups if group.get("children")]
    if len(visible_groups) < 2:
        return [visible_groups] if visible_groups else []

    row_counts = [len(group.get("children") or ()) for group in visible_groups]
    total_rows = sum(row_counts)
    split, _ = min(
        enumerate(accumulate(row_counts[:-1]), start=1),
        key=lambda candidate: abs(total_rows - 2 * candidate[1]),
    )
    return [visible_groups[:split], visible_groups[split:]]
