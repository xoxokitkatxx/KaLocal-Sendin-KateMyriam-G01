from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.utils.timesince import timesince
from .models import UserProfile, Location, Product, ProductImage, CommunityPost, Message, ProductLike
from .forms import (KaLocalRegistrationForm, UserProfileUpdateForm, ProductForm, CommunityPostForm, MessageForm, )
from django.db import transaction
from django.db.models import Q, Count
from django.db.models import Exists, OuterRef
from accounts.models import CommunityPostImage, CommunityPostBoost
from django.views.decorators.http import require_GET, require_POST
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.views.decorators.http import require_GET, require_POST
import math
from django.urls import reverse
from .geo import (
    CEBU_CITY_CENTER,
    DEFAULT_RADIUS_KM,
    MAX_CEBU_DISTANCE_KM,
    MAX_RADIUS_KM,
    MIN_RADIUS_KM,
    haversine_km,
)
from .selectors import (
    build_google_maps_url,
    get_top_vendors,
    get_vendor_active_products,
    get_vendor_top_products,
    get_vendor_with_stats,
    nearby_vendors,
    get_top_vendors_all,
)
from .templatetags.kalocal_tags import category_label, category_tag_class, initial, vendor_pic_color_class
from django.template.loader import render_to_string
from io import BytesIO
from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from django.utils.http import url_has_allowed_host_and_scheme
import logging
import re
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email


logger = logging.getLogger(__name__)

def _get_or_create_user_profile(user):
    """Helper to safely fetch or create a profile (e.g., for superusers)."""
    try:
        return user.profile
    except UserProfile.DoesNotExist:
        default_location = Location.objects.first()
        if not default_location:
            default_location, _ = Location.objects.get_or_create(
                barangay_name='Apas',
                defaults={'city': 'Cebu City'}
            )
        return UserProfile.objects.create(
            user=user,
            full_name=user.username,
            email=user.email or f"{user.username}@kalocal.local",
            role=UserProfile.ROLE_CONSUMER,
            location=default_location,
        )


@login_required
def dashboard_view(request):
    profile = _get_or_create_user_profile(request.user)
    barangays = Location.objects.all()

    q = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    freshness = request.GET.get('freshness', '').strip()

    if profile.role == UserProfile.ROLE_VENDOR:
        all_vendor_products = Product.objects.filter(vendor=profile).select_related('vendor', 'vendor__location')
        total_products_count = all_vendor_products.count()
        active_count = all_vendor_products.filter(is_active=True).count() if profile.is_active_member else 0
        is_active_only_filter = request.GET.get('active_only') == '1'

        products = all_vendor_products
        if is_active_only_filter:
            products = products.filter(is_active=True) if profile.is_active_member else products.none()
        if q:
            matching_cats = [
                code for code, label in Product.CATEGORY_CHOICES
                if q.lower() in label.lower() or q.lower() in code.lower()
            ]
            products = products.filter(
                Q(name__icontains=q) | Q(description__icontains=q) | Q(category__in=matching_cats)
            )
        has_filters = bool(q or is_active_only_filter)
        return render(request, 'dashboards/vendor_home.html', {
            'profile': profile,
            'barangays': barangays,
            'selected_location': profile.location,
            'products': products,
            'total_products_count': total_products_count,
            'active_products_count': active_count,
            'is_active_only_filter': is_active_only_filter,
            'has_filters': has_filters,
        })

    selected_location = profile.location
    location_param = request.GET.get('location')
    if location_param == 'all':
        selected_location = None
    elif location_param and location_param.isdecimal():
        selected_location = Location.objects.filter(pk=location_param).first() or profile.location

    liked_only = request.GET.get('liked') == '1'
    liked_count = ProductLike.objects.filter(
        user=profile,
        product__is_active=True,
        product__vendor__is_active_member=True,
    ).count()

    user_like_subquery = ProductLike.objects.filter(product=OuterRef('pk'), user=profile)
    products = (
        Product.objects.visible()
        .select_related('vendor', 'vendor__location')
        .annotate(user_liked=Exists(user_like_subquery))
    )
    if selected_location is not None:
        products = products.filter(vendor__location=selected_location)
    if liked_only:
        products = products.filter(user_liked=True)

    if q:
        products = products.filter(
            Q(name__icontains=q) | Q(description__icontains=q) | Q(vendor__full_name__icontains=q)
        )
    if category:
        products = products.filter(category=category)
    if min_price:
        try:
            products = products.filter(price__gte=Decimal(min_price))
        except (InvalidOperation, ValueError):
            pass
    if max_price:
        try:
            products = products.filter(price__lte=Decimal(max_price))
        except (InvalidOperation, ValueError):
            pass
    if freshness == 'today':
        products = products.filter(created_at__date=timezone.localdate())
    elif freshness == '3days':
        products = products.filter(created_at__gte=timezone.now() - timedelta(days=3))

    # Build preserved query strings for the All Barangays and Liked toggle buttons
    liked_params = request.GET.copy()
    if liked_only:
        liked_params.pop('liked', None)
    else:
        liked_params['liked'] = '1'

    all_brgy_params = request.GET.copy()
    if selected_location is None:
        all_brgy_params.pop('location', None)
    else:
        all_brgy_params['location'] = 'all'

    has_filters = bool(q or category or min_price or max_price or freshness or location_param or liked_only)
    return render(request, 'dashboards/consumer_home.html', {
        'profile': profile,
        'barangays': barangays,
        'selected_location': selected_location,
        'is_all_barangays': selected_location is None,
        'liked_only': liked_only,
        'liked_count': liked_count,
        'liked_toggle_qs': liked_params.urlencode(),
        'all_brgy_toggle_qs': all_brgy_params.urlencode(),
        'products': products,
        'has_filters': has_filters,
    })

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = KaLocalRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Welcome to KaLocal! Your account has been created.")
            return redirect('dashboard')
    else:
        form = KaLocalRegistrationForm()

    return render(request, 'accounts/register.html', {
    'form': form,
    'barangays': Location.objects.all(),
})

