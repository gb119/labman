# -*- coding: utf-8 -*-
"""URL mapping for the bookings app."""

# Python imports
from os.path import basename, dirname

# Django imports
from django.urls import path, register_converter

# app imports
from . import views

app_name = basename(dirname(__file__))


class FloatUrlParameterConverter:
    """Allows paths to capture floats in urls.

    Examples:
        Inspect the public interface in an interactive session::

            >>> FloatUrlParameterConverter.__name__
            'FloatUrlParameterConverter'

    """

    regex = r"[0-9]+\.?[0-9]+"

    def to_python(self, value):
        """Convert string to floating point value.

        Args:
            value (object):
                Value supplied for ``value``.

        Returns:
            (object):
                The result of the operation.

        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(FloatUrlParameterConverter.to_python)
                True

        """
        return float(value)

    def to_url(self, value):
        """Convert the float to a string.

        Args:
            value (object):
                Value supplied for ``value``.

        Returns:
            (object):
                The result of the operation.

        Examples:
            Inspect the public interface in an interactive session::

                >>> callable(FloatUrlParameterConverter.to_url)
                True

        """
        return str(value)


register_converter(FloatUrlParameterConverter, "float")


urlpatterns = [
    path("cal/<int:equipment>/<int:date>/", views.CalendarView.as_view(), name="equipment_calendar"),
    path("cal/all/<int:date>/", views.AllCalendarView.as_view(), name="all_equipment_calendar"),
    path("cal/all/", views.AllCalendarView.as_view(), name="all_equipment_calendar"),
    path("cal/<str:cat>/<int:date>/", views.CategoryCalendarView.as_view(), name="equipment_calendar_cat_date"),
    path("cal/<str:cat>/", views.CategoryCalendarView.as_view(), name="equipment_calendar_cat"),
    path("book/<int:equipment>/<float:ts>/", views.BookingDialog.as_view(), name="equipment_booking"),
    path("reporting/", views.BookingRecordsView.as_view(), name="reporting"),
    path("edit/", views.BookingEditorView.as_view(), name="edit_bookings"),
]
