from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import UserProfile, Location, Product, CommunityPost, Message
from .forms import (KaLocalRegistrationForm, UserProfileUpdateForm, ProductForm, CommunityPostForm, MessageForm, )
from django.db import transaction
from django.db.models import Q, Count
from django.views.decorators.http import require_GET, require_POST
from django.http import JsonResponse
from django.db.models import Q
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.views.decorators.http import require_GET, require_POST
from .selectors import (
    build_google_maps_url,
    get_top_vendors,
    get_vendor_active_products,
    get_vendor_top_products,
    get_vendor_with_stats,
)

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

    if request.method == 'POST':
        form = CommunityPostForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                post = form.save(commit=False)
                post.author = profile  # Enforced server-side (never trust client input)
                post.save()
            messages.success(request, "Your post has been published to the Community Feed!")
            return redirect('community:feed')
        messages.error(request, "Please fix the error below before posting.")
    else:
        form = CommunityPostForm()

    active_filter = request.GET.get('filter', 'all')
    location_param = request.GET.get('location', '')
    selected_location = None

    posts = CommunityPost.objects.select_related(
        'author', 'author__location', 'author__user'
    )

    if active_filter == 'my_barangay':
        selected_location = profile.location
        posts = posts.filter(author__location=profile.location)
    elif active_filter == 'vendors':
        posts = posts.filter(author__role=UserProfile.ROLE_VENDOR)

    if location_param and location_param != 'all' and location_param.isdecimal():
        loc = Location.objects.filter(pk=location_param).first()
        if loc:
            selected_location = loc
            posts = posts.filter(author__location=loc)

    return render(request, 'community/feed.html', {
        'profile': profile,
        'barangays': barangays,
        'selected_location': selected_location,
        'active_filter': active_filter,
        'form': form,
        'posts': posts,
    })


@login_required
def community_post_update_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    # Ownership check: only the author can edit their own post
    post = get_object_or_404(CommunityPost, pk=pk, author=profile)

    if request.method == 'POST':
        form = CommunityPostForm(request.POST, instance=post)
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, "Your post has been updated.")
            return redirect('community:feed')
    else:
        form = CommunityPostForm(instance=post)

    return render(request, 'community/post_form.html', {
        'profile': profile,
        'form': form,
        'post': post,
    })


@login_required
def community_post_delete_view(request, pk):
    profile = _get_or_create_user_profile(request.user)
    # Ownership check: only the author can delete their own post
    post = get_object_or_404(CommunityPost, pk=pk, author=profile)

    if request.method == 'POST':
        with transaction.atomic():
            post.delete()
        messages.success(request, "Your post has been deleted.")
        return redirect('community:feed')

    return render(request, 'community/post_confirm_delete.html', {
        'profile': profile,
        'post': post,
    })
@login_required
def chat_inbox_view(request, partner_id=None):
    profile = _get_or_create_user_profile(request.user)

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
    elif conversations:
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

    # 3. Handle sending a new message (POST only + PRG redirect)
    if request.method == 'POST':
        if active_partner is None:
            messages.error(request, "Please select a recipient before sending a message.")
            return redirect('chat:inbox')

        form = MessageForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                new_msg = form.save(commit=False)
                new_msg.sender = profile          # BR-06: server-side sender binding
                new_msg.receiver = active_partner  # BR-06: validated recipient
                new_msg.save()
            return redirect('chat:thread', partner_id=active_partner.pk)
        messages.error(request, "Please fix the error below before sending.")
    else:
        form = MessageForm()

    # 4. Load private message thread strictly between logged-in user and active_partner
    thread = []
    if active_partner is not None:
        thread = (
            Message.objects.filter(
                Q(sender=profile, receiver=active_partner)
                | Q(sender=active_partner, receiver=profile)
            )
            .select_related('sender', 'receiver')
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
    })

@login_required
@require_GET
def chat_unread_count_view(request):
    count = (
        Message.objects.filter(receiver__user=request.user, is_read=False)
        .exclude(sender__user=request.user)
        .count()
    )
    return JsonResponse({'count': count})

@login_required
def top_vendors_view(request):
    profile = _get_or_create_user_profile(request.user)
    barangays = Location.objects.all()

    selected_barangay = profile.location
    barangay_param = request.GET.get('barangay', '').strip()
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