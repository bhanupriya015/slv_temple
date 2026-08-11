from django.contrib import messages
from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import Paginator
from django.db.models import Q
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from decimal import Decimal
import uuid
import requests
from base.models import Profile, Temple, PoojaService, Booking, PriestProfile
from base.forms import RegistrationForm, PoojaServiceForm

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
                )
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

        # Priest has not completed profile yet
        if not priest_profile:
            return redirect("base:priest_profile_complete")

        # -----------------------------------------------------
        # ON HOLD
        # -----------------------------------------------------

        if priest_profile.status == "hold":
            return redirect("base:priest_approval_pending")

        # -----------------------------------------------------
        # PENDING
        # -----------------------------------------------------

        if priest_profile.status == "pending":
            return redirect("base:priest_approval_pending")

        # -----------------------------------------------------
        # REJECTED
        # -----------------------------------------------------

        if priest_profile.status == "rejected":
            return redirect("base:priest_approval_pending")

        # -----------------------------------------------------
        # APPROVED
        # -----------------------------------------------------

        if priest_profile.status == "approved":
            return redirect("base:priest_dashboard")


    # =========================================================
    # DASHBOARD TEMPLATES
    # =========================================================

    templates = {
        "devotee": "devotee/home.html",
        "priest": "dashboard/priest_dashboard.html",
        "temple_admin": "dashboard/temple_admin_dashboard.html",
    }

    if not (
        request.user.is_superuser
        or role in templates
    ):
        return redirect("base:home")

    context = {}

    # =========================================================
    # DEVOTEE
    # =========================================================

    if role == "devotee":

        upcoming_booking = Booking.objects.filter(
            user=request.user,
            date__gte=timezone.now().date(),
            status__in=[
                "pending",
                "confirmed",
                "assigned",
            ],
        ).select_related(
            "service",
            "priest__user",
        ).order_by(
            "date",
            "created_at",
        ).first()

        context = {
            "services": PoojaService.objects.filter(
                is_active=True
            ),

            "upcoming_booking": upcoming_booking,

            "popular_poojas": PoojaService.objects.filter(
                category="pooja",
                is_active=True
            ).order_by(
                "-created_at"
            )[:4],
        }

    # =========================================================
    # ADMIN DASHBOARD
    # =========================================================

    elif request.user.is_superuser or role == "temple_admin":

        total_users = Profile.objects.count()

        total_priests = Profile.objects.filter(
            role="priest"
        ).count()

        total_temples = Temple.objects.count()

        total_services = PoojaService.objects.count()

        total_bookings = Booking.objects.filter(
            status__in=[
                "confirmed",
                "assigned",
                "completed",
            ]
        ).count()

        recent_bookings = Booking.objects.select_related(
            "user",
            "service",
            "priest__user",
        ).order_by(
            "-created_at"
        )[:5]

        context = {

            "total_users": total_users,

            "total_priests": total_priests,

            "total_temples": total_temples,

            "total_services": total_services,

            "total_bookings": total_bookings,

            "recent_bookings": recent_bookings,

            "active_nav": "overview",
        }

    return render(
        request,
        templates.get(
            role,
            "dashboard/admin_dashboard.html"
        ),
        context,
    )

def _is_platform_admin(user):
    role = getattr(getattr(user, "profile", None), "role", None)
    return user.is_superuser or role == "temple_admin"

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
    service = get_object_or_404(PoojaService, pk=pk)
    return render(request, "dashboard/book_service.html", {"service": service, "active_nav": "services"})


@login_required
def temples_view(request):
    return render(request, "dashboard/temples.html")


@login_required
def priests_view(request):
    return render(request, "dashboard/priests.html")


@login_required
def devotees_view(request):
    return render(request, "dashboard/devotees.html")