def _get_landing_context():
    """Return cached (10 min) public stats, category counts, and top 3 active vendors."""
    cached = cache.get('kl_landing_public_data')
    if cached is not None:
        return cached

    active_vendors_qs = UserProfile.objects.filter(
        role=UserProfile.ROLE_VENDOR,
        is_active_member=True,
    )
    vendor_count = active_vendors_qs.count()
    barangay_count = (
        active_vendors_qs.filter(location__isnull=False)
        .values('location_id')
        .distinct()
        .count()
    )
    visible_products = Product.objects.visible()
    listing_count = visible_products.count()

    # Real active listing count per category
    raw_cat_counts = {
        row['category']: row['total']
        for row in visible_products.values('category').annotate(total=Count('product_id'))
    }
    category_tiles = [
        {
            'code': 'FOOD',
            'name': 'Cooked Food & Delicacies',
            'count': raw_cat_counts.get('FOOD', 0),
            'icon': 'food',
        },
        {
            'code': 'PRODUCE',
            'name': 'Fresh Produce',
            'count': raw_cat_counts.get('PRODUCE', 0),
            'icon': 'produce',
        },
        {
            'code': 'GROCERY',
            'name': 'Sari-Sari & Groceries',
            'count': raw_cat_counts.get('GROCERY', 0),
            'icon': 'grocery',
        },
        {
            'code': 'SERVICES',
            'name': 'Home Services',
            'count': raw_cat_counts.get('SERVICES', 0),
            'icon': 'services',
        },
    ]

    top_vendors = list(get_top_vendors_all(limit=3))

    data = {
        'vendor_count_display': f'{vendor_count:,}+',
        'barangay_count_display': f'{barangay_count:,}+',
        'listing_count_display': f'{listing_count:,}+',
        'category_tiles': category_tiles,
        'top_vendors': top_vendors,
    }
    cache.set('kl_landing_public_data', data, 600)  # 10 minutes
    return data


def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('admin:index')
        return redirect('dashboard')

    next_url = request.POST.get('next') or request.GET.get('next', '')

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            if user.is_superuser:
                return redirect('admin:index')
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect('dashboard')
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()

    for field in form.fields.values():
        field.widget.attrs['class'] = 'lp-input'

    return render(request, 'accounts/login.html', {
        'form': form,
        'next': next_url,
        'landing': _get_landing_context(),
        'current_year': timezone.now().year,
    })

def _invalidate_user_sessions(user):
    """Sign out all active sessions belonging to `user` after a password reset."""
    user_id_str = str(user.pk)
    for session in Session.objects.filter(expire_date__gte=timezone.now()):
        data = session.get_decoded()
        if str(data.get('_auth_user_id')) == user_id_str:
            session.delete()


@require_POST
def forgot_password_view(request):
    # Logged-out users only
    if request.user.is_authenticated:
        return JsonResponse(
            {'ok': False, 'errors': {'email': 'You are already logged in.'}},
            status=400,
        )

    email = request.POST.get('email', '').strip().lower()
    new_password = request.POST.get('new_password', '')
    confirm_password = request.POST.get('confirm_password', '')

    # Rate limits: 5 attempts / IP / 15 min AND 5 attempts / email / 1 hour
    ip = (request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip()
          or request.META.get('REMOTE_ADDR', 'unknown'))
    ip_key = f'fp_ip:{ip}'
    ip_hits = cache.get(ip_key, 0) + 1
    cache.set(ip_key, ip_hits, timeout=15 * 60)

    email_hits = 0
    if email:
        email_key = f'fp_email:{email}'
        email_hits = cache.get(email_key, 0) + 1
        cache.set(email_key, email_hits, timeout=60 * 60)

    if ip_hits > 5 or email_hits > 5:
        return JsonResponse(
            {'ok': False, 'errors': {'email': 'Too many attempts. Please try again later.'}},
            status=429,
        )

    errors = {}

    # 1. Validate email format
    try:
        validate_email(email)
    except DjangoValidationError:
        errors['email'] = 'Enter a valid email address.'

    # 2. Validate new password (>= 8 chars, at least one letter and one number)
    if (
        len(new_password) < 8
        or not re.search(r'[A-Za-z]', new_password)
        or not re.search(r'\d', new_password)
    ):
        errors['new_password'] = 'Use at least 8 characters with letters and numbers.'

    # 3. Validate confirmation match
    if new_password != confirm_password:
        errors['confirm_password'] = 'Passwords do not match.'

    if errors:
        return JsonResponse({'ok': False, 'errors': errors}, status=400)

    # Look up user by email (case-insensitive) without leaking role
    matches = list(User.objects.filter(email__iexact=email)[:2])
    if len(matches) == 0:
        return JsonResponse(
            {'ok': False, 'errors': {'email': "We couldn't find an account with that email."}},
            status=400,
        )
    if len(matches) > 1:
        return JsonResponse(
            {'ok': False, 'errors': {'email': 'Unable to reset password for this email. Please contact support.'}},
            status=400,
        )

    user = matches[0]

    # Run Django's AUTH_PASSWORD_VALIDATORS (blocks similarity to username/email, common passwords)
    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        return JsonResponse(
            {'ok': False, 'errors': {'new_password': exc.messages[0]}},
            status=400,
        )

    with transaction.atomic():
        user.set_password(new_password)
        user.save(update_fields=['password'])

    # Invalidate all existing sessions for this user
    _invalidate_user_sessions(user)

    # Audit log (user id, timestamp, IP — NEVER the password)
    logger.info(
        'Password reset completed for user_id=%s at %s from ip=%s',
        user.pk,
        timezone.now().isoformat(),
        ip,
    )

    # Notification email (uses console backend safely if SMTP isn't configured yet)
    send_mail(
        subject='Your KaLocal password was changed',
        message='Your Kal Local password was changed. If this wasn\'t you, contact support.',
        from_email=None,
        recipient_list=[user.email],
        fail_silently=True,
    )

    return JsonResponse({'ok': True})

@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('login')


@login_required
def profile_view(request):
    profile = _get_or_create_user_profile(request.user)

    if request.method == 'POST':
        was_active = profile.is_active_member
        form = UserProfileUpdateForm(
            request.POST,
            instance=profile,
            user_instance=request.user
        )
        if form.is_valid():
            updated = form.save()
            if updated.role == UserProfile.ROLE_VENDOR and was_active and not updated.is_active_member:
                messages.success(request, "Changes saved · store set to inactive")
            else:
                messages.success(request, "Changes saved")
            return redirect('profile')
    else:
        form = UserProfileUpdateForm(
            instance=profile,
            user_instance=request.user
        )

    return render(request, 'accounts/profile.html', {
        'profile': profile,
        'form': form,
        'barangays': Location.objects.all(),
    })

