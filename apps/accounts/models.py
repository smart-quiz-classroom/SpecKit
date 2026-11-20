"""Authenticated accounts and stable classroom team membership."""
from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models


class AccountManager(UserManager):
    """Create accounts together with their separately stored role."""

    def create_user(self, username, email=None, password=None, **extra_fields):
        role = extra_fields.pop("role", AccountPermission.Role.STUDENT)
        account = super().create_user(
            username=username, email=email, password=password, **extra_fields
        )
        AccountPermission.objects.create(account=account, role=role)
        return account

    def create_student(self, username, email=None, password=None, **extra_fields):
        return self.create_user(
            username,
            email=email,
            password=password,
            role=AccountPermission.Role.STUDENT,
            **extra_fields,
        )

    def create_teacher(self, username, email=None, password=None, **extra_fields):
        return self.create_user(
            username,
            email=email,
            password=password,
            role=AccountPermission.Role.TEACHER,
            **extra_fields,
        )

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        account = super().create_superuser(
            username=username, email=email, password=password, **extra_fields
        )
        AccountPermission.objects.update_or_create(
            account=account, defaults={"role": AccountPermission.Role.TEACHER}
        )
        return account


class Account(AbstractUser):
    """Django-authenticated identity; role data lives in AccountPermission."""

    objects = AccountManager()

    class Meta:
        db_table = "account"


class AccountPermission(models.Model):
    """A separately stored Teacher/Student role assignment for an account."""

    class Role(models.TextChoices):
        TEACHER = "teacher", "Teacher"
        STUDENT = "student", "Student"

    account = models.OneToOneField(
        Account, on_delete=models.CASCADE, related_name="account_permission"
    )
    role = models.CharField(max_length=16, choices=Role.choices)

    class Meta:
        db_table = "account_permission"

    def __str__(self):
        return f"{self.account.username}: {self.get_role_display()}"


class Team(models.Model):
    """A stable group identity shared across quiz activities."""

    name = models.CharField(max_length=80, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "team"
        ordering = ["name"]

    def __str__(self):
        return self.name


class TeamMembership(models.Model):
    """One globally stable Team assignment per Student account."""

    account = models.OneToOneField(
        Account, on_delete=models.CASCADE, related_name="team_membership"
    )
    team = models.ForeignKey(
        Team, on_delete=models.PROTECT, related_name="memberships"
    )
    assigned_by = models.ForeignKey(
        Account,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="team_assignments_made",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "team_membership"

    def clean(self):
        if self.account_id:
            try:
                role = self.account.account_permission.role
            except AccountPermission.DoesNotExist as exc:
                raise ValidationError(
                    {"account": "The account must have an assigned role."}
                ) from exc
            if role != AccountPermission.Role.STUDENT:
                raise ValidationError(
                    {"account": "Only Student accounts can belong to a Team."}
                )
        if self.assigned_by_id:
            try:
                role = self.assigned_by.account_permission.role
            except AccountPermission.DoesNotExist as exc:
                raise ValidationError(
                    {"assigned_by": "The assigning account must have a role."}
                ) from exc
            if role != AccountPermission.Role.TEACHER:
                raise ValidationError(
                    {"assigned_by": "Only a Teacher can assign a Team membership."}
                )

    def __str__(self):
        return f"{self.account.username} → {self.team.name}"
