from base.models import Notification, Booking, PriestRequirement, Temple


def notifications(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}

    role = getattr(getattr(user, "profile", None), "role", None)

    if user.is_superuser:
        qs = Notification.objects.filter(audience="admin")
    elif role == "temple_admin":
        # Temple Admins only see notifications explicitly targeted at
        # them, never the platform-wide broadcasts meant for Super Admin.
        qs = Notification.objects.filter(audience="admin", recipient=user)
    else:
        qs = Notification.objects.filter(audience="devotee", recipient=user)

    context = {
        "nav_unread_notification_count": qs.filter(is_read=False).count(),
        "nav_recent_notifications": qs[:5],
    }

    if role == "priest":
        profile = user.profile
        context["nav_priest_new_requests_count"] = Booking.objects.filter(
            priest=profile, status__in=["pending", "confirmed"]
        ).count()

    if role == "temple_admin":
        temple = Temple.objects.filter(admin=user.profile).first()
        if temple:
            context["nav_pending_requirements_count"] = PriestRequirement.objects.filter(
                temple=temple, status="pending"
            ).count()

    return context
