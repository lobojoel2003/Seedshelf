from django.urls import path

from . import views

app_name = "labels"

urlpatterns = [
    path("", views.queue, name="queue"),
    path("print/", views.print_labels, name="print"),
    path("printed/", views.mark_printed, name="mark_printed"),
    path("sign-out-sheet.pdf", views.signout_sheet, name="signout_sheet"),
]
