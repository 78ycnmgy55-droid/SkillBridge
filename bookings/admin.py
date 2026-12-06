from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("learner", "offering", "start_time", "end_time", "status")
    list_filter = ("status", "created_at")
    search_fields = ("learner__username", "offering__skill__name", "message")
