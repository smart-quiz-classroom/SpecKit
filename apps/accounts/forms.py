"""Validated forms for Teacher account and Team administration."""
from django import forms

from apps.accounts.models import Account, AccountPermission, Team


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name"]


class StudentAccountForm(forms.Form):
    username = forms.CharField(max_length=150)
    email = forms.EmailField(required=False)
    password = forms.CharField(widget=forms.PasswordInput)
    team = forms.ModelChoiceField(queryset=Team.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team"].queryset = Team.objects.order_by("name")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if Account.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("An account with this username already exists.")
        return username


class TeamAssignmentForm(forms.Form):
    student = forms.ModelChoiceField(queryset=Account.objects.none())
    team = forms.ModelChoiceField(queryset=Team.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Account.objects.filter(
            account_permission__role=AccountPermission.Role.STUDENT
        ).order_by("username")
        self.fields["team"].queryset = Team.objects.order_by("name")
