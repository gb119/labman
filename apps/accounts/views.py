#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Views for the accounts app.

This module provides Django class-based views for user account management,
including user profile pages, project listings, and account lists grouped
by user roles. Supports both personal account views and general user browsing.
"""

# Django imports
from django import views
from django.db import IntegrityError, transaction
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange
from django.db.models import F
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone as tz
from django.views.generic import ListView

# external imports
from equipment.models import UserListEntry
from htmx_views.views import HTMXProcessMixin
from labman_utils.views import IsAuthenticaedViewMixin, IsSuperuserViewMixin

# app imports
from .forms import (
    AccountListFilterForm,
    LinkCostCentreForm,
    LinkManagedAccountForm,
    ProfileUserListEntryForm,
)
from .models import Account


# Create your views here.
class UserAccountView(IsAuthenticaedViewMixin, HTMXProcessMixin, views.generic.DetailView):
    """Template detail view for displaying a specific user's account.

            Provides a comprehensive account detail page with tabbed interface showing
            user projects, underlings (supervised users), equipment user lists, and
            future bookings. Supports HTMX for dynamic tab loading.

    Attributes:
        context_object_name (str): Name for the account object in context.
        template_name (str): Main template for user account display.
        template_name_projecttab (str): Template for projects tab.
        template_name_underlingstab (str): Template for underlings tab.
        template_name_userlisttab (str): Template for user list tab.
        slug_field (str): Model field used for URL slug lookup.
        slug_url_kwarg (str): URL keyword argument for user lookup.
        model: Account model class.


    Examples:
        Inspect the public interface in an interactive session::

            >>> UserAccountView.__name__
            'UserAccountView'

    """

    context_object_name = "account"
    template_name = "accounts/user_account.html"
    template_name_projecttab = "accounts/parts/myaccount_projects.html"
    template_name_underlingstab = "accounts/parts/myaccount_underlings.html"
    template_name_userlisttab = "accounts/parts/myaccount_userlist.html"
    slug_field = "username"
    slug_url_kwarg = "username"
    model = Account

    def get_queryset(self):
        """Ensure we get all user accounts.

        Returns:
            (object):
                The result of the operation.

        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(UserAccountView.get_queryset)
                True

        """
        return self.model.objects.all()

    def get_context_data(self, **kwargs):
        """Build context data including user's future bookings.

        Keyword Parameters:
            **kwargs: Additional context data from parent classes.

        Returns:
            (dict): Context dictionary with account and future bookings.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(UserAccountView.get_context_data)
                True

        """
        context = super().get_context_data(**kwargs)
        me = context["account"]
        future = DateTimeTZRange(tz.now(), None)
        context["bookings"] = me.bookings.filter(slot__overlap=future)
        return context


class UserProfileFieldDialog(IsSuperuserViewMixin, views.generic.UpdateView):
    """Edit one profile field and return to the updated profile.

    Examples:
        >>> view = UserProfileFieldDialog.as_view(fields=("email",))

    """

    model = Account
    slug_field = slug_url_kwarg = "username"
    template_name = "accounts/profile_field_form.html"

    def form_valid(self, form):
        """Save only the field handled by this dialog.

        Args:
            form (ModelForm):
                Validated form for the profile field.

        Returns:
            (HttpResponse):
                Profile refresh for HTMX or redirect for a standard request.

        Examples:
            >>> callable(UserProfileFieldDialog.form_valid)
            True

        """
        self.object = form.save(commit=False)
        self.object.save(update_fields=form.fields)
        if self.request.htmx:
            return HttpResponse(status=204, headers={"HX-Refresh": "true"})
        return redirect("accounts:user_account", username=self.object.username)


class UserCostCentresView(IsAuthenticaedViewMixin, views.generic.DetailView):
    """Display the cost centres linked to a profile account.

    Examples:
        >>> view = UserCostCentresView.as_view()

    """

    model = Account
    context_object_name = "account"
    template_name = "accounts/parts/myaccount_projects.html"
    extra_context = {"show_cost_centre_actions": True}
    slug_field = slug_url_kwarg = "username"


class UserCostCentreDialog(IsSuperuserViewMixin, views.generic.DetailView):
    """Let a superuser add or edit a cost centre link from a profile.

    Examples:
        >>> view = UserCostCentreDialog.as_view()

    """

    model = Account
    context_object_name = "account"
    template_name = "accounts/cost_centre_link_form.html"
    slug_field = slug_url_kwarg = "username"

    def get_context_data(self, **kwargs):
        """Provide the link form or the existing link to edit.

        Keyword Parameters:
            **kwargs:
                Additional context, including any bound form or error.

        Returns:
            (dict):
                Context for the cost centre link dialog.

        Examples:
            >>> callable(UserCostCentreDialog.get_context_data)
            True

        """
        context = super().get_context_data(**kwargs)
        if (cost_centre_id := self.kwargs.get("cost_centre_id")) is None:
            if "link_form" not in context:
                context["link_form"] = LinkCostCentreForm(self.object)
        else:
            centre = self.object.project.filter(pk=cost_centre_id).first()
            context["cost_centre"] = centre
            context["is_default"] = centre is not None and centre == self.object.default_project
        return context

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        """Apply a link, unlink or default change and trigger a tab refresh.

        Args:
            request (HttpRequest):
                Submitted cost centre action.
            *args:
                Positional URL arguments.

        Keyword Parameters:
            **kwargs:
                Profile username and any cost centre ID.

        Returns:
            (HttpResponse):
                A tab refresh trigger on success or the dialog with validation errors.

        Examples:
            >>> callable(UserCostCentreDialog.post)
            True

        """
        self.object = self.get_object(self.get_queryset().select_for_update())
        cost_centre_id = kwargs.get("cost_centre_id")
        if cost_centre_id is None:
            form = LinkCostCentreForm(self.object, request.POST)
            if not form.is_valid():
                return self.render_to_response(self.get_context_data(link_form=form))
            self.object.project.add(form.cleaned_data["cost_centre"])
        else:
            action = request.POST.get("action")
            if action not in {"make_default", "unlink"}:
                return HttpResponseBadRequest("Unknown cost centre action.")
            projects = list(self.object.project.all())
            centre = next((project for project in projects if project.pk == cost_centre_id), None)
            if centre is not None:
                if action == "unlink":
                    self.object.project.remove(centre)
                elif centre != projects[0]:
                    projects.remove(centre)
                    self.object.project.set([centre, *projects])

        return HttpResponse(status=204, headers={"HX-Trigger": "refreshProfileCostCentres"})


class UserManagedAccountsView(IsAuthenticaedViewMixin, views.generic.DetailView):
    """Display the accounts managed by a profile.

    Examples:
        >>> view = UserManagedAccountsView.as_view()

    """

    model = Account
    context_object_name = "account"
    template_name = "accounts/parts/myaccount_underlings.html"
    extra_context = {"show_managed_account_actions": True}
    slug_field = slug_url_kwarg = "username"


class LinkManagedAccountDialog(IsSuperuserViewMixin, views.generic.DetailView):
    """Assign a self-managed account to the profile's manager.

    Examples:
        >>> view = LinkManagedAccountDialog.as_view()

    """

    model = Account
    slug_field = slug_url_kwarg = "username"
    template_name = "accounts/profile_field_form.html"
    extra_context = {"dialog_title": "Link managed account", "submit_label": "Link account"}

    def get_context_data(self, **kwargs):
        """Supply the account picker to the dialog.

        Keyword Parameters:
            **kwargs:
                Extra context, including the bound form after submission.

        Returns:
            (dict):
                Context for the account picker.

        Examples:
            >>> callable(LinkManagedAccountDialog.get_context_data)
            True

        """
        context = super().get_context_data(**kwargs)
        if "form" not in context:
            context["form"] = LinkManagedAccountForm(self.object)
        return context

    @transaction.atomic
    def post(self, request, username):
        """Link the selected account if it is still eligible.

        Args:
            request (HttpRequest):
                Submitted account selection.
            username (str):
                Username of the profile receiving the link.

        Returns:
            (HttpResponse):
                The tab refresh trigger or the dialog with validation errors.

        Examples:
            >>> callable(LinkManagedAccountDialog.post)
            True

        """
        self.object = self.get_object()
        form = LinkManagedAccountForm(self.object, request.POST)
        if form.is_valid():
            account = form.cleaned_data["account"]
            # Lock both accounts in the same order to prevent simultaneous reciprocal links.
            accounts = Account.objects.filter(pk__in=(self.object.pk, account.pk)).order_by("pk")
            locked_ids = list(accounts.select_for_update().values_list("pk", flat=True))
            if self.object.pk in locked_ids and form.fields["account"].queryset.filter(pk=account.pk).update(
                manager=self.object
            ):
                return HttpResponse(status=204, headers={"HX-Trigger": "refreshProfileManagedAccounts"})
            form.add_error("account", "This account can no longer be linked.")

        return self.render_to_response(self.get_context_data(form=form))


class UnlinkManagedAccountView(IsSuperuserViewMixin, views.View):
    """Restore self-management for an account managed by the profile.

    Examples:
        >>> view = UnlinkManagedAccountView.as_view()

    """

    def post(self, request, username, account_id):
        """Unlink the account if it still reports to this profile.

        Args:
            request (HttpRequest):
                Request to unlink the account.
            username (str):
                Username of the profile's manager.
            account_id (int):
                Primary key of the managed account.

        Returns:
            (HttpResponse):
                The tab refresh trigger.

        Examples:
            >>> callable(UnlinkManagedAccountView.post)
            True

        """
        manager = get_object_or_404(Account, username=username)
        manager.managing.filter(pk=account_id).exclude(pk=manager.pk).update(manager_id=F("pk"))
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshProfileManagedAccounts"})


class ProfileUserListView(IsAuthenticaedViewMixin, views.generic.DetailView):
    """Display the equipment user-list entries for a profile.

    Examples:
        >>> view = ProfileUserListView.as_view()

    """

    model = Account
    context_object_name = "account"
    template_name = "accounts/parts/myaccount_userlist.html"
    extra_context = {"show_userlist_actions": True}
    slug_field = slug_url_kwarg = "username"


class ProfileUserListEntryDialog(IsSuperuserViewMixin, views.generic.UpdateView):
    """Create, edit or delete a user-list entry belonging to the profile.

    Examples:
        >>> view = ProfileUserListEntryDialog.as_view()

    """

    model = UserListEntry
    form_class = ProfileUserListEntryForm
    template_name = "accounts/profile_field_form.html"
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_object(self, queryset=None):
        """Resolve the entry against the account in the URL.

        Args:
            queryset (QuerySet or None):
                Optional base queryset for looking up an existing entry.

        Returns:
            (UserListEntry):
                Existing entry or a new instance for the profile.

        Raises:
            Http404:
                The profile or entry could not be found.

        Examples:
            >>> callable(ProfileUserListEntryDialog.get_object)
            True

        """
        user = get_object_or_404(Account, username=self.kwargs["username"])
        if "pk" not in self.kwargs:
            return UserListEntry(user=user)
        queryset = self.get_queryset() if queryset is None else queryset
        if self.request.method in {"POST", "DELETE"}:
            queryset = queryset.select_for_update()
        return super().get_object(queryset.filter(user=user))

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        """Process a submission while locking any existing entry.

        Args:
            request (HttpRequest):
                Submitted user-list entry data.
            *args:
                Positional URL arguments.

        Keyword Parameters:
            **kwargs:
                Profile username and, when editing, entry primary key.

        Returns:
            (HttpResponse):
                The updated tab trigger or the dialog with errors.

        Examples:
            >>> callable(ProfileUserListEntryDialog.post)
            True

        """
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        """Save the entry using the model's role and hold rules.

        Args:
            form (ModelForm):
                Validated form for the profile's user-list entry.

        Returns:
            (HttpResponse):
                The updated tab trigger or an error for a duplicate entry.

        Raises:
            IntegrityError:
                The database rejected the save for a reason other than a duplicate.

        Examples:
            >>> callable(ProfileUserListEntryDialog.form_valid)
            True

        """
        creating = self.object.pk is None
        try:
            with transaction.atomic():
                self.object = form.save()
        except IntegrityError:
            if (
                not creating
                or not self.object.user.equipmentlist.filter(equipment_id=self.object.equipment_id).exists()
            ):
                raise
            form.add_error("equipment", "This account already has a user-list entry for that equipment.")
            return self.form_invalid(form)
        return self._success_response()

    @transaction.atomic
    def delete(self, request, *args, **kwargs):
        """Remove the requested entry from the profile.

        Args:
            request (HttpRequest):
                Request to delete an entry.
            *args:
                Positional URL arguments.

        Keyword Parameters:
            **kwargs:
                Profile username and entry primary key.

        Returns:
            (HttpResponse):
                The updated tab trigger.

        Examples:
            >>> callable(ProfileUserListEntryDialog.delete)
            True

        """
        self.get_object().delete()
        return self._success_response()

    def _success_response(self):
        """Refresh the tab after an HTMX request or redirect to the profile."""
        if self.request.htmx:
            return HttpResponse(status=204, headers={"HX-Trigger": "refreshProfileUserList"})
        return redirect("accounts:user_account", username=self.kwargs["username"])


class MyAccountView(UserAccountView):
    """Template detail view for the currently logged-in user's account.

            Extends UserAccountView to always display the current user's account page
            regardless of URL parameters. Provides the same tabbed interface showing
            projects, underlings, user lists, and future bookings.

    Attributes:
        context_object_name (str): Name for the account object in context.
        template_name (str): Main template for user's own account display.
        template_name_projecttab (str): Template for projects tab.
        template_name_underlingstab (str): Template for underlings tab.
        template_name_userlisttab (str): Template for user list tab.


    Examples:
        Inspect the public interface in an interactive session::

            >>> MyAccountView.__name__
            'MyAccountView'

    """

    context_object_name = "account"
    template_name = "accounts/myaccount.html"
    template_name_projecttab = "accounts/parts/myaccount_projects.html"
    template_name_underlingstab = "accounts/parts/myaccount_underlings.html"
    template_name_userlisttab = "accounts/parts/myaccount_userlist.html"

    def get_object(self, queryset=None):
        """Return the currently logged-in user.

        Keyword Parameters:
            queryset (QuerySet or None): Optional queryset (ignored).

        Returns:
            (Account): The currently authenticated user's account.


        Args:
            queryset (object):
                Value supplied for ``queryset``.

        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(MyAccountView.get_object)
                True

        """
        return self.request.user

    def get_context_data(self, **kwargs):
        """Build context data including user's future bookings.

        Keyword Parameters:
            **kwargs: Additional context data from parent classes.

        Returns:
            (dict): Context dictionary with account and future bookings.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(MyAccountView.get_context_data)
                True

        """
        context = super().get_context_data(**kwargs)
        me = context["account"]
        future = DateTimeTZRange(tz.now(), None)
        context["bookings"] = me.bookings.filter(slot__overlap=future)
        return context


class AccountListByGroupView(IsAuthenticaedViewMixin, ListView):
    """ListView for listing accounts grouped by user role or group.

            Displays a list of user accounts filtered by their group membership,
            such as Academic, Staff, PDRA, PostGrad, Visitor, or Project groups.

    Attributes:
        template_name (str): Template for the account list display.
        model: Account model class.
        context_object_name (str): Name for the account list in context.


    Examples:
        Inspect the public interface in an interactive session::

            >>> AccountListByGroupView.__name__
            'AccountListByGroupView'

    """

    template_name = "accounts/parts/account_list_by_group.html"
    model = Account
    context_object_name = "account_list"

    def get_queryset(self):
        """Get the queryset based on the group name.

                        Filters accounts by the group name specified in the URL kwargs.
                        Defaults to 'Project' group if not specified.

        Returns:
            (QuerySet): Filtered queryset of accounts in the specified group.


        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(AccountListByGroupView.get_queryset)
                True

        """
        grp = self.kwargs.get("group", "Project")
        accounts = self.model.objects.filter(groups__name=grp)
        accounts = accounts.select_related("manager", "research_group").prefetch_related("photos", "project")
        return AccountListFilterForm(self.request.GET).filter_accounts(accounts)
