from django import forms

from .models import StoreType


class CreateStoreWithOwnerForm(forms.Form):
    """Super Admin form: a new customer in one step."""

    store_name = forms.CharField(max_length=150)
    store_type = forms.TypedChoiceField(
        choices=StoreType.choices,
        initial=StoreType.CLOTHING,
        required=False,
        empty_value=StoreType.CLOTHING,
        help_text="Decides the starting units and size sets. Footwear stores get Piece and shoe sizes only.",
    )
    store_phone = forms.CharField(max_length=30, required=False)
    store_address = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), required=False)
    branch_name = forms.CharField(max_length=100, initial="Main")
    branch_code = forms.CharField(max_length=10, initial="MAIN", help_text="Used in bill numbers, e.g. MAIN.")
    owner_username = forms.CharField(max_length=150, help_text="The owner logs in with this.")
    owner_first_name = forms.CharField(max_length=150, required=False)
    owner_last_name = forms.CharField(max_length=150, required=False)
    owner_phone = forms.CharField(max_length=30, required=False)
    owner_email = forms.EmailField(required=False)
