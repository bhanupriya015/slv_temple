from django.contrib import messages
from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from decimal import Decimal
import uuid
import requests
from base.models import (
    Profile, Temple, PoojaService, Booking, PriestProfile, AgamaCourse, AgamaEnrollment,
    Samskara, Notification, SupportMessage, PriestUnavailableDate, PriestDocument,
    TempleDocument, PriestRequirement,
)
from base.forms import RegistrationForm, PoojaServiceForm


def notify_admins(title, message="", link_name="", link_kwargs=None):
    Notification.objects.create(
        audience="admin",
        title=title,
        message=message,
        link_name=link_name,
        link_kwargs=link_kwargs or {},
    )


def notify_user(user, title, message="", link_name="", link_kwargs=None):
    if not user:
        return
    Notification.objects.create(
        audience="devotee",
        recipient=user,
        title=title,
        message=message,
        link_name=link_name,
        link_kwargs=link_kwargs or {},
    )

ROLE_SESSION_KEY = "signup_role"

# PhonePe sandbox config
PHONEPE_AUTH_API = "https://api-preprod.phonepe.com/apis/pg-sandbox"
PHONEPE_PG_API = "https://api-preprod.phonepe.com/apis/pg-sandbox"
PHONEPE_CLIENT_ID = "TEST-M22ERCW4AOPJ5_25050"
PHONEPE_CLIENT_SECRET = "ZWQ0YTk0ZTAtNWQwZi00ODM1LWFhNDctNjFiOTgwZjg3ZWRi"
PHONEPE_CLIENT_VERSION = "1"
PHONEPE_REDIRECT_URL = "http://127.0.0.1:8000"


@login_required
def devotee_book_pooja(request):
    flow = request.GET.get("flow", "pooja")

    service = None
    service_id = request.GET.get("service_id")
    if service_id:
        service = get_object_or_404(PoojaService, pk=service_id, is_active=True)

    priest = None
    priest_id = request.GET.get("priest_id")
    if priest_id:
        priest = get_object_or_404(Profile, pk=priest_id, role="priest")

    service_languages = []
    if service and service.languages:
        service_languages = [l.strip() for l in service.languages.split(",") if l.strip()]

    if request.method == "POST":
        date = request.POST.get("date")
        time_slot = request.POST.get("time")
        language = request.POST.get("language", "")
        pooja_items = request.POST.get("pooja_items", "")
        address = request.POST.get("address", "").strip()
        contact = request.POST.get("contact", "").strip()
        notes = request.POST.get("notes", "").strip()
        payment = request.POST.get("payment")
        submitted_service_id = request.POST.get("service_id")
        submitted_priest_id = request.POST.get("priest")

        if flow == "consultancy":
            consultancy_service = request.POST.get("consultancy_service", "").strip()
            if consultancy_service:
                notes = f"Consultancy request: {consultancy_service}. {notes}".strip()

        if submitted_service_id:
            service = get_object_or_404(PoojaService, pk=submitted_service_id, is_active=True)

        priest = None
        if submitted_priest_id:
            priest = get_object_or_404(Profile, pk=submitted_priest_id, role="priest")

        def _back(msg):
            messages.error(request, msg)
            return redirect(
                f"{reverse('base:devotee_book_pooja')}?flow={flow}"
                + (f"&service_id={service.id}" if service else "")
            )

        if not date:
            return _back("Please select a booking date.")
        if not time_slot:
            return _back("Please select a time slot.")
        if not address:
            return _back("Please enter the service address.")
        if not contact:
            return _back("Please enter your contact number.")
        if not payment:
            return _back("Please select a payment method.")

        if payment == "Online":
            payment_method = "online"
        elif payment == "Pay at Doorstep":
            payment_method = "cod"
        else:
            return _back("Invalid payment method.")

        amount = Decimal(str(service.price)) if service else Decimal("0.00")

        booking_id = f"SLV{uuid.uuid4().hex[:8].upper()}"
        while Booking.objects.filter(booking_id=booking_id).exists():
            booking_id = f"SLV{uuid.uuid4().hex[:8].upper()}"

        booking = Booking.objects.create(
            booking_id=booking_id, user=request.user, service=service, priest=priest,
            flow=flow, date=date, time_slot=time_slot, language=language,
            pooja_items=pooja_items, address=address, contact=contact, notes=notes,
            amount=amount, payment_method=payment_method, payment_status="PENDING", status="pending",
        )

        if payment_method == "cod":
            booking.status = "confirmed"
            booking.payment_status = "PENDING"
            booking.save(update_fields=["status", "payment_status", "updated_at"])
            notify_admins("New booking", f"Booking #{booking.booking_id} by {request.user.get_full_name() or request.user.username}.", "bookings")
            notify_user(request.user, "Booking confirmed", f"Your booking #{booking.booking_id} has been confirmed.", "devotee_booking_details", {"booking_id": booking.booking_id})
            messages.success(request, f"Booking #{booking.booking_id} confirmed successfully.")
            return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

        merchant_order_id = uuid.uuid4().hex[:20].upper()
        booking.transaction_id = merchant_order_id
        booking.save(update_fields=["transaction_id", "updated_at"])

        try:
            token_response = requests.post(
                PHONEPE_AUTH_API + "/v1/oauth/token",
                data={
                    "client_id": PHONEPE_CLIENT_ID,
                    "client_secret": PHONEPE_CLIENT_SECRET,
                    "client_version": PHONEPE_CLIENT_VERSION,
                    "grant_type": "client_credentials",
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=30,
            )
            print(f"\nPHONEPE TOKEN STATUS: {token_response.status_code}\nPHONEPE TOKEN RESPONSE: {token_response.text}")
            token_data = token_response.json()
        except Exception as e:
            print(f"\nPHONEPE TOKEN EXCEPTION: {e}")
            booking.payment_status = "FAILED"
            booking.save(update_fields=["payment_status", "updated_at"])
            messages.error(request, "Unable to connect to PhonePe payment service.")
            return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

        if "access_token" not in token_data:
            print(f"\nPHONEPE TOKEN FAILED: {token_data}")
            booking.payment_status = "FAILED"
            booking.save(update_fields=["payment_status", "updated_at"])
            messages.error(request, "PhonePe payment authentication failed.")
            return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

        token = token_data["access_token"]
        redirect_url = PHONEPE_REDIRECT_URL + reverse("base:phonepe_payment_return", kwargs={"booking_id": booking.booking_id})
        print(f"\nPHONEPE RETURN URL: {redirect_url}")

        try:
            payment_response = requests.post(
                PHONEPE_PG_API + "/checkout/v2/pay",
                json={
                    "merchantOrderId": merchant_order_id,
                    "amount": int(amount * 100),  # paise
                    "paymentFlow": {"type": "PG_CHECKOUT", "merchantUrls": {"redirectUrl": redirect_url}},
                },
                headers={"Content-Type": "application/json", "Authorization": f"O-Bearer {token}"},
                timeout=30,
            )
            print(f"\nPHONEPE PAYMENT STATUS: {payment_response.status_code}\nPHONEPE PAYMENT RESPONSE: {payment_response.text}")
            payment_data = payment_response.json()
        except Exception as e:
            print(f"\nPHONEPE PAYMENT EXCEPTION: {e}")
            booking.payment_status = "FAILED"
            booking.save(update_fields=["payment_status", "updated_at"])
            messages.error(request, "Unable to start PhonePe payment.")
            return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

        phonepe_redirect_url = payment_data.get("redirectUrl")
        print(f"\nPHONEPE REDIRECT URL: {phonepe_redirect_url}")

        if phonepe_redirect_url:
            return redirect(phonepe_redirect_url)

        booking.payment_status = "FAILED"
        booking.save(update_fields=["payment_status", "updated_at"])
        print(f"\nPHONEPE DID NOT RETURN redirectUrl\nFULL RESPONSE: {payment_data}")
        messages.error(request, "Unable to start payment. Please try again.")
        return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

    return render(request, "devotee/book_pooja.html", {
        "flow": flow,
        "service": service,
        "priest": priest,
        "service_languages": service_languages,
        "priests": Profile.objects.filter(role="priest").select_related("user"),
    })


@login_required
def phonepe_payment_return(request, booking_id):
    booking = get_object_or_404(Booking, booking_id=booking_id, user=request.user)

    if booking.payment_status == "SUCCESS":
        return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

    if not booking.transaction_id:
        booking.payment_status = "FAILED"
        booking.save(update_fields=["payment_status", "updated_at"])
        messages.error(request, "Payment transaction was not found.")
        return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

    try:
        token_response = requests.post(
            PHONEPE_AUTH_API + "/v1/oauth/token",
            data={
                "client_id": PHONEPE_CLIENT_ID,
                "client_secret": PHONEPE_CLIENT_SECRET,
                "client_version": PHONEPE_CLIENT_VERSION,
                "grant_type": "client_credentials",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=30,
        )
        print(f"\nPHONEPE RETURN TOKEN STATUS: {token_response.status_code}\nPHONEPE RETURN TOKEN RESPONSE: {token_response.text}")
        token_data = token_response.json()
    except Exception as e:
        print(f"\nPHONEPE RETURN TOKEN EXCEPTION: {e}")
        messages.error(request, "Payment verification failed.")
        return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

    if "access_token" not in token_data:
        print(f"\nPHONEPE RETURN TOKEN FAILED: {token_data}")
        messages.error(request, "Payment verification failed.")
        return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

    token = token_data["access_token"]
    merchant_order_id = booking.transaction_id
    status_url = f"{PHONEPE_PG_API}/checkout/v2/order/{merchant_order_id}/status"
    print(f"\nPHONEPE STATUS URL: {status_url}")

    try:
        status_response = requests.get(
            status_url,
            headers={"Content-Type": "application/json", "Authorization": f"O-Bearer {token}"},
            timeout=30,
        )
        print(f"\nPHONEPE ORDER STATUS: {status_response.status_code}\nPHONEPE ORDER RESPONSE: {status_response.text}")
        status_data = status_response.json()
    except Exception as e:
        print(f"\nPHONEPE ORDER STATUS EXCEPTION: {e}")
        messages.error(request, "Unable to verify payment status.")
        return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

    if status_data.get("state") == "COMPLETED":
        booking.payment_status = "SUCCESS"
        booking.status = "confirmed"
        if status_data.get("orderId"):
            booking.transaction_id = status_data["orderId"]
        booking.save()
        notify_admins("Payment successful", f"Booking #{booking.booking_id} paid by {booking.user.get_full_name() or booking.user.username}.", "bookings")
        notify_user(booking.user, "Payment successful", f"Your payment for booking #{booking.booking_id} was successful.", "devotee_booking_details", {"booking_id": booking.booking_id})
        messages.success(request, "Payment successful! Your booking has been confirmed.")
        return redirect("base:devotee_booking_details", booking_id=booking.booking_id)

    booking.payment_status = "FAILED"
    booking.status = "pending"
    booking.save(update_fields=["payment_status", "status", "updated_at"])
    print(f"\nPHONEPE PAYMENT NOT COMPLETED\nSTATE: {status_data.get('state')}\nRESPONSE: {status_data}")
    messages.error(request, "Payment failed or was cancelled.")
    return redirect("base:devotee_booking_details", booking_id=booking.booking_id)


def home(request):
    return render(request, "landing/home.html")


def choose_role(request):
    if request.method == "POST":
        role = request.POST.get("role")
        if role not in dict(Profile.ROLE_CHOICES):
            messages.error(request, "Please select a valid role to continue.")
            return render(request, "registration/choose_role.html")
        request.session[ROLE_SESSION_KEY] = role
        return redirect("base:signup")
    return render(request, "registration/choose_role.html")


def signup(request):
    role = request.session.get(ROLE_SESSION_KEY)
    if not role:
        return redirect("base:choose_role")

    if request.method == "POST":
        form = RegistrationForm(request.POST, role=role)
        if form.is_valid():
            user = form.save()
            profile = Profile.objects.create(user=user, role=role, phone_number=form.cleaned_data["phone_number"])
            if role == "temple_admin":
                Temple.objects.create(
                    name=form.cleaned_data["temple_name"],
                    location=form.cleaned_data["temple_address"],
                    admin=profile,
                    status="pending",
                )
                notify_admins("New temple registration", f"{form.cleaned_data['temple_name']} registered by {user.get_full_name() or user.username}.")
            elif role == "priest":
                notify_admins("New priest registration", f"{user.get_full_name() or user.username} registered as a priest.")
            else:
                notify_admins("New user registration", f"{user.get_full_name() or user.username} joined as a devotee.")
            del request.session[ROLE_SESSION_KEY]
            messages.success(request, "Registration completed successfully. Please login.")
            return redirect("base:login")
    else:
        form = RegistrationForm(role=role)

    return render(request, "registration/signup.html", {
        "form": form,
        "role": role,
        "role_label": dict(Profile.ROLE_CHOICES).get(role),
    })

def login_view(request):

    if request.method == "POST":

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():

            user = form.get_user()

            login(request, user)

            role = getattr(
                getattr(user, "profile", None),
                "role",
                None
            )

            # ============================================
            # PRIEST LOGIN FLOW
            # ============================================

            if role == "priest":

                priest_profile, created = (
                    PriestProfile.objects.get_or_create(
                        profile=user.profile
                    )
                )

                # Profile not completed
                if (
                    not priest_profile.profile_photo
                    or not priest_profile.languages
                    or not priest_profile.specializations
                    or not priest_profile.service_locations
                    or not priest_profile.bank_name
                    or not priest_profile.account_holder_name
                    or not priest_profile.account_number
                    or not priest_profile.ifsc_code
                ):
                    return redirect(
                        "base:priest_profile_complete"
                    )

                # ========================================
                # PENDING
                # ========================================

                if priest_profile.status == "pending":

                    return redirect(
                        "base:priest_approval_pending"
                    )

                # ========================================
                # HOLD
                # ========================================

                if priest_profile.status == "hold":

                    return redirect(
                        "base:priest_approval_pending"
                    )

                # ========================================
                # REJECTED
                # ========================================

                if priest_profile.status == "rejected":

                    return redirect(
                        "base:priest_profile_complete"
                    )

                # ========================================
                # APPROVED
                # ========================================

                if priest_profile.status == "approved":

                    return redirect(
                        "base:priest_dashboard"
                    )

            # ============================================
            # OTHER USERS
            # ============================================

            return redirect("base:dashboard")

    else:

        form = AuthenticationForm()

    return render(
        request,
        "registration/login.html",
        {
            "form": form
        }
    )

@login_required
def logout_view(request):
    logout(request)
    messages.success(request, "Logged out successfully")
    return redirect("base:login")
@login_required
def dashboard(request):

    # =========================================================
    # GET USER ROLE
    # =========================================================

    role = getattr(
        getattr(request.user, "profile", None),
        "role",
        None
    )

    # =========================================================
    # PRIEST APPROVAL CHECK
    # =========================================================

    if role == "priest":

        priest_profile = getattr(
            request.user.profile,
            "priest_profile",
            None
        )

        if not priest_profile:
            return redirect(
                "base:priest_profile_complete"
            )

        if priest_profile.status == "hold":
            return redirect(
                "base:priest_approval_pending"
            )

        if priest_profile.status == "pending":
            return redirect(
                "base:priest_approval_pending"
            )

        if priest_profile.status == "rejected":
            return redirect(
                "base:priest_approval_pending"
            )

        if priest_profile.status == "approved":
            return redirect(
                "base:priest_dashboard"
            )

    # =========================================================
    # TEMPLE ADMIN APPROVAL CHECK
    # =========================================================

    if role == "temple_admin":

        temple = _get_admin_temple(request.user)

        if not temple or temple.status != "approved":
            return redirect(
                "base:temple_admin_registration_status"
            )

        return redirect(
            "base:temple_admin_dashboard"
        )

    # =========================================================
    # DASHBOARD TEMPLATES
    # =========================================================

    templates = {

        "devotee":
            "devotee/home.html",

        "priest":
            "dashboard/priest_dashboard.html",

        "temple_admin":
            "dashboard/temple_admin_dashboard.html",
    }

    # =========================================================
    # ACCESS CHECK
    # =========================================================

    if not (
        request.user.is_superuser
        or role in templates
    ):
        return redirect(
            "base:home"
        )

    # =========================================================
    # DEFAULT CONTEXT
    # =========================================================

    context = {}

    # =========================================================
    # DEVOTEE DASHBOARD
    # =========================================================

    if role == "devotee":

        # -----------------------------------------------------
        # UPCOMING BOOKING
        # -----------------------------------------------------

        upcoming_booking = (
            Booking.objects.filter(

                user=request.user,

                date__gte=timezone.now().date(),

                status__in=[
                    "pending",
                    "confirmed",
                    "assigned",
                ],

            )
            .select_related(
                "service",
                "samskara",
                "priest__user",
            )
            .order_by(
                "date",
                "created_at",
            )
            .first()
        )

        # -----------------------------------------------------
        # DEVOTEE CONTEXT
        # -----------------------------------------------------

        context = {

            # -------------------------------------------------
            # ACTIVE POOJA SERVICES
            # -------------------------------------------------

            "services":
                PoojaService.objects.filter(
                    is_active=True
                ),

            # -------------------------------------------------
            # UPCOMING BOOKING
            # -------------------------------------------------

            "upcoming_booking":
                upcoming_booking,

            # -------------------------------------------------
            # POPULAR POOJAS
            # -------------------------------------------------

            "popular_poojas":
                PoojaService.objects.filter(
                    category="pooja",
                    is_active=True
                )
                .order_by(
                    "-created_at"
                )[:4],

            # -------------------------------------------------
            # HOMAS
            # -------------------------------------------------

            "homas":
                PoojaService.objects.filter(
                    category="homa",
                    is_active=True
                )
                .order_by(
                    "-created_at"
                )[:4],

            # -------------------------------------------------
            # SAMSKARAS
            # -------------------------------------------------

            "samskaras":
                Samskara.objects.filter(
                    is_active=True
                )
                .order_by(
                    "-created_at"
                )[:6],

            # -------------------------------------------------
            # AGAMA TRAINING COURSES
            # -------------------------------------------------

            "agama_courses":
                AgamaCourse.objects.filter(
                    is_active=True
                )
                .order_by(
                    "-created_at"
                )[:6],
        }

    # =========================================================
    # ADMIN DASHBOARD (Super Admin only — temple_admin is
    # redirected to base:temple_admin_dashboard above)
    # =========================================================

    elif request.user.is_superuser:

        # =====================================================
        # TOTAL USERS
        # =====================================================

        total_users = Profile.objects.count()

        # =====================================================
        # TOTAL PRIESTS
        # =====================================================

        total_priests = Profile.objects.filter(
            role="priest"
        ).count()

        # =====================================================
        # TOTAL TEMPLES
        # =====================================================

        total_temples = Temple.objects.count()

        # =====================================================
        # TOTAL POOJA SERVICES
        # =====================================================

        total_services = PoojaService.objects.count()

        # =====================================================
        # TOTAL SAMSKARAS
        # =====================================================

        total_samskaras = Samskara.objects.filter(
            is_active=True
        ).count()

        # =====================================================
        # TOTAL AGAMA COURSES
        # =====================================================

        total_agama_courses = AgamaCourse.objects.count()

        # =====================================================
        # TOTAL BOOKINGS
        # =====================================================
        # This includes both normal Pooja/Homa bookings
        # and Samskara bookings because both use Booking.

        total_bookings = Booking.objects.filter(
            status__in=[
                "confirmed",
                "assigned",
                "completed",
            ]
        ).count()

        # =====================================================
        # RECENT BOOKINGS
        # =====================================================

        recent_bookings = (
            Booking.objects
            .select_related(
                "user",
                "service",
                "samskara",
                "priest__user",
            )
            .order_by(
                "-created_at"
            )[:5]
        )

        # =====================================================
        # TOTAL AGAMA ENROLLMENTS
        # =====================================================

        total_agama_enrollments = (
            AgamaEnrollment.objects.count()
        )

        # =====================================================
        # RECENT AGAMA COURSE BOOKINGS
        # =====================================================

        recent_agama_enrollments = (
            AgamaEnrollment.objects
            .select_related(
                "user",
                "course",
            )
            .order_by(
                "-created_at"
            )[:5]
        )

        # =====================================================
        # PENDING AGAMA PAYMENTS
        # =====================================================

        pending_agama_enrollments = (
            AgamaEnrollment.objects.filter(
                payment_status="PENDING"
            ).count()
        )

        # =====================================================
        # SUCCESSFUL AGAMA PAYMENTS
        # =====================================================

        successful_agama_enrollments = (
            AgamaEnrollment.objects.filter(
                payment_status="SUCCESS"
            ).count()
        )

        # =====================================================
        # ADMIN CONTEXT
        # =====================================================

        context = {

            # -------------------------------------------------
            # GENERAL DASHBOARD
            # -------------------------------------------------

            "total_users":
                total_users,

            "total_priests":
                total_priests,

            "total_temples":
                total_temples,

            "total_services":
                total_services,

            "total_samskaras":
                total_samskaras,

            "total_bookings":
                total_bookings,

            "recent_bookings":
                recent_bookings,

            # -------------------------------------------------
            # AGAMA COURSES
            # -------------------------------------------------

            "total_agama_courses":
                total_agama_courses,

            # -------------------------------------------------
            # AGAMA ENROLLMENTS
            # -------------------------------------------------

            "total_agama_enrollments":
                total_agama_enrollments,

            "recent_agama_enrollments":
                recent_agama_enrollments,

            "pending_agama_enrollments":
                pending_agama_enrollments,

            "successful_agama_enrollments":
                successful_agama_enrollments,

            # -------------------------------------------------
            # NAVIGATION
            # -------------------------------------------------

            "active_nav":
                "overview",
        }

    # =========================================================
    # RENDER DASHBOARD
    # =========================================================

    return render(
        request,
        templates.get(
            role,
            "dashboard/admin_dashboard.html"
        ),
        context,
    )
def _is_platform_admin(user):
    return user.is_superuser


def _get_admin_temple(user):
    profile = getattr(user, "profile", None)
    if not profile or profile.role != "temple_admin":
        return None
    return Temple.objects.filter(admin=profile).first()

@login_required
def users_list(request):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    query = request.GET.get("q", "").strip()

    # ONLY DEVOTEES
    profiles = (
        Profile.objects
        .filter(role="devotee")
        .select_related("user")
        .order_by("-user__date_joined")
    )

    if query:
        profiles = profiles.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__username__icontains=query)
            | Q(user__email__icontains=query)
            | Q(phone_number__icontains=query)
        )

    paginator = Paginator(profiles, 10)

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    elided_range = paginator.get_elided_page_range(
        page_obj.number,
        on_each_side=1,
        on_ends=1
    )

    return render(
        request,
        "dashboard/users_list.html",
        {
            "page_obj": page_obj,
            "elided_range": elided_range,
            "query": query,
            "total_count": profiles.count(),
            "active_nav": "users",
        }
    )

