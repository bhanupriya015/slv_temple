from django.urls import path
from . import views

app_name = "base"

urlpatterns = [

    # =========================================================
    # Main
    # =========================================================
    path("", views.home, name="home"),
    path("choose-role/", views.choose_role, name="choose_role"),
    path("signup/", views.signup, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # =========================================================
    # Dashboard
    # =========================================================
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/users/", views.users_list, name="users_list"),
    path("dashboard/priests/", views.priests_list, name="priests_list"),
    path("dashboard/temples/", views.temples_list, name="temples_list"),
    path("dashboard/services/", views.service_list, name="service_list"),
    path("dashboard/services/add/", views.add_service, name="add_service"),
    path("dashboard/services/<int:pk>/edit/", views.edit_service, name="edit_service"),
    path("dashboard/services/<int:pk>/delete/", views.delete_service, name="delete_service"),
    path("services/<int:pk>/book/", views.book_service, name="book_service"),

    # =========================================================
    # Management
    # =========================================================
    path("dashboard/temples/", views.temples_view, name="temples"),
    path("dashboard/priests/", views.priests_view, name="priests"),
    path("dashboard/devotees/", views.devotees_view, name="devotees"),
    path("dashboard/bookings/", views.bookings_view, name="bookings"),

    # =========================================================
    # Services
    # =========================================================
    path("dashboard/poojas/", views.poojas_view, name="poojas"),
    path("dashboard/hire-priest/", views.hire_priest_view, name="hire_priest"),
    path("dashboard/homas/", views.homas_view, name="homas"),
    path("dashboard/samskaras/", views.samskaras_view, name="samskaras"),
    path("dashboard/agama-courses/", views.agama_view, name="agama"),
    path("dashboard/consultancy/", views.consultancy_view, name="consultancy"),

    # =========================================================
    # Finance
    # =========================================================
    path("dashboard/payments/", views.payments_view, name="payments"),

    # =========================================================
    # System & Content
    # =========================================================
    path("dashboard/notifications/", views.notifications_view, name="notifications"),
    path("dashboard/settings/", views.settings_view, name="settings"),
    path("dashboard/profile/", views.profile_view, name="profile"),

    # =========================================================
    # Devotee Module
    # =========================================================
    path("devotee/", views.devotee_home, name="devotee_home"),
    path("devotee/about/", views.devotee_about, name="devotee_about"),
    path("devotee/services/", views.devotee_services, name="devotee_services"),
    path("devotee/services/details/", views.devotee_service_details, name="devotee_service_details"),
    path("devotee/poojas/", views.devotee_poojas, name="devotee_poojas"),
    path("devotee/homas/", views.devotee_homas, name="devotee_homas"),
    path("devotee/samskaras/", views.devotee_samskaras, name="devotee_samskaras"),
    path("devotee/priests/", views.devotee_priests, name="devotee_priests"),
    path("devotee/priests/profile/", views.devotee_priest_profile, name="devotee_priest_profile"),
    path("devotee/temple-consultancy/", views.devotee_temple_consultancy, name="devotee_temple_consultancy"),
    path("devotee/priest-registration/", views.devotee_priest_registration, name="devotee_priest_registration"),
    path("devotee/temple-registration/", views.devotee_temple_registration, name="devotee_temple_registration"),
    path("devotee/agama-training/", views.devotee_agama_training, name="devotee_agama_training"),

    # =========================================================
    # BOOK POOJA
    # =========================================================
    path("devotee/book-pooja/", views.devotee_book_pooja, name="devotee_book_pooja"),

    # =========================================================
    # BOOKING HISTORY
    # =========================================================
    path("devotee/bookings/", views.devotee_booking_history, name="devotee_booking_history"),

    # IMPORTANT:
    # booking_id is REQUIRED
    #
    # Example:
    # /devotee/bookings/SLVAB12CD34/
    path("devotee/bookings/<str:booking_id>/", views.devotee_booking_details, name="devotee_booking_details"),

    path("devotee/profile/", views.devotee_profile, name="devotee_profile"),
    path("devotee/notifications/", views.devotee_notifications, name="devotee_notifications"),
    path("devotee/contact/", views.devotee_contact, name="devotee_contact"),
    path("devotee/payments/", views.devotee_payments, name="devotee_payments"),
    path("devotee/privacy/", views.devotee_privacy, name="devotee_privacy"),
    path("devotee/terms/", views.devotee_terms, name="devotee_terms"),

    # =========================================================
    # PHONEPE PAYMENT
    # =========================================================
    path("payment/phonepe/return/<str:booking_id>/", views.phonepe_payment_return, name="phonepe_payment_return"),

    # =========================================================
    # Priest Portal
    # =========================================================
    path("priest/registration/", views.priest_registration, name="priest_registration"),
    path("priest/registration/status/", views.priest_registration_status, name="priest_registration_status"),
    path("priest/dashboard/", views.priest_dashboard, name="priest_dashboard"),
    path("priest/bookings/", views.priest_bookings, name="priest_bookings"),
    path("priest/bookings/details/", views.priest_booking_detail, name="priest_booking_detail"),
    path("priest/services/", views.priest_services, name="priest_services"),
    path("priest/services/details/", views.priest_service_detail, name="priest_service_detail"),
    path("priest/availability/", views.priest_availability, name="priest_availability"),
    path("priest/calendar/", views.priest_calendar, name="priest_calendar"),
    path("priest/profile/", views.priest_profile, name="priest_profile"),
    path("priest/documents/", views.priest_documents, name="priest_documents"),
    path("priest/payments/", views.priest_payments, name="priest_payments"),
    path("priest/notifications/", views.priest_notifications, name="priest_notifications"),
    path("priest/settings/", views.priest_settings, name="priest_settings"),
    path("dashboard/bookings/update/", views.update_booking, name="update_booking"),
    path("priest/profile/complete/", views.priest_profile_complete, name="priest_profile_complete"),
    path("priest/approval-pending/", views.priest_approval_pending, name="priest_approval_pending"),
    path("dashboard/priest-applications/", views.priest_applications, name="priest_applications"),
    path("dashboard/priest-applications/<int:pk>/approve/", views.approve_priest, name="approve_priest"),
    path("dashboard/priest-applications/<int:pk>/reject/", views.reject_priest, name="reject_priest"),
    path(
    "dashboard/priest-applications/<int:pk>/hold/",
    views.hold_priest,
    name="hold_priest"
),

path(
    "dashboard/priest-applications/<int:pk>/delete/",
    views.delete_priest,
    name="delete_priest"
),

    # =========================================================
    # Temple Admin Portal (public-facing, frontend-only)
    # =========================================================
    path("temple-admin/registration/", views.temple_admin_registration, name="temple_admin_registration"),
    path("temple-admin/registration/status/", views.temple_admin_registration_status, name="temple_admin_registration_status"),
    path("temple-admin/dashboard/", views.temple_admin_dashboard_view, name="temple_admin_dashboard"),
    path("temple-admin/priest-requirements/", views.temple_admin_priest_requirements, name="temple_admin_priest_requirements"),
    path("temple-admin/priest-requests/", views.temple_admin_priest_requests, name="temple_admin_priest_requests"),
    path("temple-admin/priest-requests/details/", views.temple_admin_priest_request_detail, name="temple_admin_priest_request_detail"),
    path("temple-admin/services/", views.temple_admin_services, name="temple_admin_services"),
    path("temple-admin/services/details/", views.temple_admin_service_detail, name="temple_admin_service_detail"),
    path("temple-admin/bookings/", views.temple_admin_bookings, name="temple_admin_bookings"),
    path("temple-admin/bookings/details/", views.temple_admin_booking_detail, name="temple_admin_booking_detail"),
    path("temple-admin/festivals/", views.temple_admin_festivals, name="temple_admin_festivals"),
    path("temple-admin/consultancy/", views.temple_admin_consultancy, name="temple_admin_consultancy"),
    path("temple-admin/documents/", views.temple_admin_documents, name="temple_admin_documents"),
    path("temple-admin/notifications/", views.temple_admin_notifications, name="temple_admin_notifications"),
    path("temple-admin/temple-profile/", views.temple_admin_temple_profile, name="temple_admin_temple_profile"),
    path("temple-admin/profile/", views.temple_admin_profile, name="temple_admin_profile"),
    path("temple-admin/settings/", views.temple_admin_settings, name="temple_admin_settings"),
]