ALLOWED_AVATAR_TYPES = {'image/jpeg', 'image/png', 'image/webp'}

@login_required
@require_POST
def profile_photo_upload_view(request):
    profile = _get_or_create_user_profile(request.user)
    photo = request.FILES.get('profile_photo')
    if not photo:
        return JsonResponse({'ok': False, 'error': 'Please choose an image file.'}, status=400)
    if getattr(photo, 'content_type', '') not in ALLOWED_AVATAR_TYPES:
        return JsonResponse({'ok': False, 'error': 'Only JPG, PNG, and WebP images are allowed.'}, status=400)
    if photo.size > 5 * 1024 * 1024:
        return JsonResponse({'ok': False, 'error': 'Image must be 5 MB or smaller.'}, status=400)

    try:
        img = Image.open(photo)
        img = ImageOps.exif_transpose(img).convert('RGB')
        img = ImageOps.fit(img, (400, 400), method=Image.Resampling.LANCZOS)
        buf = BytesIO()
        img.save(buf, format='JPEG', quality=88)
    except Exception:
        return JsonResponse({'ok': False, 'error': 'Invalid or corrupted image file.'}, status=400)

    with transaction.atomic():
        if profile.profile_photo:
            profile.profile_photo.delete(save=False)
        profile.profile_photo.save(
            f'avatar_{profile.pk}.jpg',
            ContentFile(buf.getvalue()),
            save=True,
        )

    return JsonResponse({
        'ok': True,
        'photo_url': profile.profile_photo.url,
        'message': 'Profile photo updated',
    })


@login_required
@require_POST
def profile_photo_remove_view(request):
    profile = _get_or_create_user_profile(request.user)
    with transaction.atomic():
        if profile.profile_photo:
            profile.profile_photo.delete(save=False)
            profile.profile_photo = None
            profile.save(update_fields=['profile_photo'])
    return JsonResponse({'ok': True, 'message': 'Profile photo removed'})

@login_required
@require_POST
def delete_account_view(request):
    if request.method == 'POST':
        user = request.user
        logout(request)
        user.delete()
        messages.success(request, "Your KaLocal account has been permanently deleted.")
        return redirect('login')
    return redirect('profile')

@login_required
def product_create_view(request):
    profile = _get_or_create_user_profile(request.user)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    # Security: Restrict to VENDOR role only
    if profile.role != UserProfile.ROLE_VENDOR:
        if is_ajax:
            return JsonResponse({'ok': False, 'errors': {'__all__': ['Only vendors can manage products.']}}, status=403)
        messages.error(request, "Access denied. Only vendors can manage products.")
        return redirect('dashboard')

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                product = form.save(commit=False)
                product.vendor = profile
                product.save()

                # Handle up to 4 photos from the modal
                extra_files = request.FILES.getlist('photos')[:4]
                if extra_files:
                    if not product.image:
                        product.image = extra_files[0]
                        product.save(update_fields=['image'])
                        extra_files = extra_files[1:]
                    for f in extra_files[:3]:
                        ProductImage.objects.create(product=product, image=f)

            if is_ajax:
                return JsonResponse({'ok': True, 'product_id': product.pk})
            messages.success(request, f"'{product.name}' was successfully added to your catalog!")
            return redirect('vendor_dashboard')

        if is_ajax:
            return JsonResponse({'ok': False, 'errors': form.errors}, status=400)
    else:
        form = ProductForm()

    return render(request, 'accounts/product_form.html', {
        'form': form,
        'action': 'Add New',
    })


@login_required
def product_update_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    if profile.role != UserProfile.ROLE_VENDOR:
        if is_ajax:
            return JsonResponse({'ok': False, 'errors': {'__all__': ['Only vendors can manage products.']}}, status=403)
        messages.error(request, "Access denied. Only vendors can manage products.")
        return redirect('dashboard')

    product = get_object_or_404(Product, pk=pk, vendor=profile)

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            with transaction.atomic():
                product = form.save()

                # 1. Remove any photos the vendor deleted in the modal
                remove_ids = request.POST.getlist('remove_photos')
                if 'cover' in remove_ids and product.image:
                    product.image.delete(save=False)
                    product.image = None
                    product.save(update_fields=['image'])
                extra_remove_ids = [int(i) for i in remove_ids if str(i).isdecimal()]
                if extra_remove_ids:
                    ProductImage.objects.filter(product=product, pk__in=extra_remove_ids).delete()

                # 2. Save newly uploaded photos (capped at 4 total)
                current_total = (1 if product.image else 0) + product.extra_images.count()
                room = max(0, 4 - current_total)
                for f in request.FILES.getlist('photos')[:room]:
                    if not product.image:
                        product.image = f
                        product.save(update_fields=['image'])
                    else:
                        ProductImage.objects.create(product=product, image=f)

            if is_ajax:
                return JsonResponse({'ok': True, 'product_id': product.pk})
            messages.success(request, f"'{product.name}' was successfully updated!")
            return redirect('vendor_dashboard')

        if is_ajax:
            return JsonResponse({'ok': False, 'errors': form.errors}, status=400)
    else:
        form = ProductForm(instance=product)

    return render(request, 'accounts/product_form.html', {
        'form': form,
        'action': 'Edit',
    })

@login_required
def product_delete_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    
    if profile.role != UserProfile.ROLE_VENDOR:
        messages.error(request, "Access denied.")
        return redirect('dashboard')

    # Fetch the product and ensure it belongs to the logged-in vendor
    product = get_object_or_404(Product, pk=pk, vendor=profile)

    if request.method == 'POST':
        product_name = product.name
        with transaction.atomic():
            product.delete()
        messages.success(request, f"'{product_name}' has been removed from your catalog.")
        return redirect('vendor_dashboard')

    return render(request, 'accounts/product_confirm_delete.html', {
        'product': product
    })

@login_required
@require_POST
def product_like_toggle_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    product = get_object_or_404(Product.objects.visible(), pk=pk)

    with transaction.atomic():
        existing = ProductLike.objects.filter(user=profile, product=product)
        if existing.exists():
            existing.delete()
            liked = False
        else:
            ProductLike.objects.create(user=profile, product=product)
            liked = True

        liked_count = ProductLike.objects.filter(
            user=profile,
            product__is_active=True,
            product__vendor__is_active_member=True,
        ).count()

    return JsonResponse({'liked': liked, 'count': liked_count})