@login_required
def user_detail(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    profile = get_object_or_404(Profile.objects.select_related("user"), pk=pk, role="devotee")

    if request.method == "POST":
        profile.user.first_name = request.POST.get("first_name", "").strip()
        profile.user.last_name = request.POST.get("last_name", "").strip()
        profile.user.email = request.POST.get("email", "").strip()
        profile.user.save(update_fields=["first_name", "last_name", "email"])

        profile.phone_number = request.POST.get("phone_number", "").strip()
        profile.save(update_fields=["phone_number"])

        messages.success(request, "User updated successfully.")
        return redirect("base:user_detail", pk=profile.pk)

    bookings = Booking.objects.filter(user=profile.user).select_related("service", "samskara", "priest__user").order_by("-created_at")

    return render(request, "dashboard/user_detail.html", {
        "profile": profile,
        "bookings": bookings,
        "active_nav": "users",
    })

@login_required
def toggle_user_active(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    profile = get_object_or_404(Profile.objects.select_related("user"), pk=pk, role="devotee")

    if request.method == "POST":
        profile.user.is_active = not profile.user.is_active
        profile.user.save(update_fields=["is_active"])
        messages.success(request, f"User {'activated' if profile.user.is_active else 'deactivated'} successfully.")

    return redirect("base:user_detail", pk=profile.pk)

@login_required
def priests_list(request):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    query = request.GET.get("q", "").strip()

    priests = (
        PriestProfile.objects
        .select_related("profile__user")
        .order_by("-created_at")
    )

    if query:
        priests = priests.filter(
            Q(profile__user__first_name__icontains=query)
            | Q(profile__user__last_name__icontains=query)
            | Q(profile__user__username__icontains=query)
            | Q(profile__user__email__icontains=query)
            | Q(profile__phone_number__icontains=query)
        )

    paginator = Paginator(priests, 10)

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    elided_range = paginator.get_elided_page_range(
        page_obj.number,
        on_each_side=1,
        on_ends=1,
    )

    return render(
        request,
        "dashboard/priests_list.html",
        {
            "page_obj": page_obj,
            "elided_range": elided_range,
            "query": query,
            "total_count": priests.count(),
            "active_nav": "priests",
        },
    )


@login_required
def priest_detail(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    priest = get_object_or_404(PriestProfile.objects.select_related("profile__user"), pk=pk)
    bookings = Booking.objects.filter(priest=priest.profile).select_related("service", "samskara", "user").order_by("-created_at")

    return render(request, "dashboard/priest_detail.html", {
        "priest": priest,
        "bookings": bookings,
        "active_nav": "priests",
    })

@login_required
def temples_list(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    query = request.GET.get("q", "").strip()
    temples = Temple.objects.select_related("admin__user")
    if query:
        temples = temples.filter(Q(name__icontains=query) | Q(location__icontains=query) | Q(deity__icontains=query))

    paginator = Paginator(temples, 10)
    page_obj = paginator.get_page(request.GET.get("page"))
    elided_range = paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1)

    return render(request, "dashboard/temples_list.html", {
        "page_obj": page_obj, "elided_range": elided_range, "query": query,
        "total_count": temples.count(), "active_nav": "temples",
    })



@login_required
def edit_temple(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    temple = get_object_or_404(Temple, pk=pk)

    if request.method == "POST":
        temple.name = request.POST.get("name", "").strip()
        temple.deity = request.POST.get("deity", "").strip()
        temple.location = request.POST.get("location", "").strip()
        temple.contact_number = request.POST.get("contact_number", "").strip()
        temple.description = request.POST.get("description", "").strip()
        temple.save()
        messages.success(request, "Temple updated successfully.")
        return redirect("base:temples_list")

    return render(request, "dashboard/edit_temple.html", {
        "temple": temple,
        "active_nav": "temples",
    })

@login_required
def toggle_temple_active(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    temple = get_object_or_404(Temple, pk=pk)

    if request.method == "POST":
        temple.is_active = not temple.is_active
        temple.save(update_fields=["is_active"])
        messages.success(request, f"Temple {'activated' if temple.is_active else 'deactivated'} successfully.")

    return redirect("base:edit_temple", pk=temple.pk)


@login_required
def approve_temple(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    temple = get_object_or_404(Temple, pk=pk)
    temple.status = "approved"
    temple.rejection_reason = ""
    temple.save(update_fields=["status", "rejection_reason"])

    if temple.admin:
        notify_user(temple.admin.user, "Temple approved", f"Your temple '{temple.name}' has been approved. You can now access your Temple Admin Dashboard.")

    messages.success(request, "Temple approved successfully.")
    return redirect("base:edit_temple", pk=temple.pk)


@login_required
def reject_temple(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    temple = get_object_or_404(Temple, pk=pk)

    if request.method == "POST":
        reason = request.POST.get("rejection_reason", "").strip()
        temple.status = "rejected"
        temple.rejection_reason = reason
        temple.save(update_fields=["status", "rejection_reason"])

        if temple.admin:
            notify_user(temple.admin.user, "Temple registration action required", reason or "Please update your temple registration information.")

        messages.success(request, "Temple rejected.")

    return redirect("base:edit_temple", pk=temple.pk)

@login_required
def service_list(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    query = request.GET.get("q", "").strip()
    services = PoojaService.objects.all().order_by("name")
    if query:
        services = services.filter(Q(name__icontains=query) | Q(category__icontains=query))

    paginator = Paginator(services, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "dashboard/service_list.html", {
        "page_obj": page_obj, "query": query, "total_count": services.count(), "active_nav": "services",
    })


@login_required
def add_service(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    if request.method == "POST":
        form = PoojaServiceForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Service added successfully.")
            return redirect("base:service_list")
    else:
        form = PoojaServiceForm()

    return render(request, "dashboard/service_form.html", {"form": form, "title": "Add Service", "active_nav": "services"})


@login_required
def edit_service(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    service = get_object_or_404(PoojaService, pk=pk)
    if request.method == "POST":
        form = PoojaServiceForm(request.POST, request.FILES, instance=service)
        if form.is_valid():
            form.save()
            messages.success(request, "Service updated successfully.")
            return redirect("base:service_list")
    else:
        form = PoojaServiceForm(instance=service)

    return render(request, "dashboard/service_form.html", {"form": form, "title": "Edit Service", "active_nav": "services"})


@login_required
def delete_service(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    service = get_object_or_404(PoojaService, pk=pk)
    service.delete()
    messages.success(request, "Service deleted successfully.")
    return redirect("base:service_list")


@login_required
def book_service(request, pk):
    service = get_object_or_404(PoojaService, pk=pk, is_active=True)
    return redirect(f"{reverse('base:devotee_book_pooja')}?service_id={service.id}")


@login_required
def bookings_view(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    payment_status = request.GET.get("payment_status", "").strip()

    bookings = Booking.objects.exclude(flow="consultancy").select_related(
        "user",
        "service",
        "samskara",
        "priest__user"
    ).order_by("-created_at")

    if query:
        bookings = bookings.filter(
            Q(booking_id__icontains=query)
            | Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__username__icontains=query)
            | Q(priest__user__first_name__icontains=query)
            | Q(priest__user__last_name__icontains=query)
            | Q(service__name__icontains=query)
            | Q(samskara__name__icontains=query)
        )
    if status:
        bookings = bookings.filter(status=status)
    if payment_status:
        bookings = bookings.filter(payment_status=payment_status)

    today = timezone.now().date()

    total_bookings = Booking.objects.filter(
        created_at__year=today.year,
        created_at__month=today.month
    ).count()

    pending_assignment = Booking.objects.filter(
        status__in=["pending", "confirmed"],
        priest__isnull=True
    ).count()

    completed = Booking.objects.filter(
        status="completed"
    ).count()

    cancelled = Booking.objects.filter(
        status="cancelled"
    ).count()

    priests = Profile.objects.filter(
        role="priest"
    ).select_related("user")

    paginator = Paginator(bookings, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "dashboard/bookings.html",
        {
            "page_obj": page_obj,
            "bookings": page_obj,
            "query": query,
            "status": status,
            "payment_status": payment_status,
            "status_choices": Booking.STATUS_CHOICES,
            "payment_status_choices": Booking.PAYMENT_STATUS_CHOICES,
            "total_bookings": total_bookings,
            "pending_assignment": pending_assignment,
            "completed": completed,
            "cancelled": cancelled,
            "priests": priests,
        }
    )
# ── Services ──
@login_required
def poojas_view(request):

    poojas = (
        PoojaService.objects
        .filter(category="pooja")
        .order_by("-created_at")
    )

    paginator = Paginator(
        poojas,
        9
    )

    page_number = request.GET.get("page")

    page_obj = paginator.get_page(
        page_number
    )

    return render(
        request,
        "dashboard/poojas.html",
        {
            "page_obj": page_obj,
        }
    )

@login_required
def hire_priest_view(request):
    return render(request, "dashboard/hire_priest.html")

@login_required
def homas_view(request):

    homas = (
        PoojaService.objects
        .filter(category="homa")
        .order_by("-created_at")
    )

    return render(
        request,
        "dashboard/homas.html",
        {
            "homas": homas,
        }
    )

@login_required
def samskaras_view(request):

    samskaras = Samskara.objects.all().order_by("-created_at")

    return render(
        request,
        "dashboard/samskaras.html",
        {
            "samskaras": samskaras,
        }
    )

@login_required
def add_samskara(request):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    if request.method == "POST":

        name = request.POST.get("name", "").strip()
        price = request.POST.get("price") or None
        category = request.POST.get("category", "").strip()
        description = request.POST.get("description", "").strip()
        image = request.FILES.get("image")

        if not name:
            messages.error(
                request,
                "Samskara name is required."
            )

            return render(
                request,
                "dashboard/add_samskara.html"
            )

        if not category:
            messages.error(
                request,
                "Please select a category."
            )

            return render(
                request,
                "dashboard/add_samskara.html"
            )

        Samskara.objects.create(
            name=name,
            price=price,
            category=category,
            description=description,
            image=image,
            is_active=True,
        )

        messages.success(
            request,
            "Samskara added successfully."
        )

        return redirect("base:samskaras")

    return render(
        request,
        "dashboard/add_samskara.html"
    )

@login_required
def view_samskara(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    samskara = get_object_or_404(
        Samskara,
        pk=pk
    )

    return render(
        request,
        "dashboard/view_samskara.html",
        {
            "samskara": samskara,
        }
    )
@login_required
def edit_samskara(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    samskara = get_object_or_404(
        Samskara,
        pk=pk
    )

    if request.method == "POST":

        samskara.name = request.POST.get("name", "").strip()

        price = request.POST.get("price", "").strip()

        samskara.price = price if price else None

        samskara.category = request.POST.get(
            "category",
            ""
        )

        samskara.description = request.POST.get(
            "description",
            ""
        ).strip()

        if request.FILES.get("image"):
            samskara.image = request.FILES["image"]

        samskara.save()

        messages.success(
            request,
            "Samskara updated successfully."
        )

        return redirect("base:samskaras")

    return render(
        request,
        "dashboard/edit_samskara.html",
        {
            "samskara": samskara
        }
    )

@login_required
def delete_samskara(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    samskara = get_object_or_404(
        Samskara,
        pk=pk
    )

    if request.method == "POST":
        samskara.delete()
        messages.success(request, "Samskara deleted successfully.")

    return redirect("base:samskaras")

@login_required
def agama_view(request):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    agama_courses = AgamaCourse.objects.all().order_by("-created_at")

    return render(
        request,
        "dashboard/agama.html",
        {
            "agama_courses": agama_courses,
            "active_nav": "agama",
        }
    )

@login_required
def add_agama_course(request):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    # =====================================================
    # SAVE COURSE
    # =====================================================

    if request.method == "POST":

        name = request.POST.get("name", "").strip()
        price = request.POST.get("price") or 0
        duration = request.POST.get("duration", "1 Week").strip()
        course_format = request.POST.get("course_format", "online")
        trainer = request.POST.get("trainer", "").strip()
        description = request.POST.get("description", "").strip()
        icon = request.POST.get("icon", "📖").strip()
        image = request.FILES.get("image")

        if not name:
            messages.error(
                request,
                "Course name is required."
            )

            return render(
                request,
                "dashboard/add_agama_course.html"
            )

        AgamaCourse.objects.create(
            name=name,
            price=price,
            duration=duration,
            course_format=course_format,
            trainer=trainer,
            description=description,
            icon=icon,
            image=image,
            is_active=True,
        )

        messages.success(
            request,
            "Agama course added successfully."
        )

        return redirect("base:agama")

    # =====================================================
    # SHOW ADD COURSE PAGE
    # =====================================================

    return render(
        request,
        "dashboard/add_agama_course.html"
    )
@login_required
def view_agama_course(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    course = get_object_or_404(
        AgamaCourse,
        pk=pk
    )

    return render(
        request,
        "dashboard/view_agama_course.html",
        {
            "course": course,
        }
    )


@login_required
def edit_agama_course(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    course = get_object_or_404(
        AgamaCourse,
        pk=pk
    )

    if request.method == "POST":

        course.name = request.POST.get("name", "").strip()
        course.price = request.POST.get("price") or 0
        course.duration = request.POST.get("duration", "").strip()
        course.trainer = request.POST.get("trainer", "").strip()
        course.description = request.POST.get("description", "").strip()
        course.is_active = request.POST.get("is_active") == "on"

        if request.FILES.get("image"):
            course.image = request.FILES["image"]

        course.save()

        messages.success(request, "Agama course updated successfully.")

        return redirect(
            "base:agama"
        )

    return render(
        request,
        "dashboard/edit_agama_course.html",
        {
            "course": course,
        }
    )

@login_required
def delete_agama_course(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    course = get_object_or_404(
        AgamaCourse,
        pk=pk
    )

    if request.method == "POST":

        course.delete()

        messages.success(
            request,
            "Agama course deleted successfully."
        )

    return redirect("base:agama")

@login_required
def consultancy_view(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()

    requests_qs = Booking.objects.filter(flow="consultancy").select_related("user").order_by("-created_at")

    if query:
        requests_qs = requests_qs.filter(
            Q(booking_id__icontains=query)
            | Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(notes__icontains=query)
        )
    if status:
        requests_qs = requests_qs.filter(status=status)

    paginator = Paginator(requests_qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "dashboard/consultancy.html", {
        "page_obj": page_obj,
        "query": query,
        "status": status,
        "status_choices": Booking.STATUS_CHOICES,
        "active_nav": "consultancy",
    })


# ── Finance ──
@login_required
def payments_view(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    query = request.GET.get("q", "").strip()
    payment_status = request.GET.get("payment_status", "").strip()

    bookings = Booking.objects.select_related("user", "service", "samskara").order_by("-created_at")
    enrollments = AgamaEnrollment.objects.select_related("user", "course").order_by("-created_at")

    if query:
        bookings = bookings.filter(
            Q(booking_id__icontains=query) | Q(transaction_id__icontains=query)
            | Q(user__first_name__icontains=query) | Q(user__last_name__icontains=query)
        )
        enrollments = enrollments.filter(
            Q(transaction_id__icontains=query) | Q(merchant_order_id__icontains=query)
            | Q(name__icontains=query)
        )
    if payment_status:
        bookings = bookings.filter(payment_status=payment_status)
        enrollments = enrollments.filter(payment_status=payment_status)

    successful_amount = (
        Booking.objects.filter(payment_status="SUCCESS").aggregate(total=Sum("amount"))["total"] or 0
    ) + (
        AgamaEnrollment.objects.filter(payment_status="SUCCESS").aggregate(total=Sum("amount"))["total"] or 0
    )
    successful_count = Booking.objects.filter(payment_status="SUCCESS").count() + AgamaEnrollment.objects.filter(payment_status="SUCCESS").count()
    pending_count = Booking.objects.filter(payment_status="PENDING").count() + AgamaEnrollment.objects.filter(payment_status="PENDING").count()
    failed_count = Booking.objects.filter(payment_status="FAILED").count() + AgamaEnrollment.objects.filter(payment_status="FAILED").count()

    return render(request, "dashboard/payments.html", {
        "bookings": bookings[:100],
        "enrollments": enrollments[:100],
        "query": query,
        "payment_status": payment_status,
        "payment_status_choices": Booking.PAYMENT_STATUS_CHOICES,
        "successful_amount": successful_amount,
        "successful_count": successful_count,
        "pending_count": pending_count,
        "failed_count": failed_count,
        "active_nav": "payments",
    })


# ── System & Content ──
@login_required
def notifications_view(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    notifications = Notification.objects.filter(audience="admin")
    notifications.filter(is_read=False).update(is_read=True)

    return render(request, "dashboard/notifications.html", {
        "notifications": notifications[:50],
        "active_nav": "notifications",
    })

@login_required
def profile_view(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    password_form = PasswordChangeForm(request.user)

    if request.method == "POST":
        if "update_profile" in request.POST:
            request.user.first_name = request.POST.get("first_name", "").strip()
            request.user.last_name = request.POST.get("last_name", "").strip()
            request.user.email = request.POST.get("email", "").strip()
            request.user.save(update_fields=["first_name", "last_name", "email"])

            profile, _ = Profile.objects.get_or_create(user=request.user, defaults={"role": "temple_admin"})
            profile.phone_number = request.POST.get("phone_number", "").strip()
            profile.save(update_fields=["phone_number"])

            messages.success(request, "Profile updated successfully.")
            return redirect("base:profile")

        if "change_password" in request.POST:
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed successfully.")
                return redirect("base:profile")
            messages.error(request, "Please correct the errors below.")

    return render(request, "dashboard/profile.html", {
        "password_form": password_form,
        "active_nav": "profile",
    })

@login_required
def admin_chat_list(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    query = request.GET.get("q", "").strip()

    devotee_ids = (
        SupportMessage.objects.values_list("devotee_id", flat=True).distinct()
    )
    devotees = Profile.objects.filter(role="devotee", user_id__in=devotee_ids).select_related("user")

    if query:
        devotees = devotees.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__username__icontains=query)
            | Q(user__email__icontains=query)
            | Q(phone_number__icontains=query)
        )

    conversations = []
    for profile in devotees:
        thread = SupportMessage.objects.filter(devotee=profile.user)
        conversations.append({
            "profile": profile,
            "last_message": thread.last(),
            "unread_count": thread.filter(sender_role="devotee", is_read=False).count(),
        })
    conversations.sort(key=lambda c: c["last_message"].created_at if c["last_message"] else timezone.now(), reverse=True)

    return render(request, "dashboard/chat_list.html", {
        "conversations": conversations,
        "query": query,
        "active_nav": "chat",
    })

@login_required
def admin_chat_detail(request, user_id):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    devotee = get_object_or_404(User, pk=user_id, profile__role="devotee")

    if request.method == "POST":
        message = request.POST.get("message", "").strip()
        if message:
            SupportMessage.objects.create(
                devotee=devotee,
                sender_role="admin",
                sender=request.user,
                message=message,
            )
        return redirect("base:admin_chat_detail", user_id=devotee.id)

    SupportMessage.objects.filter(devotee=devotee, sender_role="devotee", is_read=False).update(is_read=True)

    return render(request, "dashboard/chat_detail.html", {
        "devotee": devotee,
        "chat_messages": SupportMessage.objects.filter(devotee=devotee),
        "active_nav": "chat",
    })


# ── Devotee Module (frontend-only, independent of the admin dashboard) ──

# Agama Training / Samskaras have no dedicated model yet — mirrors the same
# hardcoded catalogue already used on the devotee/agama_training.html and
# devotee/samskaras.html listing pages, so Home links land on identical offers.
FEATURED_AGAMA_COURSES = [
    {
        "name": "Agama Foundation",
        "trainer": "Acharya Venkatesh",
        "duration": "8 weeks",
        "price": "4,999",
        "image": "images/temple/priest-training-group.jpeg",
        "booking_qs": "flow=agama&service=Agama+Foundation&price=%E2%82%B94%2C999&duration=8+weeks",
    },
    {
        "name": "Advanced Ritual Practice",
        "trainer": "Acharya Subramanya",
        "duration": "12 weeks",
        "price": "8,999",
        "image": "images/temple/homa-fire-ceremony.jpg",
        "booking_qs": "flow=agama&service=Advanced+Ritual+Practice&price=%E2%82%B98%2C999&duration=12+weeks",
    },
    {
        "name": "Temple Administration",
        "trainer": "Acharya Ramaswamy",
        "duration": "4 weeks",
        "price": "3,499",
        "image": "images/temple/temple-services-projects.jpg",
        "booking_qs": "flow=agama&service=Temple+Administration&price=%E2%82%B93%2C499&duration=4+weeks",
    },
]

FEATURED_SAMSKARAS = [
    {
        "name": "Gruhapravesha",
        "description": "Housewarming ceremony for a new home.",
        "duration": "2 Hours",
        "price": "1,800",
        "image": "images/samskaras.png",
        "booking_qs": "flow=samskara&service=Gruhapravesha&price=%E2%82%B91%2C800&duration=2+Hours",
    },
    {
        "name": "Vivaha",
        "description": "Traditional Vedic wedding ceremony.",
        "duration": "Full Day",
        "price": None,
        "image": "images/temple/temple-ceremony.jpg",
        "booking_qs": "flow=samskara&service=Vivaha&price=Custom+quote&duration=Full+Day",
    },
    {
        "name": "Namakarana",
        "description": "Naming ceremony for a newborn.",
        "duration": "1 Hour",
        "price": "1,500",
        "image": "images/temple/gallery-home-altar.jpg",
        "booking_qs": "flow=samskara&service=Namakarana&price=%E2%82%B91%2C500&duration=1+Hour",
    },
    {
        "name": "Upanayana",
        "description": "Sacred thread ceremony marking formal learning.",
        "duration": "Half Day",
        "price": "3,500",
        "image": "images/temple/priest-training-group.jpeg",
        "booking_qs": "flow=samskara&service=Upanayana&price=%E2%82%B93%2C500&duration=Half+Day",
    },
]

@login_required
def devotee_home(request):

    # =========================================================
    # POPULAR POOJAS
    # =========================================================

    popular_poojas = PoojaService.objects.filter(
        category="pooja",
        is_active=True
    ).order_by("-created_at")[:4]

    # =========================================================
    # HOMAS
    # =========================================================

    homas = PoojaService.objects.filter(
        category="homa",
        is_active=True
    ).order_by("-created_at")[:4]

    # =========================================================
    # FEATURED PRIESTS
    # =========================================================

    featured_priests = PriestProfile.objects.filter(
        status="approved",
        profile__role="priest"
    ).select_related(
        "profile__user"
    ).order_by("-created_at")[:4]

    # =========================================================
    # UPCOMING BOOKING
    # =========================================================

    upcoming_booking = Booking.objects.filter(
        user=request.user,
        date__gte=timezone.now().date(),
        status__in=[
            "pending",
            "confirmed",
            "assigned",
        ]
    ).select_related(
        "service",
        "priest__user"
    ).order_by(
        "date",
        "created_at"
    ).first()

    # =========================================================
    # AGAMA COURSES
    # =========================================================

    agama_courses = AgamaCourse.objects.filter(
        is_active=True
    ).order_by("-created_at")[:6]

    # =========================================================
    # SAMSKARAS
    # =========================================================

    samskaras = Samskara.objects.filter(
        is_active=True
    ).order_by("-created_at")[:6]

    # =========================================================
    # RENDER
    # =========================================================

    return render(
        request,
        "devotee/home.html",
        {
            "popular_poojas": popular_poojas,
            "homas": homas,
            "featured_priests": featured_priests,
            "upcoming_booking": upcoming_booking,
            "agama_courses": agama_courses,
            "samskaras": samskaras,
        }
    )

def devotee_about(request):
    return render(request, "devotee/about.html")

@login_required
def devotee_services(request):

    services = PoojaService.objects.filter(
        is_active=True
    ).order_by("name")

    pooja_services = services.filter(
        category="pooja"
    )

    homa_services = services.filter(
        category="homa"
    )

    samskara_services = services.filter(
        category="ceremony"
    )

    abhisheka_services = services.filter(
        category="abhisheka"
    )

    festival_services = services.filter(
        category="festival"
    )

    other_services = services.filter(
        category="other"
    )

    context = {
        "pooja_services": pooja_services,
        "homa_services": homa_services,
        "samskara_services": samskara_services,
        "abhisheka_services": abhisheka_services,
        "festival_services": festival_services,
        "other_services": other_services,
    }

    return render(
        request,
        "devotee/services.html",
        context
    )

def devotee_service_details(request):
    service = None
    service_id = request.GET.get("service_id")
    if service_id:
        service = get_object_or_404(PoojaService, pk=service_id, is_active=True)

    related = PoojaService.objects.filter(is_active=True)
    if service:
        related = related.filter(category=service.category).exclude(pk=service.pk)
    related = related[:4]

    return render(request, "devotee/service_details.html", {
        "service": service,
        "related_services": related,
    })

def devotee_poojas(request):
    services = PoojaService.objects.filter(category="pooja", is_active=True).order_by("name")
    return render(request, "devotee/poojas.html", {"services": services})

def devotee_homas(request):
    services = PoojaService.objects.filter(category="homa", is_active=True).order_by("name")
    return render(request, "devotee/homas.html", {"services": services})

@login_required
def devotee_samskaras(request):

    samskaras = (
        Samskara.objects
        .filter(is_active=True)
        .order_by("name")
    )

    return render(
        request,
        "devotee/samskaras.html",
        {
            "samskaras": samskaras,
        }
    )

@login_required
def devotee_priests(request):

    # Only approved priests should be visible to devotees
    priests = (
        PriestProfile.objects
        .filter(
            status="approved",
            profile__role="priest",
        )
        .select_related(
            "profile__user",
        )
        .order_by(
            "-created_at"
        )
    )

    # Optional language filter
    language = request.GET.get("language", "").strip()

    if language:
        priests = priests.filter(
            languages__icontains=language
        )

    return render(
        request,
        "devotee/priests.html",
        {
            "priests": priests,
            "selected_language": language,
        }
    )

@login_required
def devotee_priest_profile(request):

    priest_id = request.GET.get("priest")

    if not priest_id:
        return redirect("base:devotee_priests")

    priest = get_object_or_404(
        PriestProfile.objects.select_related(
            "profile__user"
        ),
        pk=priest_id,
        profile__role="priest",
        status="approved",
    )

    return render(
        request,
        "devotee/priest_profile.html",
        {
            "priest": priest,
        }
    )

def devotee_temple_consultancy(request):
    return render(request, "devotee/temple_consultancy.html")

def devotee_priest_registration(request):
    return render(request, "devotee/priest_registration.html")

def devotee_temple_registration(request):
    return render(request, "devotee/temple_registration.html")

@login_required
def devotee_agama_training(request):

    # =========================================================
    # ACTIVE AGAMA COURSES
    # =========================================================

    agama_courses = (
        AgamaCourse.objects
        .filter(
            is_active=True
        )
        .order_by(
            "-created_at"
        )
    )

    # =========================================================
    # FACULTY / TRAINERS
    # Get unique trainers from active courses
    # =========================================================

    trainers = (
        AgamaCourse.objects
        .filter(
            is_active=True
        )
        .exclude(
            trainer__isnull=True
        )
        .exclude(
            trainer=""
        )
        .values(
            "trainer"
        )
        .distinct()
    )

    return render(
        request,
        "devotee/agama_training.html",
        {
            "agama_courses": agama_courses,
            "trainers": trainers,
        }
    )
@login_required
def devotee_booking_history(request):

    # =========================================================
    # NORMAL POOJA + SAMSKARA BOOKINGS
    # =========================================================

    bookings = (
        Booking.objects
        .filter(user=request.user)
        .select_related(
            "service",
            "priest__user"
        )
        .order_by("-created_at")
    )

    # =========================================================
    # AGAMA ENROLLMENTS
    # =========================================================

    agama_enrollments = (
        AgamaEnrollment.objects
        .filter(user=request.user)
        .select_related(
            "course"
        )
        .order_by("-created_at")
    )

    # =========================================================
    # RENDER
    # =========================================================

    return render(
        request,
        "devotee/booking_history.html",
        {
            "bookings": bookings,
            "agama_enrollments": agama_enrollments,
        }
    )
    
@login_required
def devotee_booking_details(request, booking_id):
    booking = get_object_or_404(Booking, booking_id=booking_id, user=request.user)
    return render(request, "devotee/booking_details.html", {"booking": booking})

@login_required
def devotee_profile(request):
    password_form = PasswordChangeForm(request.user)

    if request.method == "POST":
        if "update_profile" in request.POST:
            full_name = request.POST.get("full_name", "").strip()
            first_name, _, last_name = full_name.partition(" ")
            request.user.first_name = first_name
            request.user.last_name = last_name
            request.user.email = request.POST.get("email", "").strip()
            request.user.save(update_fields=["first_name", "last_name", "email"])

            profile, _ = Profile.objects.get_or_create(user=request.user, defaults={"role": "devotee"})
            profile.phone_number = request.POST.get("phone_number", "").strip()
            profile.save(update_fields=["phone_number"])

            messages.success(request, "Profile updated successfully.")
            return redirect("base:devotee_profile")

        if "change_password" in request.POST:
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed successfully.")
                return redirect("base:devotee_profile")
            messages.error(request, "Please correct the errors below.")

    bookings = Booking.objects.filter(user=request.user)

    return render(request, "devotee/profile.html", {
        "password_form": password_form,
        "total_bookings": bookings.count(),
        "completed_bookings": bookings.filter(status="completed").count(),
        "active": "devotee_profile",
    })

@login_required
def devotee_notifications(request):
    notifications = Notification.objects.filter(audience="devotee", recipient=request.user)
    notifications.filter(is_read=False).update(is_read=True)

    return render(request, "devotee/notifications.html", {
        "notifications": notifications[:50],
        "active": "devotee_notifications",
    })

def devotee_contact(request):
    return render(request, "devotee/contact.html")

@login_required
def devotee_chat(request):
    if request.method == "POST":
        message = request.POST.get("message", "").strip()
        if message:
            SupportMessage.objects.create(
                devotee=request.user,
                sender_role="devotee",
                sender=request.user,
                message=message,
            )
        return redirect("base:devotee_chat")

    SupportMessage.objects.filter(devotee=request.user, sender_role="admin", is_read=False).update(is_read=True)

    return render(request, "devotee/chat.html", {
        "chat_messages": SupportMessage.objects.filter(devotee=request.user),
        "active": "devotee_chat",
    })

@login_required
def devotee_payments(request):
    bookings = Booking.objects.filter(user=request.user).select_related("service", "samskara").order_by("-created_at")
    enrollments = AgamaEnrollment.objects.filter(user=request.user).select_related("course").order_by("-created_at")

    return render(request, "devotee/payments.html", {
        "bookings": bookings,
        "enrollments": enrollments,
        "active": "devotee_payments",
    })

def devotee_privacy(request):
    return render(request, "devotee/privacy.html")

def devotee_terms(request):
    return render(request, "devotee/terms.html")


# ── Priest Portal (frontend-only, independent of the admin dashboard) ──
def priest_registration(request):
    return render(request, "priest/registration.html")

def priest_registration_status(request):
    priest_profile = None
    if request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        if profile and profile.role == "priest":
            priest_profile = getattr(profile, "priest_profile", None)
    return render(request, "priest/registration_status.html", {"priest_profile": priest_profile})

def _get_priest_profile(request):
    """Returns the logged-in user's own approved PriestProfile, or None."""
    profile = getattr(request.user, "profile", None)
    if not profile or profile.role != "priest":
        return None
    priest_profile = getattr(profile, "priest_profile", None)
    if not priest_profile or priest_profile.status != "approved":
        return None
    return priest_profile


def _booking_data_cat(booking, today):
    cats = set()
    if booking.status in ("pending", "confirmed"):
        cats.add("new")
    if booking.status == "completed":
        cats.add("completed")
    elif booking.status == "cancelled":
        cats.add("cancelled")
    else:
        if booking.date == today:
            cats.add("today")
        elif booking.date and booking.date > today:
            cats.add("upcoming")
    return " ".join(sorted(cats)) or "upcoming"


@login_required
def priest_dashboard(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    profile = priest_profile.profile
    bookings = Booking.objects.filter(priest=profile).select_related("service", "samskara", "user")
    today = timezone.now().date()

    context = {
        "priest_profile": priest_profile,
        "new_requests": bookings.filter(status__in=["pending", "confirmed"]).order_by("date")[:5],
        "today_bookings": bookings.filter(status="assigned", date=today).order_by("time_slot"),
        "upcoming_bookings": bookings.filter(status="assigned", date__gt=today).order_by("date")[:5],
        "new_requests_count": bookings.filter(status__in=["pending", "confirmed"]).count(),
        "today_count": bookings.filter(date=today, status="assigned").count(),
        "upcoming_count": bookings.filter(status="assigned", date__gte=today).count(),
        "completed_count": bookings.filter(status="completed").count(),
        "cancelled_count": bookings.filter(status="cancelled").count(),
        "recent_notifications": Notification.objects.filter(audience="devotee", recipient=request.user)[:5],
    }
    return render(request, "priest/dashboard.html", context)


@login_required
def priest_bookings(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    today = timezone.now().date()
    bookings = (
        Booking.objects.filter(priest=priest_profile.profile)
        .select_related("service", "samskara", "user")
        .order_by("-date", "-created_at")
    )
    for booking in bookings:
        booking.data_cat = _booking_data_cat(booking, today)

    return render(request, "priest/bookings.html", {"bookings": bookings, "priest_profile": priest_profile})


@login_required
def priest_booking_detail(request, booking_id):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    booking = get_object_or_404(
        Booking.objects.select_related("service", "samskara", "user"),
        booking_id=booking_id,
        priest=priest_profile.profile,
    )
    return render(request, "priest/booking_detail.html", {"booking": booking, "priest_profile": priest_profile})


@login_required
def priest_accept_booking(request, booking_id):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    booking = get_object_or_404(Booking, booking_id=booking_id, priest=priest_profile.profile)

    if request.method == "POST":
        if booking.status in ("pending", "confirmed"):
            booking.status = "assigned"
            booking.save(update_fields=["status", "updated_at"])
            notify_user(
                booking.user, "Booking accepted",
                f"Your booking #{booking.booking_id} has been accepted by the priest.",
                "devotee_booking_details", {"booking_id": booking.booking_id},
            )
            messages.success(request, f"Booking #{booking.booking_id} accepted.")
        else:
            messages.error(request, "This booking can no longer be accepted.")

    return redirect("base:priest_booking_detail", booking_id=booking.booking_id)


@login_required
def priest_reject_booking(request, booking_id):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    booking = get_object_or_404(Booking, booking_id=booking_id, priest=priest_profile.profile)

    if request.method == "POST":
        if booking.status in ("pending", "confirmed", "assigned"):
            reason = request.POST.get("rejection_reason", "").strip()
            booking.status = "cancelled"
            if reason:
                booking.notes = f"Rejected by priest: {reason}. {booking.notes}".strip()
            booking.save(update_fields=["status", "notes", "updated_at"])
            notify_user(
                booking.user, "Booking rejected",
                f"Your booking #{booking.booking_id} was rejected by the priest." + (f" Reason: {reason}" if reason else ""),
                "devotee_booking_details", {"booking_id": booking.booking_id},
            )
            messages.success(request, f"Booking #{booking.booking_id} rejected.")
        else:
            messages.error(request, "This booking can no longer be rejected.")

    return redirect("base:priest_bookings")


@login_required
def priest_services(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    languages = [l.strip() for l in (priest_profile.languages or "").split(",") if l.strip()]
    services = PoojaService.objects.filter(is_active=True).order_by("name")
    if languages:
        lang_q = Q()
        for lang in languages:
            lang_q |= Q(languages__icontains=lang)
        services = services.filter(lang_q)

    return render(request, "priest/services.html", {"services": services, "priest_profile": priest_profile})


@login_required
def priest_service_detail(request, pk):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    service = get_object_or_404(PoojaService, pk=pk, is_active=True)
    return render(request, "priest/service_detail.html", {"service": service, "priest_profile": priest_profile})


@login_required
def priest_availability(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    if request.method == "POST":
        if "toggle_available" in request.POST:
            priest_profile.is_available = not priest_profile.is_available
            priest_profile.save(update_fields=["is_available", "updated_at"])
            messages.success(
                request,
                f"You are now marked as {'available' if priest_profile.is_available else 'unavailable'} for new bookings.",
            )
        elif "add_blocked_date" in request.POST:
            blocked_date = request.POST.get("blocked_date")
            if blocked_date:
                PriestUnavailableDate.objects.get_or_create(priest=priest_profile.profile, date=blocked_date)
                messages.success(request, "Blocked date added.")
        elif "update_service_locations" in request.POST:
            priest_profile.service_locations = request.POST.get("service_locations", "").strip()
            priest_profile.save(update_fields=["service_locations", "updated_at"])
            messages.success(request, "Service locations updated.")
        return redirect("base:priest_availability")

    blocked_dates = PriestUnavailableDate.objects.filter(priest=priest_profile.profile)
    return render(request, "priest/availability.html", {
        "priest_profile": priest_profile,
        "blocked_dates": blocked_dates,
    })


@login_required
def priest_delete_unavailable_date(request, pk):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    blocked_date = get_object_or_404(PriestUnavailableDate, pk=pk, priest=priest_profile.profile)
    if request.method == "POST":
        blocked_date.delete()
        messages.success(request, "Blocked date removed.")
    return redirect("base:priest_availability")


@login_required
def priest_calendar(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    import datetime as _dt

    today = timezone.now().date()
    week_start = today - _dt.timedelta(days=today.weekday())
    week_end = week_start + _dt.timedelta(days=6)
    month_end = (today.replace(day=1) + _dt.timedelta(days=32)).replace(day=1) - _dt.timedelta(days=1)

    bookings = (
        Booking.objects.filter(priest=priest_profile.profile, status__in=["assigned", "completed"])
        .select_related("service", "samskara", "user")
        .order_by("date", "time_slot")
    )
    blocked_dates = PriestUnavailableDate.objects.filter(priest=priest_profile.profile)
    blocked_date_set = set(blocked_dates.values_list("date", flat=True))

    today_entries = bookings.filter(date=today)
    week_entries = bookings.filter(date__gte=week_start, date__lte=week_end)
    month_entries = bookings.filter(date__gte=today.replace(day=1), date__lte=month_end)
    month_blocked = blocked_dates.filter(date__gte=today.replace(day=1), date__lte=month_end)

    booking_dates = set(bookings.filter(date__gte=week_start, date__lte=week_end).values_list("date", flat=True))
    week_days = []
    for i in range(7):
        day = week_start + _dt.timedelta(days=i)
        week_days.append({
            "date": day,
            "is_today": day == today,
            "has_booking": day in booking_dates,
        })

    return render(request, "priest/calendar.html", {
        "priest_profile": priest_profile,
        "today": today,
        "week_days": week_days,
        "today_entries": today_entries,
        "week_entries": week_entries,
        "month_entries": month_entries,
        "month_blocked": month_blocked,
        "month_total_amount": month_entries.aggregate(total=Sum("amount"))["total"] or 0,
        "blocked_dates": blocked_dates,
    })


@login_required
def priest_profile(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    bookings = Booking.objects.filter(priest=priest_profile.profile)
    languages_list = [l.strip() for l in (priest_profile.languages or "").split(",") if l.strip()]
    return render(request, "priest/profile.html", {
        "priest_profile": priest_profile,
        "total_bookings": bookings.count(),
        "completed_bookings": bookings.filter(status="completed").count(),
        "languages_list": languages_list,
    })


@login_required
def priest_documents(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    if request.method == "POST":
        uploaded_file = request.FILES.get("document")
        document_type = request.POST.get("document_type", "other")
        if uploaded_file:
            PriestDocument.objects.create(
                priest=priest_profile.profile,
                document_type=document_type,
                file=uploaded_file,
            )
            messages.success(request, "Document uploaded successfully. It is now pending review.")
        else:
            messages.error(request, "Please choose a file to upload.")
        return redirect("base:priest_documents")

    documents = PriestDocument.objects.filter(priest=priest_profile.profile)
    return render(request, "priest/documents.html", {"priest_profile": priest_profile, "documents": documents})


@login_required
def priest_delete_document(request, pk):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    document = get_object_or_404(PriestDocument, pk=pk, priest=priest_profile.profile)
    if request.method == "POST":
        document.delete()
        messages.success(request, "Document removed.")
    return redirect("base:priest_documents")


@login_required
def priest_payments(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    bookings = (
        Booking.objects.filter(priest=priest_profile.profile)
        .select_related("service", "samskara", "user")
        .order_by("-created_at")
    )
    today = timezone.now().date()
    successful = bookings.filter(payment_status="SUCCESS")
    total_earnings = successful.aggregate(total=Sum("amount"))["total"] or 0
    month_earnings = successful.filter(
        created_at__year=today.year, created_at__month=today.month
    ).aggregate(total=Sum("amount"))["total"] or 0
    pending_earnings = bookings.filter(payment_status="PENDING").aggregate(total=Sum("amount"))["total"] or 0

    return render(request, "priest/payments.html", {
        "priest_profile": priest_profile,
        "bookings": bookings[:50],
        "total_earnings": total_earnings,
        "month_earnings": month_earnings,
        "pending_earnings": pending_earnings,
        "completed_count": bookings.filter(status="completed").count(),
    })


@login_required
def priest_notifications(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    notifications = Notification.objects.filter(audience="devotee", recipient=request.user)
    notifications.filter(is_read=False).update(is_read=True)

    return render(request, "priest/notifications.html", {
        "priest_profile": priest_profile,
        "notifications": notifications[:50],
    })


@login_required
def priest_settings(request):
    priest_profile = _get_priest_profile(request)
    if not priest_profile:
        return redirect("base:dashboard")

    password_form = PasswordChangeForm(request.user)

    if request.method == "POST":
        if "update_profile" in request.POST:
            full_name = request.POST.get("full_name", "").strip()
            first_name, _, last_name = full_name.partition(" ")
            if full_name:
                request.user.first_name = first_name
                request.user.last_name = last_name
            request.user.email = request.POST.get("email", "").strip()
            request.user.save(update_fields=["first_name", "last_name", "email"])

            priest_profile.profile.phone_number = request.POST.get("phone_number", "").strip()
            priest_profile.profile.save(update_fields=["phone_number"])

            priest_profile.qualification = request.POST.get("qualification", "").strip()
            experience = request.POST.get("experience_years", "").strip()
            priest_profile.experience_years = int(experience) if experience.isdigit() else None
            priest_profile.save(update_fields=["qualification", "experience_years", "updated_at"])

            messages.success(request, "Profile updated successfully.")
            return redirect("base:priest_settings")

        if "change_password" in request.POST:
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed successfully.")
                return redirect("base:priest_settings")
            messages.error(request, "Please correct the errors below.")

    return render(request, "priest/settings.html", {
        "priest_profile": priest_profile,
        "password_form": password_form,
    })


@login_required
def update_booking(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    if request.method != "POST":
        return redirect("base:bookings")

    booking_id = request.POST.get("booking_id")
    priest_id = request.POST.get("priest")
    status = request.POST.get("status")
    notes = request.POST.get("notes", "").strip()

    booking = get_object_or_404(Booking, booking_id=booking_id)
    previous_status = booking.status
    previous_priest_id = booking.priest_id

    if priest_id:
        priest = get_object_or_404(Profile, pk=priest_id, role="priest")
        booking.priest = priest
    else:
        booking.priest = None

    allowed_statuses = ["pending", "confirmed", "assigned", "completed", "cancelled"]
    if status in allowed_statuses:
        booking.status = status

    if hasattr(booking, "notes"):
        booking.notes = notes

    booking.save()

    if booking.priest_id and booking.priest_id != previous_priest_id:
        notify_user(booking.user, "Priest assigned", f"A priest has been assigned to your booking #{booking.booking_id}.", "devotee_booking_details", {"booking_id": booking.booking_id})
        notify_user(booking.priest.user, "New booking assigned", f"You have been assigned to booking #{booking.booking_id}.", "priest_booking_detail", {"booking_id": booking.booking_id})
    if status in allowed_statuses and status != previous_status:
        notify_user(booking.user, f"Booking {booking.get_status_display()}", f"Your booking #{booking.booking_id} is now {booking.get_status_display().lower()}.", "devotee_booking_details", {"booking_id": booking.booking_id})

    messages.success(request, f"Booking #{booking.booking_id} updated successfully.")

    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(next_url)
    return redirect("base:bookings")


@login_required
def priest_profile_complete(request):
    profile = get_object_or_404(Profile, user=request.user, role="priest")
    priest_profile, created = PriestProfile.objects.get_or_create(profile=profile)

    if request.method == "POST":
        priest_profile.profile_photo = request.FILES.get("profile_photo")
        priest_profile.languages = request.POST.get("languages", "").strip()
        priest_profile.specializations = request.POST.get("specializations", "").strip()
        priest_profile.service_locations = request.POST.get("service_locations", "").strip()
        priest_profile.bank_name = request.POST.get("bank_name", "").strip()
        priest_profile.account_holder_name = request.POST.get("account_holder_name", "").strip()
        priest_profile.account_number = request.POST.get("account_number", "").strip()
        priest_profile.ifsc_code = request.POST.get("ifsc_code", "").strip()
        priest_profile.upi_id = request.POST.get("upi_id", "").strip()
        priest_profile.status = "pending"
        priest_profile.rejection_reason = ""
        priest_profile.save()

        messages.success(request, "Your priest profile has been submitted for admin approval.")
        return redirect("base:priest_approval_pending")

    return render(request, "priest/profile_complete.html", {"priest_profile": priest_profile})


@login_required
def priest_approval_pending(request):

    profile = getattr(request.user, "profile", None)

    if not profile or profile.role != "priest":
        return redirect("base:dashboard")

    priest_profile = getattr(profile, "priest_profile", None)

    if not priest_profile:
        return redirect("base:priest_profile_complete")


    if priest_profile.status == "approved":
        return redirect("base:priest_dashboard")

    return render(
        request,
        "priest/approval_pending.html",
        {
            "priest_profile": priest_profile,
        }
    )

@login_required
def priest_applications(request):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    applications = (
        PriestProfile.objects
        .select_related("profile__user")
        .order_by("-created_at")
    )

    return render(
        request,
        "dashboard/priest_applications.html",
        {
            "applications": applications,
            "active_nav": "priest_applications",
        }
    )

@login_required
def approve_priest(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    priest_profile = get_object_or_404(
        PriestProfile,
        pk=pk
    )

    priest_profile.status = "approved"
    priest_profile.rejection_reason = ""

    priest_profile.save()

    notify_user(priest_profile.profile.user, "Priest application approved", "Your priest application has been approved.")

    messages.success(
        request,
        "Priest profile approved successfully."
    )

    return redirect("base:priest_applications")

@login_required
def reject_priest(request, pk):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    priest_profile = get_object_or_404(PriestProfile, pk=pk)

    if request.method == "POST":
        reason = request.POST.get("rejection_reason", "").strip()
        priest_profile.status = "rejected"
        priest_profile.rejection_reason = reason
        priest_profile.save()
        notify_user(priest_profile.profile.user, "Priest application rejected", reason or "Your priest application was rejected.")
        messages.success(request, "Priest profile rejected.")

    return redirect("base:priest_applications")

@login_required
def hold_priest(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    priest_profile = get_object_or_404(
        PriestProfile,
        pk=pk
    )

    priest_profile.status = "hold"
    priest_profile.save(
        update_fields=["status", "updated_at"]
    )

    notify_user(priest_profile.profile.user, "Priest application on hold", "Your priest application has been placed on hold.")

    messages.success(
        request,
        "Priest has been placed on hold."
    )

    return redirect("base:priests_list")

@login_required
def delete_priest(request, pk):

    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    priest_profile = get_object_or_404(
        PriestProfile.objects.select_related("profile__user"),
        pk=pk
    )

    if request.method == "POST":

        user = priest_profile.profile.user
        priest_name = (
            user.get_full_name()
            or user.username
        )

        # Delete the complete priest account.
        # PriestProfile and Profile will be deleted
        # because of the OneToOne relationship.
        user.delete()

        messages.success(
            request,
            f"Priest {priest_name} deleted successfully."
        )

        return redirect("base:priests_list")

    return redirect("base:priests_list")


# ══════════════════════════════════════════════════════════════════════════
# Temple Admin Portal (frontend-only, independent of the admin dashboard)
# ══════════════════════════════════════════════════════════════════════════

def temple_admin_registration(request):
    return render(request, "temple_admin/registration.html")


@login_required
def temple_admin_registration_status(request):
    temple = _get_admin_temple(request.user)
    return render(request, "temple_admin/registration_status.html", {"temple": temple})


@login_required
def temple_admin_dashboard_view(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    requirements = PriestRequirement.objects.filter(temple=temple)
    consultancy_requests = Booking.objects.filter(flow="consultancy", user=request.user).order_by("-created_at")

    context = {
        "temple": temple,
        "requirements": requirements.order_by("-created_at")[:5],
        "pending_requirements_count": requirements.filter(status="pending").count(),
        "accepted_requirements_count": requirements.filter(status__in=["accepted", "confirmed"]).count(),
        "completed_requirements_count": requirements.filter(status="completed").count(),
        "total_requirements_count": requirements.count(),
        "consultancy_requests": consultancy_requests[:5],
        "consultancy_requests_count": consultancy_requests.count(),
    }
    return render(request, "temple_admin/dashboard.html", context)


@login_required
def temple_admin_priest_requirements(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    if request.method == "POST":
        service_name = request.POST.get("service_name", "").strip()
        required_date = request.POST.get("required_date")

        if not service_name or not required_date:
            messages.error(request, "Service name and required date are required.")
            return render(request, "temple_admin/priest_requirements.html", {"temple": temple})

        requirement = PriestRequirement.objects.create(
            temple=temple,
            created_by=request.user.profile,
            service_name=service_name,
            category=request.POST.get("category", "pooja"),
            priests_needed=request.POST.get("priests_needed") or 1,
            required_date=required_date,
            required_time=request.POST.get("required_time", "").strip(),
            language=request.POST.get("language", "").strip(),
            location_preference=request.POST.get("location_preference", "temple"),
            experience_preference=request.POST.get("experience_preference", "").strip(),
            additional_notes=request.POST.get("additional_notes", "").strip(),
        )
        notify_admins(
            "New priest requirement", f"{temple.name} requested {requirement.priests_needed} priest(s) for {requirement.service_name}.",
            "temple_admin_priest_request_detail", {"pk": requirement.pk},
        )
        messages.success(request, "Priest requirement created successfully.")
        return redirect("base:temple_admin_priest_requests")

    return render(request, "temple_admin/priest_requirements.html", {"temple": temple})


@login_required
def temple_admin_priest_requests(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    requirements = PriestRequirement.objects.filter(temple=temple).order_by("-created_at")
    return render(request, "temple_admin/priest_requests.html", {"temple": temple, "requirements": requirements})


@login_required
def temple_admin_priest_request_detail(request, pk):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    requirement = get_object_or_404(PriestRequirement, pk=pk, temple=temple)
    return render(request, "temple_admin/priest_request_detail.html", {"temple": temple, "requirement": requirement})


@login_required
def temple_admin_cancel_priest_request(request, pk):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    requirement = get_object_or_404(PriestRequirement, pk=pk, temple=temple)
    if request.method == "POST" and requirement.status not in ("completed", "cancelled"):
        requirement.status = "cancelled"
        requirement.save(update_fields=["status", "updated_at"])
        messages.success(request, "Priest requirement cancelled.")

    return redirect("base:temple_admin_priest_request_detail", pk=requirement.pk)


@login_required
def temple_admin_advance_priest_request(request, pk):
    """Moves a requirement forward: pending -> accepted -> confirmed -> completed."""
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    requirement = get_object_or_404(PriestRequirement, pk=pk, temple=temple)
    next_status = {"pending": "accepted", "accepted": "confirmed", "confirmed": "completed"}

    if request.method == "POST" and requirement.status in next_status:
        requirement.status = next_status[requirement.status]
        requirement.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Requirement marked as {requirement.get_status_display()}.")

    return redirect("base:temple_admin_priest_request_detail", pk=requirement.pk)


@login_required
def temple_admin_services(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    services = PoojaService.objects.filter(is_active=True).order_by("name")
    return render(request, "temple_admin/services.html", {"temple": temple, "services": services})


@login_required
def temple_admin_service_detail(request, pk):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    service = get_object_or_404(PoojaService, pk=pk, is_active=True)
    return render(request, "temple_admin/service_detail.html", {"temple": temple, "service": service})


@login_required
def temple_admin_bookings(request):
    """
    NOTE: Booking has no FK to Temple in this schema (see final report),
    so this page shows the temple's own PriestRequirement entries — the
    genuinely temple-scoped concept closest to a "temple booking" — laid
    out on the existing bookings.html card markup, grouped by date.
    """
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    today = timezone.now().date()
    requirements = PriestRequirement.objects.filter(temple=temple).order_by("required_date")
    for requirement in requirements:
        cats = set()
        if requirement.status == "completed":
            cats.add("completed")
        elif requirement.status == "cancelled":
            cats.add("cancelled")
        elif requirement.required_date == today:
            cats.add("today")
        elif requirement.required_date and requirement.required_date > today:
            cats.add("upcoming")
        requirement.data_cat = " ".join(sorted(cats)) or "upcoming"

    return render(request, "temple_admin/bookings.html", {"temple": temple, "requirements": requirements})


@login_required
def temple_admin_booking_detail(request, pk):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    requirement = get_object_or_404(PriestRequirement, pk=pk, temple=temple)
    return render(request, "temple_admin/booking_detail.html", {"temple": temple, "requirement": requirement})


def temple_admin_festivals(request):
    return render(request, "temple_admin/festivals.html")


@login_required
def temple_admin_consultancy(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    if request.method == "POST":
        consultancy_service = request.POST.get("consultancy_type", "").strip()
        description = request.POST.get("description", "").strip()
        preferred_date = request.POST.get("preferred_date") or timezone.now().date()
        contact_person = request.POST.get("contact_person", "").strip()
        phone = request.POST.get("phone", "").strip()

        notes = f"Consultancy request: {consultancy_service}. {description}".strip()
        booking_id = f"SLV{uuid.uuid4().hex[:8].upper()}"
        while Booking.objects.filter(booking_id=booking_id).exists():
            booking_id = f"SLV{uuid.uuid4().hex[:8].upper()}"

        Booking.objects.create(
            booking_id=booking_id, user=request.user, flow="consultancy",
            date=preferred_date, address=temple.location, contact=phone or contact_person,
            notes=notes, amount=Decimal("0.00"), payment_status="PENDING", status="pending",
        )
        notify_admins("New temple consultancy request", f"{temple.name}: {consultancy_service}", "consultancy")
        messages.success(request, "Your consultancy request has been submitted.")
        return redirect("base:temple_admin_consultancy")

    # Booking has no FK to Temple, so requests are scoped to the ones this
    # Temple Admin personally submitted (Booking.user), not the whole temple.
    consultancy_requests = Booking.objects.filter(flow="consultancy", user=request.user).order_by("-created_at")
    return render(request, "temple_admin/consultancy.html", {
        "temple": temple,
        "consultancy_requests": consultancy_requests[:50],
    })


@login_required
def temple_admin_documents(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    if request.method == "POST":
        uploaded_file = request.FILES.get("document")
        document_type = request.POST.get("document_type", "other")
        if uploaded_file:
            TempleDocument.objects.create(temple=temple, document_type=document_type, file=uploaded_file)
            messages.success(request, "Document uploaded successfully. It is now pending review.")
        else:
            messages.error(request, "Please choose a file to upload.")
        return redirect("base:temple_admin_documents")

    documents = TempleDocument.objects.filter(temple=temple)
    return render(request, "temple_admin/documents.html", {"temple": temple, "documents": documents})


@login_required
def temple_admin_delete_document(request, pk):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    document = get_object_or_404(TempleDocument, pk=pk, temple=temple)
    if request.method == "POST":
        document.delete()
        messages.success(request, "Document removed.")
    return redirect("base:temple_admin_documents")


@login_required
def temple_admin_notifications(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    notifications = Notification.objects.filter(audience="admin", recipient=request.user)
    notifications.filter(is_read=False).update(is_read=True)

    return render(request, "temple_admin/notifications.html", {
        "temple": temple,
        "notifications": notifications[:50],
    })


@login_required
def temple_admin_temple_profile(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    if request.method == "POST":
        temple.name = request.POST.get("name", "").strip()
        temple.deity = request.POST.get("deity", "").strip()
        temple.location = request.POST.get("location", "").strip()
        temple.contact_number = request.POST.get("contact_number", "").strip()
        temple.description = request.POST.get("description", "").strip()
        temple.save()
        messages.success(request, "Temple profile updated successfully.")
        return redirect("base:temple_admin_temple_profile")

    return render(request, "temple_admin/temple_profile.html", {"temple": temple})


@login_required
def temple_admin_profile(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    requirements_count = PriestRequirement.objects.filter(temple=temple).count()
    return render(request, "temple_admin/profile.html", {
        "temple": temple,
        "requirements_count": requirements_count,
    })


@login_required
def temple_admin_settings(request):
    temple = _get_admin_temple(request.user)
    if not temple or temple.status != "approved":
        return redirect("base:temple_admin_registration_status")

    password_form = PasswordChangeForm(request.user)

    if request.method == "POST":
        if "update_profile" in request.POST:
            full_name = request.POST.get("full_name", "").strip()
            first_name, _, last_name = full_name.partition(" ")
            if full_name:
                request.user.first_name = first_name
                request.user.last_name = last_name
            request.user.email = request.POST.get("email", "").strip()
            request.user.save(update_fields=["first_name", "last_name", "email"])

            request.user.profile.phone_number = request.POST.get("phone_number", "").strip()
            request.user.profile.save(update_fields=["phone_number"])

            messages.success(request, "Profile updated successfully.")
            return redirect("base:temple_admin_settings")

        if "change_password" in request.POST:
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed successfully.")
                return redirect("base:temple_admin_settings")
            messages.error(request, "Please correct the errors below.")

    return render(request, "temple_admin/settings.html", {"temple": temple, "password_form": password_form})

@login_required
def devotee_agama_course_detail(request, pk):

    course = get_object_or_404(
        AgamaCourse,
        pk=pk,
        is_active=True
    )

    return render(
        request,
        "devotee/agama_course_detail.html",
        {
            "course": course,
        }
    ) 

@login_required
def agama_enroll(request, pk):

    # =========================================================
    # GET COURSE
    # =========================================================

    course = get_object_or_404(
        AgamaCourse,
        pk=pk,
        is_active=True
    )

    # =========================================================
    # POST - START PHONEPE PAYMENT
    # =========================================================

    if request.method == "POST":

        name = request.POST.get(
            "name",
            ""
        ).strip()

        phone = request.POST.get(
            "phone",
            ""
        ).strip()

        email = request.POST.get(
            "email",
            ""
        ).strip()

        address = request.POST.get(
            "address",
            ""
        ).strip()

        # =====================================================
        # VALIDATION
        # =====================================================

        if not name:

            messages.error(
                request,
                "Please enter your full name."
            )

            return render(
                request,
                "devotee/agama_enroll.html",
                {
                    "course": course
                }
            )

        if not phone:

            messages.error(
                request,
                "Please enter your phone number."
            )

            return render(
                request,
                "devotee/agama_enroll.html",
                {
                    "course": course
                }
            )

        if not email:

            messages.error(
                request,
                "Please enter your email address."
            )

            return render(
                request,
                "devotee/agama_enroll.html",
                {
                    "course": course
                }
            )

        if not address:

            messages.error(
                request,
                "Please enter your address."
            )

            return render(
                request,
                "devotee/agama_enroll.html",
                {
                    "course": course
                }
            )

        # =====================================================
        # COURSE AMOUNT
        # =====================================================

        try:

            amount = Decimal(
                str(course.price)
            )

        except Exception:

            amount = Decimal("0.00")

        if amount <= 0:

            messages.error(
                request,
                "Invalid course amount."
            )

            return render(
                request,
                "devotee/agama_enroll.html",
                {
                    "course": course
                }
            )

        # =====================================================
        # CREATE UNIQUE PHONEPE ORDER ID
        # =====================================================

        merchant_order_id = (
            "AGAMA"
            + uuid.uuid4().hex[:16].upper()
        )

        # =====================================================
        # SAVE PAYMENT INFORMATION IN SESSION
        # =====================================================

        request.session["agama_payment"] = {

            "merchant_order_id":
                merchant_order_id,

            "course_id":
                course.pk,

            "amount":
                str(amount),

            "name":
                name,

            "phone":
                phone,

            "email":
                email,

            "address":
                address,
        }

        request.session.modified = True

        # =====================================================
        # GET PHONEPE ACCESS TOKEN
        # =====================================================

        try:

            token_response = requests.post(

                PHONEPE_AUTH_API
                + "/v1/oauth/token",

                data={

                    "client_id":
                        PHONEPE_CLIENT_ID,

                    "client_secret":
                        PHONEPE_CLIENT_SECRET,

                    "client_version":
                        PHONEPE_CLIENT_VERSION,

                    "grant_type":
                        "client_credentials",
                },

                headers={

                    "Content-Type":
                        "application/x-www-form-urlencoded"
                },

                timeout=30,
            )

            print(
                "\nPHONEPE AGAMA TOKEN STATUS:",
                token_response.status_code
            )

            print(
                "\nPHONEPE AGAMA TOKEN RESPONSE:",
                token_response.text
            )

            token_data = (
                token_response.json()
            )

        except Exception as e:

            print(
                "\nPHONEPE AGAMA TOKEN ERROR:",
                e
            )

            request.session.pop(
                "agama_payment",
                None
            )

            request.session.modified = True

            messages.error(
                request,
                "Unable to connect to PhonePe payment service."
            )

            return render(
                request,
                "devotee/agama_enroll.html",
                {
                    "course": course
                }
            )

        # =====================================================
        # TOKEN FAILED
        # =====================================================

        if "access_token" not in token_data:

            print(
                "\nPHONEPE AGAMA TOKEN FAILED:",
                token_data
            )

            request.session.pop(
                "agama_payment",
                None
            )

            request.session.modified = True

            messages.error(
                request,
                "PhonePe payment authentication failed."
            )

            return render(
                request,
                "devotee/agama_enroll.html",
                {
                    "course": course
                }
            )

        token = token_data[
            "access_token"
        ]

        # =====================================================
        # PHONEPE RETURN URL
        # =====================================================

        redirect_url = (
            PHONEPE_REDIRECT_URL
            + reverse(
                "base:agama_payment_return"
            )
        )

        print(
            "\nPHONEPE AGAMA RETURN URL:",
            redirect_url
        )

        # =====================================================
        # CREATE PHONEPE PAYMENT
        # =====================================================

        try:

            payment_response = requests.post(

                PHONEPE_PG_API
                + "/checkout/v2/pay",

                json={

                    "merchantOrderId":
                        merchant_order_id,

                    # Amount must be in paise
                    "amount":
                        int(amount * 100),

                    "paymentFlow": {

                        "type":
                            "PG_CHECKOUT",

                        "merchantUrls": {

                            "redirectUrl":
                                redirect_url
                        }
                    }
                },

                headers={

                    "Content-Type":
                        "application/json",

                    "Authorization":
                        f"O-Bearer {token}",
                },

                timeout=30,
            )

            print(
                "\nPHONEPE AGAMA PAYMENT STATUS:",
                payment_response.status_code
            )

            print(
                "\nPHONEPE AGAMA PAYMENT RESPONSE:",
                payment_response.text
            )

            payment_data = (
                payment_response.json()
            )

        except Exception as e:

            print(
                "\nPHONEPE AGAMA PAYMENT ERROR:",
                e
            )

            request.session.pop(
                "agama_payment",
                None
            )

            request.session.modified = True

            messages.error(
                request,
                "Unable to start PhonePe payment."
            )

            return render(
                request,
                "devotee/agama_enroll.html",
                {
                    "course": course
                }
            )

        # =====================================================
        # GET PHONEPE REDIRECT URL
        # =====================================================

        phonepe_redirect_url = (
            payment_data.get(
                "redirectUrl"
            )
        )

        print(
            "\nPHONEPE AGAMA REDIRECT URL:",
            phonepe_redirect_url
        )

        # =====================================================
        # REDIRECT TO PHONEPE
        # =====================================================

        if phonepe_redirect_url:

            return redirect(
                phonepe_redirect_url
            )

        # =====================================================
        # PHONEPE DID NOT RETURN REDIRECT URL
        # =====================================================

        request.session.pop(
            "agama_payment",
            None
        )

        request.session.modified = True

        print(
            "\nPHONEPE AGAMA PAYMENT FAILED:"
        )

        print(
            payment_data
        )

        messages.error(
            request,
            "Unable to start payment. Please try again."
        )

        return render(
            request,
            "devotee/agama_enroll.html",
            {
                "course": course
            }
        )

    # =========================================================
    # GET - SHOW ENROLLMENT PAGE
    # =========================================================

    return render(
        request,
        "devotee/agama_enroll.html",
        {
            "course": course
        }
    )

@login_required
def agama_payment_return(request):

    # =========================================================
    # GET PAYMENT SESSION
    # =========================================================

    payment = request.session.get(
        "agama_payment"
    )

    # =========================================================
    # PAYMENT SESSION NOT FOUND
    # =========================================================

    if not payment:

        messages.error(
            request,
            "Agama payment session was not found."
        )

        return redirect(
            "base:devotee_agama_training"
        )

    # =========================================================
    # GET PAYMENT DATA
    # =========================================================

    merchant_order_id = (
        payment.get(
            "merchant_order_id"
        )
    )

    course_id = (
        payment.get(
            "course_id"
        )
    )

    if not merchant_order_id or not course_id:

        request.session.pop(
            "agama_payment",
            None
        )

        request.session.modified = True

        messages.error(
            request,
            "Invalid Agama payment information."
        )

        return redirect(
            "base:devotee_agama_training"
        )

    # =========================================================
    # GET COURSE
    # =========================================================

    course = get_object_or_404(
        AgamaCourse,
        pk=course_id,
        is_active=True
    )

    # =========================================================
    # GET PHONEPE ACCESS TOKEN
    # =========================================================

    try:

        token_response = requests.post(

            PHONEPE_AUTH_API
            + "/v1/oauth/token",

            data={

                "client_id":
                    PHONEPE_CLIENT_ID,

                "client_secret":
                    PHONEPE_CLIENT_SECRET,

                "client_version":
                    PHONEPE_CLIENT_VERSION,

                "grant_type":
                    "client_credentials",
            },

            headers={

                "Content-Type":
                    "application/x-www-form-urlencoded"
            },

            timeout=30,
        )

        print(
            "\n======================================"
        )

        print(
            "PHONEPE AGAMA RETURN TOKEN STATUS:",
            token_response.status_code
        )

        print(
            "PHONEPE AGAMA RETURN TOKEN RESPONSE:",
            token_response.text
        )

        print(
            "======================================"
        )

        token_data = (
            token_response.json()
        )

    except Exception as e:

        print(
            "\nPHONEPE AGAMA RETURN TOKEN ERROR:",
            e
        )

        messages.error(
            request,
            "Unable to verify payment."
        )

        return redirect(
            "base:agama_enroll",
            pk=course.pk
        )

    # =========================================================
    # TOKEN FAILED
    # =========================================================

    if "access_token" not in token_data:

        print(
            "\nPHONEPE AGAMA TOKEN FAILED:"
        )

        print(
            token_data
        )

        messages.error(
            request,
            "Payment verification failed."
        )

        return redirect(
            "base:agama_enroll",
            pk=course.pk
        )

    token = token_data[
        "access_token"
    ]

    # =========================================================
    # PHONEPE ORDER STATUS URL
    # =========================================================

    status_url = (
        f"{PHONEPE_PG_API}"
        f"/checkout/v2/order/"
        f"{merchant_order_id}"
        f"/status"
    )

    print(
        "\nPHONEPE AGAMA STATUS URL:",
        status_url
    )

    # =========================================================
    # CHECK PHONEPE ORDER STATUS
    # =========================================================

    try:

        status_response = requests.get(

            status_url,

            headers={

                "Content-Type":
                    "application/json",

                "Authorization":
                    f"O-Bearer {token}",
            },

            timeout=30,
        )

        print(
            "\nPHONEPE AGAMA STATUS CODE:",
            status_response.status_code
        )

        print(
            "\nPHONEPE AGAMA STATUS RESPONSE:",
            status_response.text
        )

        status_data = (
            status_response.json()
        )

    except Exception as e:

        print(
            "\nPHONEPE AGAMA STATUS ERROR:",
            e
        )

        messages.error(
            request,
            "Unable to verify payment status."
        )

        return redirect(
            "base:agama_enroll",
            pk=course.pk
        )

    # =========================================================
    # PAYMENT SUCCESS
    # =========================================================

    if status_data.get(
        "state"
    ) == "COMPLETED":

        # -----------------------------------------------------
        # PHONEPE TRANSACTION ID
        # -----------------------------------------------------

        transaction_id = (
            status_data.get(
                "orderId"
            )
            or merchant_order_id
        )

        # -----------------------------------------------------
        # PAYMENT AMOUNT
        # -----------------------------------------------------

        try:

            amount = Decimal(
                str(
                    payment.get(
                        "amount",
                        course.price
                    )
                )
            )

        except Exception:

            amount = Decimal(
                str(course.price)
            )

        # =====================================================
        # PREVENT DUPLICATE ENROLLMENT
        # =====================================================

        enrollment = (
            AgamaEnrollment.objects.filter(
                merchant_order_id=
                    merchant_order_id
            ).first()
        )

        # =====================================================
        # CREATE ENROLLMENT
        # =====================================================

        if not enrollment:

            enrollment = (
                AgamaEnrollment.objects.create(

                    user=request.user,

                    course=course,

                    amount=amount,

                    merchant_order_id=
                        merchant_order_id,

                    transaction_id=
                        transaction_id,

                    payment_status=
                        "SUCCESS",

                    status=
                        "confirmed",
                )
            )

            print(
                "\n======================================"
            )

            print(
                "AGAMA ENROLLMENT CREATED"
            )

            print(
                "Enrollment ID:",
                enrollment.pk
            )

            print(
                "User:",
                request.user.username
            )

            print(
                "Course:",
                course.name
            )

            print(
                "Amount:",
                amount
            )

            print(
                "Merchant Order ID:",
                merchant_order_id
            )

            print(
                "Transaction ID:",
                transaction_id
            )

            print(
                "======================================"
            )

        else:

            print(
                "\nAGAMA ENROLLMENT ALREADY EXISTS:"
            )

            print(
                "Enrollment ID:",
                enrollment.pk
            )

            # Update payment information
            enrollment.payment_status = "SUCCESS"
            enrollment.status = "confirmed"
            enrollment.transaction_id = (
                transaction_id
            )

            enrollment.save()

        # =====================================================
        # REMOVE TEMPORARY PAYMENT SESSION
        # =====================================================

        request.session.pop(
            "agama_payment",
            None
        )

        request.session.modified = True

        # =====================================================
        # SUCCESS MESSAGE
        # =====================================================

        notify_admins("Agama enrollment payment successful", f"{request.user.get_full_name() or request.user.username} enrolled in {course.name}.", "agama")
        notify_user(request.user, "Payment successful", f"You are enrolled in {course.name}.", "devotee_booking_history")

        messages.success(
            request,
            f"Payment successful! You are enrolled in {course.name}."
        )

        # =====================================================
        # GO TO MY BOOKINGS
        # =====================================================

        return redirect(
            "base:devotee_booking_history"
        )

    # =========================================================
    # PAYMENT NOT COMPLETED
    # =========================================================

    print(
        "\n======================================"
    )

    print(
        "PHONEPE AGAMA PAYMENT NOT COMPLETED"
    )

    print(
        "State:",
        status_data.get("state")
    )

    print(
        "Response:",
        status_data
    )

    print(
        "======================================"
    )

    # ---------------------------------------------------------
    # Remove temporary session
    # ---------------------------------------------------------

    request.session.pop(
        "agama_payment",
        None
    )

    request.session.modified = True

    # ---------------------------------------------------------
    # Error message
    # ---------------------------------------------------------

    messages.error(
        request,
        "Payment failed or was cancelled."
    )

    return redirect(
        "base:agama_enroll",
        pk=course.pk
    )

@login_required
def agama_enrollment_details(request, pk):

    enrollment = get_object_or_404(
        AgamaEnrollment.objects.select_related(
            "course"
        ),
        pk=pk,
        user=request.user
    )

    return render(
        request,
        "devotee/agama_enrollment_details.html",
        {
            "enrollment": enrollment,
        }
    )

@login_required
def admin_agama_enrollment_details(request, pk):

    # Only admin / temple admin can view
    role = getattr(
        getattr(request.user, "profile", None),
        "role",
        None
    )

    if not (
        request.user.is_superuser
        or role == "temple_admin"
    ):
        return redirect("base:home")

    enrollment = get_object_or_404(
        AgamaEnrollment.objects.select_related(
            "user",
            "course",
        ),
        pk=pk
    )

    return render(
        request,
        "dashboard/agama_enrollment_details.html",
        {
            "enrollment": enrollment,
        }
    )

@login_required
def devotee_samskara_detail(request, pk):

    samskara = get_object_or_404(
        Samskara,
        pk=pk,
        is_active=True
    )

    return render(
        request,
        "devotee/samskara_detail.html",
        {
            "samskara": samskara,
        }
    )

@login_required
def devotee_samskara_booking(request, pk):

    samskara = get_object_or_404(
        Samskara,
        pk=pk,
        is_active=True
    )

    if request.method == "POST":

        date = request.POST.get("date")
        time_slot = request.POST.get("time")
        phone = request.POST.get("phone", "").strip()
        address = request.POST.get("address", "").strip()
        notes = request.POST.get("notes", "").strip()

        if not date:
            messages.error(request, "Please select a date.")
            return redirect(
                "base:devotee_samskara_booking",
                pk=samskara.pk
            )

        if not time_slot:
            messages.error(request, "Please select a time.")
            return redirect(
                "base:devotee_samskara_booking",
                pk=samskara.pk
            )

        if not phone:
            messages.error(request, "Please enter your phone number.")
            return redirect(
                "base:devotee_samskara_booking",
                pk=samskara.pk
            )

        if not address:
            messages.error(request, "Please enter the ceremony address.")
            return redirect(
                "base:devotee_samskara_booking",
                pk=samskara.pk
            )

        amount = Decimal(str(samskara.price or 0))

        booking_id = f"SLV{uuid.uuid4().hex[:8].upper()}"

        while Booking.objects.filter(
            booking_id=booking_id
        ).exists():

            booking_id = f"SLV{uuid.uuid4().hex[:8].upper()}"

        # IMPORTANT PART
        booking = Booking.objects.create(

            booking_id=booking_id,

            user=request.user,

            samskara=samskara,

            flow="samskara",

            date=date,

            time_slot=time_slot,

            address=address,

            contact=phone,

            notes=notes,

            amount=amount,

            payment_method="online",

            payment_status="PENDING",

            status="pending",
        )

        # PhonePe code comes here...
        # =====================================================
        # CREATE PHONEPE MERCHANT ORDER ID
        # =====================================================

        merchant_order_id = (
            "SAM"
            + uuid.uuid4().hex[:17].upper()
        )

        booking.transaction_id = merchant_order_id

        booking.save(
            update_fields=[
                "transaction_id",
                "updated_at",
            ]
        )

        # =====================================================
        # GET PHONEPE ACCESS TOKEN
        # =====================================================

        try:

            token_response = requests.post(

                PHONEPE_AUTH_API
                + "/v1/oauth/token",

                data={

                    "client_id":
                        PHONEPE_CLIENT_ID,

                    "client_secret":
                        PHONEPE_CLIENT_SECRET,

                    "client_version":
                        PHONEPE_CLIENT_VERSION,

                    "grant_type":
                        "client_credentials",
                },

                headers={
                    "Content-Type":
                        "application/x-www-form-urlencoded"
                },

                timeout=30,
            )

            print(
                "\n======================================"
            )

            print(
                "PHONEPE SAMSKARA TOKEN STATUS:",
                token_response.status_code
            )

            print(
                "PHONEPE SAMSKARA TOKEN RESPONSE:",
                token_response.text
            )

            print(
                "======================================"
            )

            token_data = token_response.json()

        except Exception as e:

            print(
                "\nPHONEPE SAMSKARA TOKEN ERROR:",
                e
            )

            booking.payment_status = "FAILED"

            booking.save(
                update_fields=[
                    "payment_status",
                    "updated_at",
                ]
            )

            messages.error(
                request,
                "Unable to connect to PhonePe payment service."
            )

            return redirect(
                "base:devotee_booking_details",
                booking_id=booking.booking_id
            )

        # =====================================================
        # TOKEN FAILED
        # =====================================================

        if "access_token" not in token_data:

            print(
                "\nPHONEPE SAMSKARA TOKEN FAILED:",
                token_data
            )

            booking.payment_status = "FAILED"

            booking.save(
                update_fields=[
                    "payment_status",
                    "updated_at",
                ]
            )

            messages.error(
                request,
                "PhonePe payment authentication failed."
            )

            return redirect(
                "base:devotee_booking_details",
                booking_id=booking.booking_id
            )

        token = token_data[
            "access_token"
        ]

        # =====================================================
        # PHONEPE RETURN URL
        # =====================================================

        redirect_url = (
            PHONEPE_REDIRECT_URL
            + reverse(
                "base:phonepe_payment_return",
                kwargs={
                    "booking_id":
                        booking.booking_id
                }
            )
        )

        print(
            "\nPHONEPE SAMSKARA RETURN URL:",
            redirect_url
        )

        # =====================================================
        # CREATE PHONEPE PAYMENT
        # =====================================================

        try:

            payment_response = requests.post(

                PHONEPE_PG_API
                + "/checkout/v2/pay",

                json={

                    "merchantOrderId":
                        merchant_order_id,

                    # Amount in paise
                    "amount":
                        int(amount * 100),

                    "paymentFlow": {

                        "type":
                            "PG_CHECKOUT",

                        "merchantUrls": {

                            "redirectUrl":
                                redirect_url
                        }
                    }
                },

                headers={

                    "Content-Type":
                        "application/json",

                    "Authorization":
                        f"O-Bearer {token}",
                },

                timeout=30,
            )

            print(
                "\n======================================"
            )

            print(
                "PHONEPE SAMSKARA PAYMENT STATUS:",
                payment_response.status_code
            )

            print(
                "PHONEPE SAMSKARA PAYMENT RESPONSE:",
                payment_response.text
            )

            print(
                "======================================"
            )

            payment_data = (
                payment_response.json()
            )

        except Exception as e:

            print(
                "\nPHONEPE SAMSKARA PAYMENT ERROR:",
                e
            )

            booking.payment_status = "FAILED"

            booking.save(
                update_fields=[
                    "payment_status",
                    "updated_at",
                ]
            )

            messages.error(
                request,
                "Unable to start PhonePe payment."
            )

            return redirect(
                "base:devotee_booking_details",
                booking_id=booking.booking_id
            )

        # =====================================================
        # PHONEPE REDIRECT URL
        # =====================================================

        phonepe_redirect_url = (
            payment_data.get(
                "redirectUrl"
            )
        )

        print(
            "\nPHONEPE SAMSKARA REDIRECT URL:",
            phonepe_redirect_url
        )

        # =====================================================
        # REDIRECT TO PHONEPE
        # =====================================================

        if phonepe_redirect_url:

            return redirect(
                phonepe_redirect_url
            )

        # =====================================================
        # PHONEPE FAILED
        # =====================================================

        booking.payment_status = "FAILED"

        booking.save(
            update_fields=[
                "payment_status",
                "updated_at",
            ]
        )

        print(
            "\nPHONEPE SAMSKARA DID NOT RETURN redirectUrl"
        )

        print(
            "FULL RESPONSE:",
            payment_data
        )

        messages.error(
            request,
            "Unable to start payment. Please try again."
        )

        return redirect(
            "base:devotee_booking_details",
            booking_id=booking.booking_id
        )

    # =========================================================
    # GET - SHOW BOOKING PAGE
    # =========================================================

    return render(
        request,
        "devotee/samskara_booking.html",
        {
            "samskara": samskara,
        }
    )