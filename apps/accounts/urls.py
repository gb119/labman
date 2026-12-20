#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Account url mapping."""

# Python imports
from os.path import basename, dirname

# Django imports
from django.urls import path

# app imports
from . import forms, lookups, views

app_name = basename(dirname(__file__))


urlpatterns = [
    path("me/", views.MyAccountView.as_view(), name="my_account"),
    path("user/<str:username>/", views.UserAccountView.as_view(), name="user_account"),
    path(
        "user/<str:username>/edit/email/",
        views.UserProfileFieldDialog.as_view(fields=("email",), extra_context={"dialog_title": "Edit email address"}),
        name="edit_user_email",
    ),
    path(
        "user/<str:username>/edit/manager/",
        views.UserProfileFieldDialog.as_view(
            form_class=forms.ProfileManagerForm, extra_context={"dialog_title": "Edit manager"}
        ),
        name="edit_user_manager",
    ),
    path("user/<str:username>/cost-centres/", views.UserCostCentresView.as_view(), name="user_cost_centres"),
    path("user/<str:username>/cost-centres/link/", views.UserCostCentreDialog.as_view(), name="link_user_cost_centre"),
    path(
        "user/<str:username>/cost-centres/<int:cost_centre_id>/",
        views.UserCostCentreDialog.as_view(),
        name="edit_user_cost_centre",
    ),
    path("user/<str:username>/manages/", views.UserManagedAccountsView.as_view(), name="user_managed_accounts"),
    path("user/<str:username>/manages/link/", views.LinkManagedAccountDialog.as_view(), name="link_managed_account"),
    path(
        "user/<str:username>/manages/<int:account_id>/unlink/",
        views.UnlinkManagedAccountView.as_view(),
        name="unlink_managed_account",
    ),
    path("user/<str:username>/userlist/", views.ProfileUserListView.as_view(), name="profile_userlist"),
    path(
        "user/<str:username>/userlist/new/",
        views.ProfileUserListEntryDialog.as_view(
            http_method_names=["get", "post", "head", "options"],
            extra_context={"dialog_title": "Create user-list entry", "submit_label": "Create entry"},
        ),
        name="create_userlist_entry",
    ),
    path(
        "user/<str:username>/userlist/<int:pk>/",
        views.ProfileUserListEntryDialog.as_view(extra_context={"dialog_title": "Edit user-list entry"}),
        name="edit_userlist_entry",
    ),
    path("lookups/userlist/", lookups.UserAutocomplete.as_view(), name="userlist_complete"),
    path("list/collapse_<str:group>/", views.AccountListByGroupView.as_view(), name="list_accounts_by_group"),
]