ALLOWED_IMAGE_TYPES = {'image/jpeg', 'image/png', 'image/webp', 'image/gif'}
MAX_POST_IMAGES = 4
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB


@login_required
def community_feed_view(request):
    profile = _get_or_create_user_profile(request.user)
    barangays = Location.objects.all()
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        uploaded_images = request.FILES.getlist('images')
        errors = []

        if not content and not uploaded_images:
            errors.append('Post content cannot be empty.')
        if len(content) > 1000:
            errors.append('Post content cannot exceed 1,000 characters.')
        if len(uploaded_images) > MAX_POST_IMAGES:
            errors.append(f'You can attach at most {MAX_POST_IMAGES} images.')

        for img in uploaded_images:
            if getattr(img, 'content_type', '') not in ALLOWED_IMAGE_TYPES:
                errors.append(f'"{img.name}" is not a supported image type.')
            if img.size > MAX_IMAGE_BYTES:
                errors.append(f'"{img.name}" exceeds the 5 MB size limit.')

        # Optional barangay (defaults to author's barangay)
        brgy_id = request.POST.get('barangay', '').strip()
        post_barangay = profile.location
        if brgy_id.isdecimal():
            found_brgy = Location.objects.filter(pk=int(brgy_id)).first()
            if found_brgy:
                post_barangay = found_brgy

        # Optional category
        valid_categories = {code for code, _ in Product.CATEGORY_CHOICES}
        category = request.POST.get('category', '').strip() or None
        if category and category not in valid_categories:
            errors.append('Invalid category selected.')

        # Optional price (> 0)
        raw_price = request.POST.get('price', '').strip()
        price = None
        if raw_price:
            try:
                price = Decimal(raw_price)
                if price <= 0:
                    errors.append('Price must be greater than ₱0.00.')
            except (InvalidOperation, ValueError):
                errors.append('Enter a valid price.')

        # Optional approximate pin (rounded to 3 decimals ~110 m)
        raw_lat = request.POST.get('lat', '').strip()
        raw_lng = request.POST.get('lng', '').strip()
        lat = lng = None
        if raw_lat and raw_lng:
            try:
                f_lat, f_lng = float(raw_lat), float(raw_lng)
                if not (math.isfinite(f_lat) and math.isfinite(f_lng)):
                    raise ValueError()
                if haversine_km(f_lat, f_lng, *CEBU_CITY_CENTER) > MAX_CEBU_DISTANCE_KM:
                    errors.append('Pinned location must be within Cebu.')
                else:
                    lat = Decimal(f'{round(f_lat, 3):.3f}')
                    lng = Decimal(f'{round(f_lng, 3):.3f}')
            except ValueError:
                errors.append('Invalid pinned coordinates.')

        # Optional attached active product (vendors only)
        raw_product = request.POST.get('product', '').strip()
        attached_product = None
        if profile.role == UserProfile.ROLE_VENDOR and raw_product.isdecimal():
            attached_product = Product.objects.filter(
                pk=int(raw_product),
                vendor=profile,
                is_active=True,
            ).first()

        if errors:
            if is_ajax:
                return JsonResponse({'ok': False, 'errors': errors}, status=400)
            form = CommunityPostForm(request.POST)
            form.is_valid()
            if 'content' not in form.errors:
                form.add_error('content', errors[0])
            messages.error(request, errors[0])
        else:
            with transaction.atomic():
                post = CommunityPost.objects.create(
                    author=profile,
                    barangay=post_barangay,
                    product=attached_product,
                    content=content,
                    category=category,
                    price=price,
                    latitude=lat,
                    longitude=lng,
                )
                for img in uploaded_images:
                    CommunityPostImage.objects.create(post=post, image=img)
            if is_ajax:
                return JsonResponse({'ok': True, 'post_id': post.pk})
            messages.success(request, 'Your post has been published to the Community Feed!')
            return redirect('community:feed')
    else:
        form = CommunityPostForm()

    # Read GET filters (also supports legacy ?filter=my_barangay|vendors for existing tests)
    raw_show = request.GET.get('show') or request.GET.get('filter') or 'all'
    show_map = {'my_barangay': 'mine', 'vendors': 'ven', 'consumers': 'con'}
    active_show = show_map.get(raw_show, raw_show)
    if active_show not in ('all', 'mine', 'ven', 'con', 'my_posts'):
        active_show = 'all'

    location_param = request.GET.get('location', '').strip()
    category_param = request.GET.get('category', '').strip()
    max_price_param = request.GET.get('max_price', '').strip()
    date_param = request.GET.get('date', '').strip()
    selected_location = None

    user_boost_subquery = CommunityPostBoost.objects.filter(
        post=OuterRef('pk'),
        user=profile,
    )
    posts = (
    CommunityPost.objects.select_related(
        'author', 'author__location', 'author__user', 'barangay', 'product', 'product__vendor'
    )
    .prefetch_related('images')
    .annotate(
        boost_count=Count('boosts', distinct=True),
        user_boosted=Exists(user_boost_subquery),
        unseen_boost_count=Count(
            'boosts',
            filter=Q(boosts__is_seen=False) & ~Q(boosts__user=profile),
            distinct=True,
        ),
    )
    .order_by('-boost_count', '-created_at', '-pk')
    )

    if active_show == 'mine':
        posts = posts.filter(
            Q(barangay=profile.location) | Q(barangay__isnull=True, author__location=profile.location)
        )
    elif active_show == 'ven':
        posts = posts.filter(author__role=UserProfile.ROLE_VENDOR)
    elif active_show == 'con':
        posts = posts.filter(author__role=UserProfile.ROLE_CONSUMER)
    elif active_show == 'my_posts':
        posts = posts.filter(author=profile)

    if location_param and location_param != 'all' and location_param.isdecimal():
        loc = Location.objects.filter(pk=int(location_param)).first()
        if loc:
            selected_location = loc
            posts = posts.filter(Q(barangay=loc) | Q(barangay__isnull=True, author__location=loc))

    if category_param:
        posts = posts.filter(category=category_param)

    if max_price_param:
        try:
            max_price_val = Decimal(max_price_param)
            if max_price_val > 0:
                posts = posts.filter(price__isnull=False, price__lte=max_price_val)
        except (InvalidOperation, ValueError):
            pass

    if date_param == 'today':
        posts = posts.filter(created_at__date=timezone.localdate())
    elif date_param == 'week':
        posts = posts.filter(created_at__gte=timezone.now() - timedelta(days=7))
    elif date_param == 'month':
        posts = posts.filter(created_at__gte=timezone.now() - timedelta(days=30))

    # Build preserved query string for Show links (keeps all other filter params)
    filter_params = request.GET.copy()
    filter_params.pop('show', None)
    filter_params.pop('filter', None)
    filter_qs = filter_params.urlencode()

    posts = list(posts)
    if active_show == 'my_posts':
        CommunityPostBoost.objects.filter(
            post__author=profile,
            is_seen=False,
    ).exclude(user=profile).update(is_seen=True)

    return render(request, 'community/feed.html', {
        'profile': profile,
        'barangays': barangays,
        'categories': Product.CATEGORY_CHOICES,
        'selected_location': selected_location,
        'active_show': active_show,
        'category_param': category_param,
        'max_price_param': max_price_param,
        'date_param': date_param,
        'filter_qs': filter_qs,
        'today_display': timezone.localdate().strftime('%b %d, %Y'),
        'form': form,
        'posts': posts,
        'vendor_active_products': (
            Product.objects.filter(vendor=profile, is_active=True)
            if profile.role == UserProfile.ROLE_VENDOR
            else []
        ),
    })


