from django.contrib import admin

from .models import Category, Drill, Favourite


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "order")
    list_editable = ("order",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Drill)
class DrillAdmin(admin.ModelAdmin):
    """Only staff can reach this screen, so only administrators publish public drills."""

    list_display = ("name", "category", "difficulty", "duration_minutes", "is_published", "owner", "has_video")
    list_filter = ("is_published", "category", "difficulty")
    search_fields = ("name", "short_description")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ()
    fieldsets = (
        (None, {"fields": ("name", "slug", "category", "is_published", "owner")}),
        ("Content", {"fields": ("short_description", "description", "instructions", "image", "youtube_url")}),
        ("Details", {"fields": ("duration_minutes", "sets", "reps", "equipment", "difficulty", "difficulty_note", "safety_notes")}),
    )

    @admin.display(boolean=True, description="Video")
    def has_video(self, obj):
        return bool(obj.youtube_id)


@admin.register(Favourite)
class FavouriteAdmin(admin.ModelAdmin):
    list_display = ("user", "drill", "created_at")
    raw_id_fields = ("user", "drill")
