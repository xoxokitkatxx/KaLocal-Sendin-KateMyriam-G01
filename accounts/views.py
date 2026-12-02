from datetime import timedelta
from django.utils import timezone
from django.db.models import Q

@login_required
def dashboard_view(request):
    profile = _get_or_create_user_profile(request.user)
    barangays = Location.objects.all()

    if profile.role == UserProfile.ROLE_VENDOR:
        products = Product.objects.filter(vendor=profile).select_related('vendor', 'vendor__location')
        active_count = products.filter(is_active=True).count()
        if request.GET.get('active_only') == '1':
            products = products.filter(is_active=True)
        q = request.GET.get('q', '').strip()
        if q:
            products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
        category = request.GET.get('category', '').strip()
        if category:
            products = products.filter(category=category)
        return render(request, 'dashboards/vendor_home.html', {
            'profile': profile,
            'barangays': barangays,
            'selected_location': profile.location,
            'products': products,
            'active_products_count': active_count,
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

    q = request.GET.get('q', '').strip()
    if q:
        products = products.filter(
            Q(name__icontains=q) | Q(description__icontains=q) | Q(vendor__full_name__icontains=q)
        )
    category = request.GET.get('category', '').strip()
    if category:
        products = products.filter(category=category)
    min_price = request.GET.get('min_price', '').strip()
    if min_price:
        try:
            products = products.filter(price__gte=min_price)
        except ValueError:
            pass
    max_price = request.GET.get('max_price', '').strip()
    if max_price:
        try:
            products = products.filter(price__lte=max_price)
        except ValueError:
            pass
    freshness = request.GET.get('freshness', '').strip()
    if freshness == 'today':
        products = products.filter(created_at__date=timezone.localdate())
    elif freshness == '3days':
        products = products.filter(created_at__gte=timezone.now() - timedelta(days=3))

    return render(request, 'dashboards/consumer_home.html', {
        'profile': profile,
        'barangays': barangays,
        'selected_location': selected_location,
        'products': products,
    })