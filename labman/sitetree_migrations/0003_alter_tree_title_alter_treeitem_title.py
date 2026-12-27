"""Expose the upstream SiteTree migration under its original name."""

# Python imports
from importlib import import_module

Migration = import_module("sitetree.migrations.0003_alter_tree_title_alter_treeitem_title").Migration
