from django.contrib.auth.models import User
from django.db import models


class Profile(models.Model):
    ROLE_CHOICES = (
        ("devotee", "Devotee"),
        ("priest", "Priest"),
        ("temple_admin", "Temple Admin"),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    phone_number = models.CharField(max_length=15, blank=True, null=True)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Temple(models.Model):
    name = models.CharField(max_length=200)
    deity = models.CharField(max_length=150, blank=True)
    location = models.CharField(max_length=255)
    contact_number = models.CharField(max_length=15, blank=True)
    description = models.TextField(blank=True)
    admin = models.ForeignKey(
        Profile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="temples",
        limit_choices_to={"role": "temple_admin"},
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

class PoojaService(models.Model):
    CATEGORY_CHOICES = (
        ("pooja", "Pooja"),
        ("homa", "Homa"),
        ("abhisheka", "Abhisheka"),
        ("festival", "Festival"),
        ("ceremony", "Ceremony"),
        ("other", "Other"),
    )

    DURATION_CHOICES = (
        ("30 Minutes", "30 Minutes"),
        ("1 Hour", "1 Hour"),
        ("2 Hours", "2 Hours"),
        ("Half Day", "Half Day"),
        ("Full Day", "Full Day"),
    )

    name = models.CharField(max_length=200)
    category = models.CharField(max_length=20,choices=CATEGORY_CHOICES,default="pooja")
    image = models.ImageField(upload_to="pooja_services/",blank=True,null=True)
    short_description = models.CharField(max_length=250,blank=True)
    description = models.TextField(blank=True)
    included_items = models.TextField(blank=True, help_text="One item per line. Shown to devotees as 'What is Included'.")
    excluded_items = models.TextField(blank=True, help_text="One item per line. Shown to devotees as 'What is Not Included'.")
    duration = models.CharField(max_length=20,choices=DURATION_CHOICES)
    price = models.DecimalField(max_digits=10,decimal_places=2)
    home_service = models.BooleanField(default=True)
    temple_service = models.BooleanField(default=True)
    languages = models.CharField(max_length=255,help_text="Example: Kannada, Sanskrit, Telugu")
    max_priests = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

class Booking(models.Model):
    PAYMENT_STATUS_CHOICES = (
        ("PENDING", "Pending"),
        ("SUCCESS", "Success"),
        ("FAILED", "Failed"),
    )
    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("assigned", "Priest Assigned"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    )

    booking_id = models.CharField(max_length=20, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bookings")
    service = models.ForeignKey(PoojaService, on_delete=models.SET_NULL, null=True, blank=True)
    priest = models.ForeignKey(
        Profile, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="priest_bookings", limit_choices_to={"role": "priest"},
    )
    flow = models.CharField(max_length=20, default="pooja")
    date = models.DateField()
    time_slot = models.CharField(max_length=50, blank=True)
    language = models.CharField(max_length=50, blank=True)
    pooja_items = models.CharField(max_length=50, blank=True)
    address = models.CharField(max_length=255)
    contact = models.CharField(max_length=15)
    notes = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, blank=True)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS_CHOICES, default="PENDING")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.booking_id

class PriestProfile(models.Model):

    STATUS_CHOICES = (
        ("pending", "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("hold", "On Hold"),
    )

    profile = models.OneToOneField(
        Profile,
        on_delete=models.CASCADE,
        related_name="priest_profile",
        limit_choices_to={"role": "priest"},
    )

    profile_photo = models.ImageField(
        upload_to="priests/profile/",
        blank=True,
        null=True,
    )

    languages = models.CharField(
        max_length=255,
        help_text="Example: Kannada, Sanskrit, Telugu",
    )

    specializations = models.TextField(
        help_text="Example: Satyanarayana Pooja, Ganapathi Homa, Rudrabhisheka",
    )

    service_locations = models.CharField(
        max_length=500,
        help_text="Example: Bengaluru, Tumakuru, Mysuru",
    )

    bank_name = models.CharField(
        max_length=150,
        blank=True,
    )

    account_holder_name = models.CharField(
        max_length=150,
        blank=True,
    )

    account_number = models.CharField(
        max_length=50,
        blank=True,
    )

    ifsc_code = models.CharField(
        max_length=20,
        blank=True,
    )

    upi_id = models.CharField(
        max_length=100,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
    )

    rejection_reason = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return f"{self.profile.user.get_full_name()} - Priest Profile"