@login_required
@require_POST
def community_post_boost_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    post = get_object_or_404(CommunityPost, pk=pk)

    if post.author_id == profile.pk:
        return JsonResponse({'error': 'You cannot boost your own post.'}, status=400)

    with transaction.atomic():
        existing = CommunityPostBoost.objects.filter(user=profile, post=post)
        if existing.exists():
            existing.delete()
            boosted = False
        else:
            CommunityPostBoost.objects.create(user=profile, post=post, is_seen=False)
            boosted = True
        count = CommunityPostBoost.objects.filter(post=post).count()

    return JsonResponse({'boosted': boosted, 'count': count})


@login_required
@require_POST
def community_post_seen_view(request, pk):
    """Marks unseen boosts on the author's own post as seen and returns remaining total."""
    profile = _get_or_create_user_profile(request.user)
    post = get_object_or_404(CommunityPost, pk=pk, author=profile)

    CommunityPostBoost.objects.filter(
        post=post,
        is_seen=False,
    ).exclude(user=profile).update(is_seen=True)

    remaining = (
        CommunityPostBoost.objects.filter(post__author=profile, is_seen=False)
        .exclude(user=profile)
        .count()
    )
    return JsonResponse({'ok': True, 'total': remaining})

@login_required
def community_post_update_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    post = get_object_or_404(CommunityPost, pk=pk)
    if post.author_id != profile.pk:
        if is_ajax:
            return JsonResponse({'ok': False, 'error': 'You can only edit your own posts.'}, status=403)
        from django.http import Http404
        raise Http404("Post not found")

    if request.method == 'POST' and is_ajax:
        content = request.POST.get('content', '').strip()
        uploaded_images = request.FILES.getlist('images')
        remove_ids = [
            int(i) for i in request.POST.getlist('remove_image_ids') if str(i).isdecimal()
        ]

        remaining_existing = post.images.exclude(pk__in=remove_ids).count()
        total_images = remaining_existing + len(uploaded_images)
        errors = []

        if not content and total_images == 0:
            errors.append('Post must have text or at least one photo.')
        if len(content) > 1000:
            errors.append('Post content cannot exceed 1,000 characters.')
        if total_images > MAX_POST_IMAGES:
            errors.append(f'You can attach at most {MAX_POST_IMAGES} images.')

        for img in uploaded_images:
            if getattr(img, 'content_type', '') not in ALLOWED_IMAGE_TYPES:
                errors.append(f'"{img.name}" is not a supported image type.')
            if img.size > MAX_IMAGE_BYTES:
                errors.append(f'"{img.name}" exceeds the 5 MB size limit.')

        brgy_id = request.POST.get('barangay', '').strip()
        post_barangay = post.barangay or profile.location
        if brgy_id.isdecimal():
            found_brgy = Location.objects.filter(pk=int(brgy_id)).first()
            if found_brgy:
                post_barangay = found_brgy

        valid_categories = {code for code, _ in Product.CATEGORY_CHOICES}
        category = request.POST.get('category', '').strip() or None
        if category and category not in valid_categories:
            errors.append('Invalid category selected.')

        raw_price = request.POST.get('price', '').strip()
        price = None
        if raw_price:
            try:
                price = Decimal(raw_price)
                if price < 0:
                    errors.append('Price cannot be negative.')
            except (InvalidOperation, ValueError):
                errors.append('Enter a valid price.')

        is_active = request.POST.get('is_active', '').lower() in ('1', 'true', 'on')

        raw_lat = request.POST.get('lat', '').strip()
        raw_lng = request.POST.get('lng', '').strip()
        lat = lng = None
        if raw_lat and raw_lng:
            try:
                f_lat, f_lng = float(raw_lat), float(raw_lng)
                if not (math.isfinite(f_lat) and math.isfinite(f_lng)):
                    raise ValueError()
                if haversine_km(f_lat, f_lng, *CEBU_CITY_CENTER) > MAX_CEBU_DISTANCE_KM:
                    errors.append('Pinned location must be within Cebu.')
                else:
                    lat = Decimal(f'{round(f_lat, 3):.3f}')
                    lng = Decimal(f'{round(f_lng, 3):.3f}')
            except ValueError:
                errors.append('Invalid pinned coordinates.')

        if errors:
            return JsonResponse({'ok': False, 'errors': errors}, status=400)

        with transaction.atomic():
            post.content = content
            post.barangay = post_barangay
            post.category = category
            post.price = price
            post.is_active = is_active
            post.latitude = lat
            post.longitude = lng
            post.save()
            if remove_ids:
                post.images.filter(pk__in=remove_ids).delete()
            for img in uploaded_images:
                CommunityPostImage.objects.create(post=post, image=img)

        # Re-fetch annotated post so _post_card.html renders exact boost & unseen counts
        refreshed = (
            CommunityPost.objects.select_related(
        'author', 'author__location', 'author__user', 'barangay', 'product', 'product__vendor'
    )
            .prefetch_related('images')
            .annotate(
                boost_count=Count('boosts', distinct=True),
                user_boosted=Exists(CommunityPostBoost.objects.filter(post=OuterRef('pk'), user=profile)),
                unseen_boost_count=Count(
                    'boosts',
                    filter=Q(boosts__is_seen=False) & ~Q(boosts__user=profile),
                    distinct=True,
                ),
            )
            .get(pk=post.pk)
        )
        card_html = render_to_string(
            'community/_post_card.html',
            {'post': refreshed, 'profile': profile},
            request=request,
        )
        return JsonResponse({
            'ok': True,
            'post_id': refreshed.pk,
            'is_active': refreshed.is_active,
            'card_html': card_html,
        })

    # Fallback non-AJAX POST/GET (keeps existing tests working)
    if request.method == 'POST':
        form = CommunityPostForm(request.POST, instance=post)
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, "Your post has been updated.")
            return redirect('community:feed')
    else:
        form = CommunityPostForm(instance=post)

    return render(request, 'community/post_form.html', {'profile': profile, 'form': form, 'post': post})


