from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.accounts.models import Account, AccountPermission, Team, TeamMembership


@admin.register(Account)
class AccountAdmin(UserAdmin):
    pass


@admin.register(AccountPermission)
class AccountPermissionAdmin(admin.ModelAdmin):
    list_display = ("account", "role")
    list_filter = ("role",)
    search_fields = ("account__username", "account__email")


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name",)


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ("account", "team", "assigned_by", "assigned_at")
    list_filter = ("team",)
    search_fields = ("account__username", "team__name")
