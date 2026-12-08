import django
from django.db import models
from django.contrib.auth.models import User
from django.db.models import Q, F
from django.core.exceptions import ValidationError
from decimal import Decimal
from django.core.validators import MinValueValidator


def make_check_constraint(q_obj, name):
    """Supports CheckConstraint across Django 5.0 and 5.1+/6.0."""
    if django.VERSION >= (5, 1):
        return models.CheckConstraint(condition=q_obj, name=name)
    return models.CheckConstraint(check=q_obj, name=name)


class Location(models.Model):
    location_id = models.AutoField(primary_key=True)
    barangay_name = models.CharField(max_length=100, unique=True)  # BR-08
    city = models.CharField(max_length=100, default='Cebu City')
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        db_table = 'locations'
        ordering = ['barangay_name']

    def __str__(self):
        return f"{self.barangay_name}, {self.city}"


class UserProfile(models.Model):
    ROLE_VENDOR = 'VENDOR'
    ROLE_CONSUMER = 'CONSUMER'

    ROLE_CHOICES = [
        (ROLE_VENDOR, 'Local Vendor / Merchant'),
        (ROLE_CONSUMER, 'Consumer'),
    ]

    profile_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        db_column='location_id',
        related_name='users'
    )  # BR-03
    email = models.EmailField(max_length=150, unique=True)  # BR-01
    full_name = models.CharField(max_length=150)
    role = models.CharField(max_length=15, choices=ROLE_CHOICES)  # BR-02
    contact_number = models.CharField(max_length=20, blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    profile_photo = models.ImageField(upload_to='profile_photos/', blank=True, null=True)
    is_active_member = models.BooleanField(default=True)
    pinned_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    pinned_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


    class Meta:
        db_table = 'user_profiles'
        constraints = [
            make_check_constraint(
                Q(role__in=['VENDOR', 'CONSUMER']),
                name='check_valid_user_role'
            )
        ]

    def __str__(self):
        return f"{self.full_name} ({self.role}) - {self.location.barangay_name}"

class ProductQuerySet(models.QuerySet):
    def visible(self):
        """Consumer-visible products: vendor is an active member AND product is active."""
        return self.filter(is_active=True, vendor__is_active_member=True)
    
class Product(models.Model):
    CATEGORY_CHOICES = [
        ('FOOD', 'Cooked Food & Delicacies'),
        ('PRODUCE', 'Fresh Produce'),
        ('GROCERY', 'Sari-Sari & Groceries'),
        ('SERVICES', 'Home Services'),
        ('OTHER', 'Other'),
    ]

    product_id = models.AutoField(primary_key=True)
    vendor = models.ForeignKey(
        UserProfile, 
        on_delete=models.CASCADE, 
        related_name='products',
        limit_choices_to={'role': 'VENDOR'}
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(
            max_digits=10,
            decimal_places=2,
            validators=[MinValueValidator(Decimal('0.01'))]
        )
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='OTHER')
    image = models.ImageField(upload_to='product_images/', blank=True, null=True)
    harvest_date = models.DateField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    objects = ProductQuerySet.as_manager()

    @property
    def is_effectively_active(self):
        return bool(self.is_active and self.vendor.is_active_member)

    class Meta:
        db_table = 'products'
        ordering = ['-created_at']
        constraints = [
            make_check_constraint(
                Q(price__gt=0),
                name='check_product_price_positive'
            )
        ]

    def __str__(self):
        return f"{self.name} - {self.vendor.full_name}"


class ProductImage(models.Model):
    image_id = models.AutoField(primary_key=True)
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='extra_images',
    )
    image = models.ImageField(upload_to='product_images/')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_images'
        ordering = ['image_id']


class CommunityPost(models.Model):
    post_id = models.AutoField(primary_key=True)
    author = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        db_column='user_id',
        related_name='community_posts',
    )
    barangay = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='community_posts',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='community_posts',
    )
    content = models.TextField(blank=True, default='')
    category = models.CharField(
        max_length=20,
        choices=Product.CATEGORY_CHOICES,
        blank=True,
        null=True,
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    latitude = models.DecimalField(max_digits=6, decimal_places=3, blank=True, null=True)
    longitude = models.DecimalField(max_digits=6, decimal_places=3, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_posts'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        # Always round coordinates to 3 decimals (~110 m) server-side
        if self.latitude is not None:
            self.latitude = Decimal(f'{round(float(self.latitude), 3):.3f}')
        if self.longitude is not None:
            self.longitude = Decimal(f'{round(float(self.longitude), 3):.3f}')
        if self.barangay_id is None and self.author_id:
            self.barangay = self.author.location
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Post #{self.post_id} by {self.author.full_name}"


class CommunityPostImage(models.Model):
    image_id = models.AutoField(primary_key=True)
    post = models.ForeignKey(
        CommunityPost,
        on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.ImageField(upload_to='community_images/')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_post_images'
        ordering = ['image_id']


class CommunityPostBoost(models.Model):
    boost_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name='post_boosts',
    )
    post = models.ForeignKey(
        CommunityPost,
        on_delete=models.CASCADE,
        related_name='boosts',
    )
    is_seen = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_post_boosts'
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'post'],
                name='unique_user_post_boost',
            )
        ]


class Message(models.Model):
    message_id = models.AutoField(primary_key=True)
    sender = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        db_column='sender_id',
        related_name='sent_messages',
    )  # BR-06
    receiver = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        db_column='receiver_id',
        related_name='received_messages',
    )  # BR-06
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='chat_messages',
    )
    body = models.TextField()
    sent_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        db_table = 'messages'
        ordering = ['sent_at', 'message_id']
        constraints = [
            make_check_constraint(
                ~Q(sender=F('receiver')),
                name='check_message_not_self',
            )  # BR-07
        ]

    def clean(self):
        if self.sender_id and self.receiver_id and self.sender_id == self.receiver_id:
            raise ValidationError("A user cannot send a direct message to themselves (BR-07).")

    def __str__(self):
        return f"Message #{self.message_id}: {self.sender.full_name} -> {self.receiver.full_name}"

class ProductCategory(models.Model):
    category_id = models.AutoField(primary_key=True)
    category_name = models.CharField(max_length=100, unique=True)

    class Meta:
        db_table = 'product_categories'
        ordering = ['category_name']
        verbose_name_plural = 'Product categories'

    def __str__(self):
        return self.category_name


class ProductLike(models.Model):
    like_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        db_column='user_id',
        related_name='product_likes',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column='product_id',
        related_name='likes',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_likes'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='unique_user_product_like',
            )  # BR-10: one like per user per product
        ]

    def __str__(self):
        return f"{self.user.full_name} liked {self.product.name}"