@login_required
def community_post_delete_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    post = get_object_or_404(CommunityPost, pk=pk)
    if post.author_id != profile.pk:
        if is_ajax:
            return JsonResponse({'ok': False, 'error': 'You can only delete your own posts.'}, status=403)
        from django.http import Http404
        raise Http404("Post not found")

    if request.method == 'POST':
        with transaction.atomic():
            post.delete()
        if is_ajax:
            remaining = (
                CommunityPostBoost.objects.filter(post__author=profile, is_seen=False)
                .exclude(user=profile)
                .count()
            )
            return JsonResponse({'ok': True, 'post_id': pk, 'total': remaining})
        messages.success(request, "Your post has been deleted.")
        return redirect('community:feed')

    return render(request, 'community/post_confirm_delete.html', {'profile': profile, 'post': post})

@login_required
def chat_inbox_view(request, partner_id=None):
    profile = _get_or_create_user_profile(request.user)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    # FAST PATH FOR POST (saves message immediately without running inbox list queries!)
    if request.method == 'POST':
        if partner_id is None:
            if is_ajax:
                return JsonResponse({'ok': False, 'error': 'Please select a recipient.'}, status=400)
            messages.error(request, "Please select a recipient before sending a message.")
            return redirect('chat:inbox')
        if partner_id == profile.pk:
            if is_ajax:
                return JsonResponse({'ok': False, 'error': 'You cannot message yourself (BR-07).'}, status=400)
            messages.error(request, "You cannot send a direct message to yourself (BR-07).")
            return redirect('chat:inbox')

        active_partner = get_object_or_404(UserProfile.objects.select_related('location'), pk=partner_id)
        attached_product = None
        raw_pid = request.POST.get('product_id', '').strip()
        if raw_pid.isdecimal():
            attached_product = Product.objects.filter(
                pk=int(raw_pid),
                vendor__in=[active_partner, profile],
            ).first()

        form = MessageForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                new_msg = form.save(commit=False)
                new_msg.sender = profile
                new_msg.receiver = active_partner
                new_msg.product = attached_product
                new_msg.save()
            if is_ajax:
                return JsonResponse({
                    'ok': True,
                    'body': new_msg.body,
                    'sender_role': profile.role,
                    'sent_at': timezone.localtime(new_msg.sent_at).strftime('%b %d, %I:%M %p').lstrip('0'),
                    'product': {
                        'name': attached_product.name,
                        'price': f'{attached_product.price:.2f}',
                        'image_url': attached_product.image.url if attached_product.image else '',
                    } if attached_product else None,
                })
            return redirect('chat:thread', partner_id=active_partner.pk)

        if is_ajax:
            err = form.errors.get('body', ['Message cannot be empty.'])[0]
            return JsonResponse({'ok': False, 'error': err}, status=400)
        messages.error(request, "Please fix the error below before sending.")
    else:
        form = MessageForm()

    # 1. Build the user's conversation sidebar (most recent message per partner, 1 query)
    all_user_messages = (
        Message.objects.filter(Q(sender=profile) | Q(receiver=profile))
        .select_related('sender', 'sender__location', 'receiver', 'receiver__location')
        .order_by('-sent_at', '-message_id')
    )

    conversations = []
    seen_partner_ids = set()
    for msg in all_user_messages:
        other = msg.receiver if msg.sender_id == profile.pk else msg.sender
        if other.pk not in seen_partner_ids:
            seen_partner_ids.add(other.pk)
            conversations.append({
                'partner': other,
                'preview': msg.body,
                'last_sent_at': msg.sent_at,
            })

    # 2. Resolve the active conversation partner
    active_partner = None
    if partner_id is not None:
        # BR-07: Prevent self-messaging
        if partner_id == profile.pk:
            messages.error(request, "You cannot send a direct message to yourself (BR-07).")
            return redirect('chat:inbox')
        # PD3 Hardening: invalid partner IDs return 404 instead of crashing
        active_partner = get_object_or_404(
            UserProfile.objects.select_related('location'),
            pk=partner_id,
        )
    elif conversations and request.GET.get('list') != '1':
        active_partner = conversations[0]['partner']

    # If starting a brand-new conversation (e.g., clicked "Message Vendor"), show them at the top
    if active_partner and active_partner.pk not in seen_partner_ids:
        conversations.insert(0, {
            'partner': active_partner,
            'preview': 'Start a conversation...',
            'last_sent_at': None,
        })

    # Mark incoming messages from the opened conversation as read
    if active_partner is not None:
        Message.objects.filter(
            sender=active_partner,
            receiver=profile,
            is_read=False,
        ).update(is_read=True)
            # Count remaining unread incoming messages per sender (1 grouped query)
    unread_rows = (
        Message.objects.filter(receiver=profile, is_read=False)
        .values('sender_id')
        .annotate(total=Count('message_id'))
    )
    unread_by_sender = {row['sender_id']: row['total'] for row in unread_rows}
    for convo in conversations:
        count = unread_by_sender.get(convo['partner'].pk, 0)
        convo['unread'] = count
        convo['unread_text'] = '9+' if count > 9 else (str(count) if count > 0 else '')

    # <-- NEW (1 of 4): Read optional attached product from ?product= (GET) or product_id (POST)
    attached_product = None
    raw_product_id = (
        request.POST.get('product_id', '').strip()
        if request.method == 'POST'
        else request.GET.get('product', '').strip()
    )
    if active_partner is not None and raw_product_id.isdecimal():
        attached_product = (
            Product.objects.filter(
                pk=int(raw_product_id),
                vendor__in=[active_partner, profile],
            )
            .select_related('vendor', 'vendor__location')
            .first()
        )

    # 4. Load private message thread strictly between logged-in user and active_partner
    thread = []
    if active_partner is not None:
        thread = (
            Message.objects.filter(
                Q(sender=profile, receiver=active_partner)
                | Q(sender=active_partner, receiver=profile)
            )
            .select_related('sender', 'receiver', 'product')  # <-- UPDATED (3 of 4): Also fetch msg.product
            .order_by('sent_at', 'message_id')
        )

    # 5. Search users by full name, username, or barangay (always excluding self per BR-07)
    search_query = request.GET.get('q', '').strip()
    contacts_qs = (
        UserProfile.objects.exclude(pk=profile.pk)
        .select_related('location', 'user')
        .order_by('full_name')
    )
    if search_query:
        search_results = contacts_qs.filter(
            Q(full_name__icontains=search_query)
            | Q(user__username__icontains=search_query)
            | Q(location__barangay_name__icontains=search_query)
        )
    else:
        search_results = contacts_qs

    return render(request, 'chat/inbox.html', {
        'profile': profile,
        'conversations': conversations,
        'active_partner': active_partner,
        'thread': thread,
        'form': form,
        'search_query': search_query,
        'search_results': search_results,
        'attached_product': attached_product,  # <-- NEW (4 of 4): Send product to template for the preview card
    })

