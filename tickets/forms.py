from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from .models import Event


class EventForm(forms.ModelForm):
    starts_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        label="Event start (IST)",
    )

    class Meta:
        model = Event
        fields = ["title", "category", "description", "venue", "starts_at", "capacity", "price", "is_public"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}
        labels = {"price": "Price per ticket (₹)", "is_public": "Publish to Discover"}
        help_texts = {"price": "Demo only; no funds are collected."}

    def clean_starts_at(self):
        value = self.cleaned_data["starts_at"]
        if value <= timezone.now():
            raise forms.ValidationError("Choose a future date and time.")
        return value


class BookForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=8, initial=1, label="Number of tickets")
    confirm = forms.BooleanField(label="I understand this is a simulated payment and no money will move.")


class CheckCodeForm(forms.Form):
    code = forms.UUIDField(label="Ticket code", help_text="Paste the UUID printed below the QR.")


class RegisterForm(UserCreationForm):
    email = forms.EmailField(help_text="Demo confirmations are printed to the server console only.")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")
