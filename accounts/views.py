from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import UserProfile, Location, Product
from .forms import KaLocalRegistrationForm, UserProfileUpdateForm, ProductForm
from django.db import transaction
from django.db.models import Q
from django.views.decorators.http import require_POST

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
        active_count = all_vendor_products.filter(is_active=True).count()
        is_active_only_filter = request.GET.get('active_only') == '1'

        products = all_vendor_products
        if is_active_only_filter:
            products = products.filter(is_active=True)
        if q:
            products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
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

        has_filters = bool(q or category or min_price or max_price or freshness or is_active_only_filter)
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

    products = Product.objects.filter(is_active=True).select_related('vendor', 'vendor__location')
    if selected_location is not None:
        products = products.filter(vendor__location=selected_location)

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

    has_filters = bool(q or category or min_price or max_price or freshness or location_param)
    return render(request, 'dashboards/consumer_home.html', {
        'profile': profile,
        'barangays': barangays,
        'selected_location': selected_location,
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

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('admin:index')
        return redirect('dashboard')

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            if user.is_superuser:
                return redirect('admin:index')
            return redirect('dashboard')
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()

    for field in form.fields.values():
        field.widget.attrs['class'] = 'kl-input'

    return render(request, 'accounts/login.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('login')


@login_required
def profile_view(request):
    profile = _get_or_create_user_profile(request.user)

    if request.method == 'POST':
        form = UserProfileUpdateForm(
            request.POST,
            instance=profile,
            user_instance=request.user
        )
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated successfully!")
            return redirect('profile')
    else:
        form = UserProfileUpdateForm(
            instance=profile,
            user_instance=request.user
        )

    return render(request, 'accounts/profile.html', {
        'profile': profile,
        'form': form,
    })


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
    
    # Security: Restrict to VENDOR role only
    if profile.role != UserProfile.ROLE_VENDOR:
        messages.error(request, "Access denied. Only vendors can manage products.")
        return redirect('dashboard')

    if request.method == 'POST':
        # request.FILES is required for image uploads
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                product = form.save(commit=False)
                product.vendor = profile  # Link product to the logged-in vendor
                product.save()
            messages.success(request, f"'{product.name}' was successfully added to your catalog!")
            return redirect('vendor_dashboard')
    else:
        form = ProductForm()

    return render(request, 'accounts/product_form.html', {
        'form': form,
        'action': 'Add New'
    })

@login_required
def product_update_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    
    if profile.role != UserProfile.ROLE_VENDOR:
        messages.error(request, "Access denied. Only vendors can manage products.")
        return redirect('dashboard')

    # Fetch the product and ensure it belongs to the logged-in vendor
    product = get_object_or_404(Product, pk=pk, vendor=profile)

    if request.method == 'POST':
        # Pass 'instance=product' to update the existing record instead of creating a new one
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, f"'{product.name}' was successfully updated!")
            return redirect('vendor_dashboard')
    else:
        # Pre-fill the form with the product's current data
        form = ProductForm(instance=product)

    return render(request, 'accounts/product_form.html', {
        'form': form,
        'action': 'Edit'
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
def community_feed_view(request):
    profile = _get_or_create_user_profile(request.user)
    barangays = Location.objects.all()
    sample_posts = [
        {
            'author': 'Nanay Maria', 'role': 'VENDOR', 'barangay': profile.location.barangay_name,
            'time_ago': '2 hours ago',
            'content': 'Fresh batch of ngohiong ready by 3 pm today. Message me to reserve yours!',
        },
        {
            'author': profile.full_name, 'role': profile.role, 'barangay': profile.location.barangay_name,
            'time_ago': '5 hours ago',
            'content': 'Looking for someone who sells fresh buko juice nearby. Any recommendations?',
        },
        {
            'author': 'Kuya Ben', 'role': 'VENDOR', 'barangay': profile.location.barangay_name,
            'time_ago': 'Yesterday',
            'content': 'Busay mangoes are in season. ₱130 per kg until Friday, free delivery inside the barangay.',
        },
    ]
    return render(request, 'community/feed.html', {
        'profile': profile,
        'barangays': barangays,
        'sample_posts': sample_posts,
        'is_sample': True,
    })


@login_required
def chat_inbox_view(request):
    profile = _get_or_create_user_profile(request.user)
    conversations = [
        {'id': 1, 'name': "Nanay Maria's Lutong Bahay", 'role': 'Vendor', 'barangay': profile.location.barangay_name, 'preview': 'Reserved po, thank you!', 'active': True},
        {'id': 2, 'name': "Kuya Ben's Talipapa Stall", 'role': 'Vendor', 'barangay': profile.location.barangay_name, 'preview': 'Mangoes available', 'active': False},
        {'id': 3, 'name': 'J&K Neighborhood Mini Mart', 'role': 'Vendor', 'barangay': profile.location.barangay_name, 'preview': 'Gallon refill ₱35', 'active': False},
    ]
    thread = [
        {'mine': True, 'text': 'Good day! Is the ngohiong still available today?'},
        {'mine': False, 'text': 'Yes po! Ready by 3 pm. How many would you like?'},
        {'mine': True, 'text': 'Please reserve 6 pieces.'},
    ]
    return render(request, 'chat/inbox.html', {
        'profile': profile,
        'conversations': conversations,
        'thread': thread,
    })


@login_required
def top_vendors_view(request):
    profile = _get_or_create_user_profile(request.user)
    rankings = [
        {'rank': 1, 'name': "Nanay Maria's Lutong Bahay", 'category': 'Local Food', 'barangay': profile.location.barangay_name, 'count': 14, 'pct': 90, 'bg': 'var(--yellow)', 'fg': 'var(--navy)'},
        {'rank': 2, 'name': "Kuya Ben's Talipapa Stall", 'category': 'Fresh Produce', 'barangay': profile.location.barangay_name, 'count': 11, 'pct': 70, 'bg': 'var(--blue)', 'fg': '#fff'},
        {'rank': 3, 'name': 'J&K Neighborhood Mini Mart', 'category': 'Sari-Sari Essentials', 'barangay': profile.location.barangay_name, 'count': 9, 'pct': 58, 'bg': 'var(--red)', 'fg': '#fff'},
        {'rank': 4, 'name': 'Tindahan ni Aling Rosa', 'category': 'Sari-Sari', 'barangay': profile.location.barangay_name, 'count': 6, 'pct': 38, 'bg': 'var(--orange)', 'fg': 'var(--navy)'},
        {'rank': 5, 'name': 'Lahug Handmade Crafts', 'category': 'Crafts', 'barangay': profile.location.barangay_name, 'count': 4, 'pct': 26, 'bg': 'var(--navy)', 'fg': '#fff'},
    ]
    return render(request, 'vendors/top.html', {
        'profile': profile,
        'rankings': rankings,
    })