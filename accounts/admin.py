from django.contrib import admin
from .models import Location, UserProfile, Product, CommunityPost, Message, ProductCategory, ProductLike

@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ('barangay_name', 'city', 'latitude', 'longitude')
    search_fields = ('barangay_name',)

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'role', 'email', 'location')
    list_filter = ('role', 'location')
    search_fields = ('full_name', 'email')

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'vendor', 'price', 'category', 'is_active')
    list_filter = ('category', 'is_active', 'vendor__location')
    search_fields = ('name', 'vendor__full_name')

@admin.register(CommunityPost)
class CommunityPostAdmin(admin.ModelAdmin):
    list_display = ('post_id', 'author', 'short_content', 'created_at')
    list_filter = ('author__role', 'author__location')
    search_fields = ('content', 'author__full_name')

    def short_content(self, obj):
        return obj.content[:60]

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('message_id', 'sender', 'receiver', 'short_body', 'sent_at')
    list_filter = ('sender__location', 'receiver__location')
    search_fields = ('body', 'sender__full_name', 'receiver__full_name')

    def short_body(self, obj):
        return obj.body[:60]

@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ('category_id', 'category_name')
    search_fields = ('category_name',)


@admin.register(ProductLike)
class ProductLikeAdmin(admin.ModelAdmin):
    list_display = ('like_id', 'user', 'product', 'created_at')
    list_filter = ('product__category', 'user__location')
    search_fields = ('user__full_name', 'product__name')