@login_required
def bookings_view(request):
    if not _is_platform_admin(request.user):
        return redirect("base:dashboard")

    bookings = Booking.objects.select_related("user", "service", "priest__user").order_by("-created_at")
    today = timezone.now().date()

    total_bookings = Booking.objects.filter(created_at__year=today.year, created_at__month=today.month).count()
    pending_assignment = Booking.objects.filter(status__in=["pending", "confirmed"], priest__isnull=True).count()
    completed = Booking.objects.filter(status="completed").count()
    cancelled = Booking.objects.filter(status="cancelled").count()
    priests = Profile.objects.filter(role="priest").select_related("user")

    return render(request, "dashboard/bookings.html", {
        "bookings": bookings, "total_bookings": total_bookings, "pending_assignment": pending_assignment,
        "completed": completed, "cancelled": cancelled, "priests": priests,
    })


# ── Services ──
@login_required
def poojas_view(request):
    return render(request, "dashboard/poojas.html")

@login_required
def hire_priest_view(request):
    return render(request, "dashboard/hire_priest.html")

@login_required
def homas_view(request):
    return render(request, "dashboard/homas.html")

@login_required
def samskaras_view(request):
    return render(request, "dashboard/samskaras.html")

@login_required
def agama_view(request):
    return render(request, "dashboard/agama.html")

@login_required
def consultancy_view(request):
    return render(request, "dashboard/consultancy.html")


# ── Finance ──
@login_required
def payments_view(request):
    return render(request, "dashboard/payments.html")


# ── System & Content ──
@login_required
def notifications_view(request):
    return render(request, "dashboard/notifications.html")

@login_required
def settings_view(request):
    return render(request, "dashboard/settings.html")

@login_required
def profile_view(request):
    return render(request, "dashboard/profile.html")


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
    popular_poojas = PoojaService.objects.filter(category="pooja", is_active=True).order_by("-created_at")[:4]
    homas = PoojaService.objects.filter(category="homa", is_active=True).order_by("-created_at")[:4]
    featured_priests = PriestProfile.objects.filter(
        status="approved", profile__role="priest"
    ).select_related("profile__user").order_by("-created_at")[:4]
    upcoming_booking = Booking.objects.filter(
        user=request.user, date__gte=timezone.now().date(), status__in=["pending", "confirmed", "assigned"]
    ).select_related("service", "priest__user").order_by("date", "created_at").first()

    return render(request, "devotee/home.html", {
        "popular_poojas": popular_poojas,
        "homas": homas,
        "featured_priests": featured_priests,
        "upcoming_booking": upcoming_booking,
        "agama_courses": FEATURED_AGAMA_COURSES,
        "samskaras": FEATURED_SAMSKARAS,
    })

def devotee_about(request):
    return render(request, "devotee/about.html")

def devotee_services(request):
    return render(request, "devotee/services.html")

def devotee_service_details(request):
    return render(request, "devotee/service_details.html")

def devotee_poojas(request):
    services = PoojaService.objects.filter(category="pooja", is_active=True).order_by("name")
    return render(request, "devotee/poojas.html", {"services": services})

def devotee_homas(request):
    services = PoojaService.objects.filter(category="homa", is_active=True).order_by("name")
    return render(request, "devotee/homas.html", {"services": services})

def devotee_samskaras(request):
    return render(request, "devotee/samskaras.html")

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

def devotee_agama_training(request):
    return render(request, "devotee/agama_training.html")

@login_required
def devotee_booking_history(request):
    bookings = Booking.objects.filter(user=request.user).select_related("service", "priest__user").order_by("-created_at")
    return render(request, "devotee/booking_history.html", {"bookings": bookings})

@login_required
def devotee_booking_details(request, booking_id):
    booking = get_object_or_404(Booking, booking_id=booking_id, user=request.user)
    return render(request, "devotee/booking_details.html", {"booking": booking})

def devotee_profile(request):
    return render(request, "devotee/profile.html")

def devotee_notifications(request):
    return render(request, "devotee/notifications.html")

def devotee_contact(request):
    return render(request, "devotee/contact.html")

