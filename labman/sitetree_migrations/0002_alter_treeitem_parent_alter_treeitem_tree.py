"""Expose the upstream SiteTree migration under its original name."""

# Python imports
from importlib import import_module

Migration = import_module("sitetree.migrations.0002_alter_treeitem_parent_alter_treeitem_tree").Migration
