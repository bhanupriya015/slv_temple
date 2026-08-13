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
    STATUS_CHOICES = (
        ("pending", "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    )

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
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="approved")
    rejection_reason = models.TextField(blank=True)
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
    samskara = models.ForeignKey(
    "Samskara",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="bookings"
)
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

    @property
    def display_name(self):
        if self.service:
            return self.service.name
        if self.samskara:
            return self.samskara.name
        return "Booking"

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

    qualification = models.CharField(
        max_length=255,
        blank=True,
        help_text="Example: Veda Vedanta Vidyapeetha",
    )

    experience_years = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Years of experience performing rituals.",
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

    is_available = models.BooleanField(
        default=True,
        help_text="Whether this priest is currently available to accept new bookings.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return f"{self.profile.user.get_full_name()} - Priest Profile"


class PriestUnavailableDate(models.Model):
    priest = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="unavailable_dates",
        limit_choices_to={"role": "priest"},
    )
    date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date"]
        unique_together = ("priest", "date")

    def __str__(self):
        return f"{self.priest.user.username} - {self.date}"


class PriestDocument(models.Model):
    DOCUMENT_TYPE_CHOICES = (
        ("qualification", "Qualification Certificate"),
        ("identity", "Identity Document (Aadhaar)"),
        ("agama_certificate", "Agama Training Certificate"),
        ("other", "Other Document"),
    )
    STATUS_CHOICES = (
        ("pending", "Pending Review"),
        ("verified", "Verified"),
        ("rejected", "Action Needed"),
    )

    priest = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="documents",
        limit_choices_to={"role": "priest"},
    )
    document_type = models.CharField(max_length=30, choices=DOCUMENT_TYPE_CHOICES, default="other")
    file = models.FileField(upload_to="priests/documents/")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.priest.user.username} - {self.get_document_type_display()}"

class AgamaCourse(models.Model):

    FORMAT_CHOICES = (
        ("online", "Online"),
        ("in_person", "In-Person"),
        ("hybrid", "Hybrid"),
    )

    DURATION_CHOICES = (
        ("1 Week", "1 Week"),
        ("2 Weeks", "2 Weeks"),
        ("1 Month", "1 Month"),
        ("3 Months", "3 Months"),
        ("6 Months", "6 Months"),
    )

    name = models.CharField(max_length=200)

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    duration = models.CharField(
        max_length=30,
        choices=DURATION_CHOICES,
        default="1 Week"
    )

    course_format = models.CharField(
        max_length=20,
        choices=FORMAT_CHOICES,
        default="online"
    )

    trainer = models.CharField(
        max_length=150,
        blank=True
    )

    description = models.TextField(
        blank=True
    )

    image = models.ImageField(
        upload_to="agama_courses/",
        blank=True,
        null=True
    )

    icon = models.CharField(
        max_length=10,
        default="📖",
        blank=True
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

class AgamaEnrollment(models.Model):

    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    )

    PAYMENT_STATUS_CHOICES = (
        ("PENDING", "Pending"),
        ("SUCCESS", "Success"),
        ("FAILED", "Failed"),
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="agama_enrollments"
    )

    course = models.ForeignKey(
        AgamaCourse,
        on_delete=models.CASCADE,
        related_name="enrollments"
    )

    name = models.CharField(
        max_length=150
    )

    phone = models.CharField(
        max_length=20
    )

    email = models.EmailField()

    address = models.TextField()

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending"
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="PENDING"
    )

    merchant_order_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    transaction_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return f"{self.user.username} - {self.course.name}"

class Samskara(models.Model):

    CATEGORY_CHOICES = [
        ("birth", "Birth Rites"),
        ("childhood", "Childhood"),
        ("coming_of_age", "Coming of Age"),
        ("marriage", "Marriage"),
        ("last_rites", "Last Rites"),
    ]

    name = models.CharField(max_length=200)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )
    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES
    )
    description = models.TextField(blank=True)

    image = models.ImageField(
        upload_to="samskaras/",
        blank=True,
        null=True
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Notification(models.Model):
    AUDIENCE_CHOICES = (
        ("admin", "Admin"),
        ("devotee", "Devotee"),
    )

    audience = models.CharField(max_length=10, choices=AUDIENCE_CHOICES)
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
        help_text="Blank for audience=admin (visible to all platform admins).",
    )
    title = models.CharField(max_length=200)
    message = models.CharField(max_length=255, blank=True)
    link_name = models.CharField(max_length=100, blank=True, help_text="A base: url name")
    link_kwargs = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class SupportMessage(models.Model):
    SENDER_CHOICES = (
        ("devotee", "Devotee"),
        ("admin", "Admin"),
    )

    devotee = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="support_messages",
    )
    sender_role = models.CharField(max_length=10, choices=SENDER_CHOICES)
    sender = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_support_messages",
    )
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.devotee.username} - {self.created_at:%Y-%m-%d %H:%M}"


class TempleDocument(models.Model):
    DOCUMENT_TYPE_CHOICES = (
        ("registration", "Temple Registration Document"),
        ("trust_deed", "Trust / Management Document"),
        ("temple_certificate", "Temple Certificate"),
        ("admin_identity", "Admin Identity Document"),
        ("other", "Other Document"),
    )
    STATUS_CHOICES = (
        ("pending", "Pending Review"),
        ("verified", "Verified"),
        ("rejected", "Action Needed"),
    )

    temple = models.ForeignKey(Temple, on_delete=models.CASCADE, related_name="documents")
    document_type = models.CharField(max_length=30, choices=DOCUMENT_TYPE_CHOICES, default="other")
    file = models.FileField(upload_to="temples/documents/")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.temple.name} - {self.get_document_type_display()}"


class PriestRequirement(models.Model):
    CATEGORY_CHOICES = PoojaService.CATEGORY_CHOICES

    LOCATION_CHOICES = (
        ("temple", "Temple"),
        ("devotee_home", "Devotee's Home"),
        ("either", "Either"),
    )

    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("confirmed", "Confirmed"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    )

    temple = models.ForeignKey(Temple, on_delete=models.CASCADE, related_name="priest_requirements")
    created_by = models.ForeignKey(
        Profile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="priest_requirements_created",
        limit_choices_to={"role": "temple_admin"},
    )
    service_name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="pooja")
    priests_needed = models.PositiveIntegerField(default=1)
    required_date = models.DateField()
    required_time = models.CharField(max_length=50, blank=True)
    language = models.CharField(max_length=100, blank=True)
    location_preference = models.CharField(max_length=20, choices=LOCATION_CHOICES, default="temple")
    experience_preference = models.CharField(max_length=150, blank=True)
    additional_notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.service_name} - {self.temple.name}"