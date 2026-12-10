from django.urls import path

from . import views

app_name = "circulation"

urlpatterns = [
    path("loans/", views.loan_list, name="loan_list"),
    path("loans/<int:pk>/close/", views.loan_close, name="loan_close"),
    path("checkouts/new/", views.checkout_new, name="checkout_new"),
    path("checkouts/<str:code>/", views.checkout_detail, name="checkout_detail"),
    path("borrowers/", views.borrower_list, name="borrower_list"),
    path("borrowers/new/", views.BorrowerCreateView.as_view(), name="borrower_create"),
    path("borrowers/<int:pk>/", views.borrower_detail, name="borrower_detail"),
    path("borrowers/<int:pk>/edit/", views.BorrowerUpdateView.as_view(), name="borrower_edit"),
    path("returns/", views.return_list, name="return_list"),
    path("returns/start/", views.return_start, name="return_start"),
    path("returns/new/", views.return_new, name="return_new"),
    path("returns/<str:code>/", views.return_detail, name="return_detail"),
]
