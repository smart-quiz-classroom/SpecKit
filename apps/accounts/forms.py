"""Validated forms for Teacher account and Team administration."""
from django import forms

from apps.accounts.models import Account, AccountPermission, Team


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name"]
        labels = {"name": "組別名稱"}
        widgets = {"name": forms.TextInput(attrs={"placeholder": "例如：第一組", "autofocus": True})}


class StudentAccountForm(forms.Form):
    username = forms.CharField(label="帳號名稱", max_length=150,
                               widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "off"}))
    email = forms.EmailField(label="Email（選填）", required=False)
    password = forms.CharField(label="密碼", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
                               help_text="至少 8 個字元，不能全是數字，也不能太常見。")
    team = forms.ModelChoiceField(label="組別", queryset=Team.objects.none(), empty_label="請選擇組別")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team"].queryset = Team.objects.order_by("pk")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if Account.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("這個帳號名稱已經有人使用。")
        return username


class TeamAssignmentForm(forms.Form):
    student = forms.ModelChoiceField(label="學生", queryset=Account.objects.none(), empty_label="請選擇學生")
    team = forms.ModelChoiceField(label="組別", queryset=Team.objects.none(), empty_label="請選擇組別")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Account.objects.filter(
            account_permission__role=AccountPermission.Role.STUDENT
        ).order_by("username")
        self.fields["team"].queryset = Team.objects.order_by("pk")