@login_required
@require_GET
def chat_unread_count_view(request):
    msg_count = (
        Message.objects.filter(receiver__user=request.user, is_read=False)
        .exclude(sender__user=request.user)
        .count()
    )
    boost_count = (
        CommunityPostBoost.objects.filter(post__author__user=request.user, is_seen=False)
        .exclude(user__user=request.user)
        .count()
    )
    return JsonResponse({'count': msg_count, 'boost_count': boost_count})

@login_required
@require_GET
def top_vendors_view(request):
    profile = _get_or_create_user_profile(request.user)
    barangays = Location.objects.all()

    barangay_param = request.GET.get('barangay', '').strip().lower()
    is_all_cebu = (barangay_param == 'all')
    selected_barangay = profile.location

    if is_all_cebu:
        vendors_qs = get_top_vendors_all(limit=50)
    else:
        if barangay_param.isdecimal():
            matched = Location.objects.filter(pk=int(barangay_param)).first()
            if matched:
                selected_barangay = matched
        vendors_qs = get_top_vendors(selected_barangay.pk)

    paginator = Paginator(vendors_qs, 9)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'vendors/top.html', {
        'profile': profile,
        'barangay': selected_barangay,
        'barangays': barangays,
        'is_all_cebu': is_all_cebu,
        'page_obj': page_obj,
    })


@login_required
@require_GET
def vendor_summary_view(request, pk):
    vendor = get_vendor_with_stats(pk)
    top_products = list(get_vendor_top_products(vendor, limit=5))
    return render(request, 'vendors/_summary.html', {
        'vendor': vendor,
        'top_products': top_products,
        'maps_url': build_google_maps_url(vendor.location),
    })

@login_required
@require_GET
def vendor_location_view(request, pk):
    vendor = get_vendor_with_stats(pk)
    lat = round(float(vendor.pinned_lat), 3) if vendor.pinned_lat is not None else None
    lng = round(float(vendor.pinned_lng), 3) if vendor.pinned_lng is not None else None

    response = JsonResponse({
        'id': vendor.pk,
        'name': vendor.full_name,
        'initial': initial(vendor.full_name),
        'color_class': vendor_pic_color_class(vendor.pk),
        'category': category_label(vendor.primary_category),
        'category_class': category_tag_class(vendor.primary_category),
        'barangay': vendor.location.barangay_name,
        'city': vendor.location.city,
        'photo': vendor.profile_photo.url if vendor.profile_photo else None,
        'lat': lat,
        'lng': lng,
        'profile_url': reverse('vendors:detail', args=[vendor.pk]),
    })
    response['Cache-Control'] = 'private, max-age=60'
    return response

@login_required
@require_GET
def vendor_detail_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    vendor = get_vendor_with_stats(pk)
    products = get_vendor_active_products(vendor)
    return render(request, 'vendors/detail.html', {
        'profile': profile,
        'vendor': vendor,
        'products': products,
        'maps_url': build_google_maps_url(vendor.location),
    })

def _no_store_json(payload, status=200):
    response = JsonResponse(payload, status=status)
    response['Cache-Control'] = 'no-store'
    return response


