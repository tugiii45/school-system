from django.contrib import admin

from .models import BestStreak, Excuse


@admin.register(Excuse)
class ExcuseAdmin(admin.ModelAdmin):
    list_display = ("learner", "assignment", "given_by", "created_at")


@admin.register(BestStreak)
class BestStreakAdmin(admin.ModelAdmin):
    list_display = ("learner", "length")
