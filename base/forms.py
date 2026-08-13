from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import PoojaService

class RegistrationForm(UserCreationForm):
    name = forms.CharField(max_length=150, required=True)
    email = forms.EmailField(required=True)
    phone_number = forms.CharField(max_length=15, required=True)
    temple_name = forms.CharField(max_length=200, required=False)
    temple_address = forms.CharField(max_length=255, required=False)

    class Meta:
        model = User
        fields = ["name", "email", "phone_number", "password1", "password2"]

    def __init__(self, *args, role=None, **kwargs):
        self.role = role
        super().__init__(*args, **kwargs)
        if role == "temple_admin":
            self.fields["temple_name"].required = True
            self.fields["temple_address"].required = True

    def clean_phone_number(self):
        phone = self.cleaned_data["phone_number"]
        if not phone.isdigit() or len(phone) != 10:
            raise forms.ValidationError("Enter a valid 10-digit phone number.")
        return phone

    def clean(self):
        cleaned = super().clean()
        if self.role == "temple_admin":
            if not cleaned.get("temple_name"):
                self.add_error("temple_name", "Temple name is required.")
            if not cleaned.get("temple_address"):
                self.add_error("temple_address", "Temple address is required.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["name"]
        user.email = self.cleaned_data["email"]
        user.username = self.cleaned_data["phone_number"]
        if commit:
            user.save()
        return user

class PoojaServiceForm(forms.ModelForm):
    class Meta:
        model = PoojaService
        fields = [
            "name",
            "category",
            "image",
            "short_description",
            "description",
            "included_items",
            "excluded_items",
            "duration",
            "price",
            "home_service",
            "temple_service",
            "languages",
            "max_priests",
            "is_active",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Service Name"
            }),

            "category": forms.Select(attrs={
                "class": "form-control"
            }),

            "short_description": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Short Description"
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 5,
                "placeholder": "Service Description"
            }),

            "included_items": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "One item per line, e.g.\nPriest\nRequired basic materials\nPooja procedure\nMantras/ritual guidance"
            }),

            "excluded_items": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "One item per line, e.g.\nAdditional materials\nTravel charges, if applicable\nSpecial arrangements"
            }),

            "duration": forms.Select(attrs={
                "class": "form-control"
            }),

            "price": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Price"
            }),

            "languages": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Kannada, Sanskrit, Telugu"
            }),

            "max_priests": forms.NumberInput(attrs={
                "class": "form-control",
                "min": 1
            }),

            "image": forms.FileInput(attrs={
                "class": "form-control"
            }),
        }