@login_required
@require_POST
def nearby_vendors_view(request):
    """
    One-time nearby vendors lookup (POST + CSRF required).
    Coordinates live only in memory for this request—never stored or logged.
    """
    profile = _get_or_create_user_profile(request.user)

    mode = request.POST.get('mode', '').strip().lower()
    if mode not in ('live', 'typed'):
        return _no_store_json({'error': 'Invalid location mode.'}, status=400)

    # Validate slider radius (integer 1..10 km, default 2)
    raw_radius = request.POST.get('radius_km', str(DEFAULT_RADIUS_KM)).strip()
    try:
        if '.' in raw_radius:
            raise ValueError('Non-integer radius')
        radius_km = int(raw_radius)
    except (TypeError, ValueError):
        return _no_store_json(
            {'error': f'Radius must be a whole number from {MIN_RADIUS_KM} to {MAX_RADIUS_KM} km.'},
            status=400,
        )
    if not (MIN_RADIUS_KM <= radius_km <= MAX_RADIUS_KM):
        return _no_store_json(
            {'error': f'Radius must be between {MIN_RADIUS_KM} and {MAX_RADIUS_KM} km.'},
            status=400,
        )

    if mode == 'live':
        try:
            lat = float(request.POST.get('lat', ''))
            lng = float(request.POST.get('lng', ''))
        except (TypeError, ValueError):
            return _no_store_json({'error': 'Invalid latitude or longitude.'}, status=400)

        if not (math.isfinite(lat) and math.isfinite(lng)):
            return _no_store_json({'error': 'Invalid latitude or longitude.'}, status=400)
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
            return _no_store_json({'error': 'Coordinates are out of range.'}, status=400)

        # Round to 3 decimals (~110 m) in memory; never persisted or logged
        center_lat = round(lat, 3)
        center_lng = round(lng, 3)

        if haversine_km(center_lat, center_lng, *CEBU_CITY_CENTER) > MAX_CEBU_DISTANCE_KM:
            return _no_store_json(
                {
                    'error': (
                        'Your live location appears to be outside Cebu. '
                        'You can type a Cebu City barangay instead.'
                    )
                },
                status=400,
            )
        center_label = 'Your location (approximate)'
    else:
        raw_barangay = request.POST.get('barangay', '').strip()
        if not raw_barangay:
            return _no_store_json({'error': 'Please choose a barangay from the list.'}, status=400)

        if raw_barangay.isdecimal():
            loc = get_object_or_404(Location, pk=int(raw_barangay))
        else:
            loc = get_object_or_404(Location, barangay_name__iexact=raw_barangay)

        if loc.latitude is None or loc.longitude is None:
            return _no_store_json(
                {'error': f'Map coordinates are not available for {loc.barangay_name} yet.'},
                status=400,
            )
        center_lat = float(loc.latitude)
        center_lng = float(loc.longitude)
        center_label = loc.barangay_name

    # Consumers see nearby vendors; Vendors see fellow vendors (excluding themselves)
    exclude_id = profile.pk if profile.role == UserProfile.ROLE_VENDOR else None
    matches = nearby_vendors(
        center_lat,
        center_lng,
        radius_km=radius_km,
        limit=20,
        exclude_vendor_id=exclude_id,
    )

    vendors_payload = []
    for item in matches:
        vendor = item['vendor']
        vendors_payload.append({
            'id': vendor.pk,
            'name': vendor.full_name,
            'category': category_label(vendor.primary_category),
            'category_class': category_tag_class(vendor.primary_category),
            'barangay': vendor.location.barangay_name,
            'distance_km': round(item['distance_km'], 1),
            'lat': item['lat'],
            'lng': item['lng'],
            'active_count': vendor.active_count,
            'profile_url': reverse('vendors:detail', args=[vendor.pk]),
        })

    return _no_store_json({
        'center': {'lat': center_lat, 'lng': center_lng, 'label': center_label},
        'radius_km': radius_km,
        'vendors': vendors_payload,
    })


@login_required
@require_POST
def vendor_pin_location_view(request):
    """
    Allows a VENDOR to optionally save or clear an approximate store area pin
    (rounded to 3 decimals ~110 m so exact addresses are never stored or shown).
    """
    profile = _get_or_create_user_profile(request.user)
    if profile.role != UserProfile.ROLE_VENDOR:
        return _no_store_json({'error': 'Only vendors can pin a store area.'}, status=403)

    if request.POST.get('action') == 'clear':
        with transaction.atomic():
            profile.pinned_lat = None
            profile.pinned_lng = None
            profile.save(update_fields=['pinned_lat', 'pinned_lng'])
        return _no_store_json({
            'ok': True,
            'pinned': False,
            'message': 'Store pin cleared. Your listing will use your barangay area.',
        })

    try:
        lat = float(request.POST.get('lat', ''))
        lng = float(request.POST.get('lng', ''))
    except (TypeError, ValueError):
        return _no_store_json({'error': 'Invalid pin coordinates.'}, status=400)

    if not (math.isfinite(lat) and math.isfinite(lng)):
        return _no_store_json({'error': 'Invalid pin coordinates.'}, status=400)
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return _no_store_json({'error': 'Coordinates are out of range.'}, status=400)
    if haversine_km(lat, lng, *CEBU_CITY_CENTER) > MAX_CEBU_DISTANCE_KM:
        return _no_store_json({'error': 'Please pin an area within Cebu.'}, status=400)

    # Round to 3 decimal places (~110 m) before saving so exact doorstep is never stored
    approx_lat = Decimal(f'{round(lat, 3):.6f}')
    approx_lng = Decimal(f'{round(lng, 3):.6f}')

    with transaction.atomic():
        profile.pinned_lat = approx_lat
        profile.pinned_lng = approx_lng
        profile.save(update_fields=['pinned_lat', 'pinned_lng'])

    return _no_store_json({
        'ok': True,
        'pinned': True,
        'lat': float(approx_lat),
        'lng': float(approx_lng),
        'message': 'Approximate store area saved (exact address is never shown).',
    })

@login_required
def product_detail_json_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    product = get_object_or_404(
        Product.objects.select_related('vendor', 'vendor__location').prefetch_related('extra_images'),
        pk=pk,
    )
    is_owner = product.vendor_id == profile.pk
    if not is_owner and not product.is_effectively_active:
        from django.http import Http404
        raise Http404("Product not found")

    photos = []
    if product.image:
        photos.append({'id': 'cover', 'url': product.image.url})
    for img in product.extra_images.all():
        photos.append({'id': img.pk, 'url': img.image.url})

    cat_classes = {
        'FOOD': 'kl-tag kl-tag--orange',
        'PRODUCE': 'kl-tag kl-tag--yellow',
        'GROCERY': 'kl-tag kl-tag--red',
        'SERVICES': 'kl-tag',
        'OTHER': 'kl-tag kl-tag--note',
    }
    user_liked = ProductLike.objects.filter(user=profile, product=product).exists()

    return JsonResponse({
        'id': product.pk,
        'name': product.name,
        'price': f'{product.price:.2f}',
        'category_code': product.category,
        'category_label': product.get_category_display(),
        'category_class': cat_classes.get(product.category, 'kl-tag'),
        'description': product.description or '',
        'is_active': product.is_active,
        'is_effectively_active': product.is_effectively_active,
        'posted_ago': f'{timesince(product.created_at).split(",")[0]} ago',
        'photos': photos,
        'user_liked': user_liked,
        'like_url': reverse('product_like_toggle', args=[product.pk]),
        'is_owner': is_owner,
        'edit_url': reverse('product_update', args=[product.pk]),
        'delete_url': reverse('product_delete', args=[product.pk]),
        'vendor': {
            'id': product.vendor.pk,
            'name': product.vendor.full_name,
            'initial': (product.vendor.full_name[:1] or 'K').upper(),
            'photo': product.vendor.profile_photo.url if product.vendor.profile_photo else '',
            'barangay': product.vendor.location.barangay_name,
            'city': product.vendor.location.city,
            'location_url': reverse('vendors:location', args=[product.vendor.pk]),
            'chat_url': f"{reverse('chat:thread', args=[product.vendor.pk])}?product={product.pk}",
        },
    })