def devotee_payments(request):
    return render(request, "devotee/payments.html")

def devotee_privacy(request):
    return render(request, "devotee/privacy.html")

def devotee_terms(request):
    return render(request, "devotee/terms.html")


# ── Priest Portal (frontend-only, independent of the admin dashboard) ──
def priest_registration(request):
    return render(request, "priest/registration.html")

def priest_registration_status(request):
    return render(request, "priest/registration_status.html")

def priest_dashboard(request):
    return render(request, "priest/dashboard.html")

def priest_bookings(request):
    return render(request, "priest/bookings.html")

def priest_booking_detail(request):
    return render(request, "priest/booking_detail.html")

def priest_services(request):
    return render(request, "priest/services.html")

def priest_service_detail(request):
    return render(request, "priest/service_detail.html")

def priest_availability(request):
    return render(request, "priest/availability.html")

def priest_calendar(request):
    return render(request, "priest/calendar.html")

def priest_profile(request):
    return render(request, "priest/profile.html")

def priest_documents(request):
    return render(request, "priest/documents.html")

def priest_payments(request):
    return render(request, "priest/payments.html")

def priest_notifications(request):
    return render(request, "priest/notifications.html")

def priest_settings(request):
    return render(request, "priest/settings.html")


@login_required
def update_booking(request):
    if request.method != "POST":
        return redirect("base:bookings")

    booking_id = request.POST.get("booking_id")
    priest_id = request.POST.get("priest")
    status = request.POST.get("status")
    notes = request.POST.get("notes", "").strip()

    booking = get_object_or_404(Booking, booking_id=booking_id)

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
    messages.success(request, f"Booking #{booking.booking_id} updated successfully.")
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

    messages.success(
        request,
        "Priest profile approved successfully."
    )

    return redirect("base:priest_applications")

@login_required
def reject_priest(request, pk):
    if not request.user.is_superuser:
        return redirect("base:dashboard")

    priest_profile = get_object_or_404(PriestProfile, pk=pk)

    if request.method == "POST":
        reason = request.POST.get("rejection_reason", "").strip()
        priest_profile.status = "rejected"
        priest_profile.rejection_reason = reason
        priest_profile.save()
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


# ══════════════════════════════════════════════════════════════════════════
# Temple Admin Portal (frontend-only, independent of the admin dashboard)
# ══════════════════════════════════════════════════════════════════════════

def temple_admin_registration(request):
    return render(request, "temple_admin/registration.html")

def temple_admin_registration_status(request):
    return render(request, "temple_admin/registration_status.html")

def temple_admin_dashboard_view(request):
    return render(request, "temple_admin/dashboard.html")

def temple_admin_priest_requirements(request):
    return render(request, "temple_admin/priest_requirements.html")

def temple_admin_priest_requests(request):
    return render(request, "temple_admin/priest_requests.html")

def temple_admin_priest_request_detail(request):
    return render(request, "temple_admin/priest_request_detail.html")

def temple_admin_services(request):
    return render(request, "temple_admin/services.html")

def temple_admin_service_detail(request):
    return render(request, "temple_admin/service_detail.html")

def temple_admin_bookings(request):
    return render(request, "temple_admin/bookings.html")

def temple_admin_booking_detail(request):
    return render(request, "temple_admin/booking_detail.html")

def temple_admin_festivals(request):
    return render(request, "temple_admin/festivals.html")

def temple_admin_consultancy(request):
    return render(request, "temple_admin/consultancy.html")

def temple_admin_documents(request):
    return render(request, "temple_admin/documents.html")

def temple_admin_notifications(request):
    return render(request, "temple_admin/notifications.html")

def temple_admin_temple_profile(request):
    return render(request, "temple_admin/temple_profile.html")

def temple_admin_profile(request):
    return render(request, "temple_admin/profile.html")

def temple_admin_settings(request):
    return render(request, "temple_admin/settings.html")

    return redirect("base:priests_list")