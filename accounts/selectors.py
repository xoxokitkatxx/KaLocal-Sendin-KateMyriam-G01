from urllib.parse import quote_plus
from django.db.models import CharField, Count, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from .models import Product, UserProfile
from .geo import (
    DEFAULT_RADIUS_KM,
    MAX_RADIUS_KM,
    MIN_RADIUS_KM,
    haversine_km,
    vendor_point,
)


def _vendor_annotated_queryset():
    """Base queryset for VENDOR profiles with active listing count, total likes, and primary category."""
    top_category_subquery = (
        Product.objects.filter(vendor=OuterRef('pk'), is_active=True)
        .values('category')
        .annotate(cat_count=Count('product_id'))
        .order_by('-cat_count', 'category')
        .values('category')[:1]
    )

    return (
        UserProfile.objects.filter(role=UserProfile.ROLE_VENDOR, is_active_member=True)
        .select_related('location')
        .annotate(
            active_count=Count(
                'products',
                filter=Q(products__is_active=True),
                distinct=True,
            ),
            total_likes=Count('products__likes', distinct=True),
            primary_category=Subquery(
                top_category_subquery,
                output_field=CharField(),
            ),
        )
    )


def get_top_vendors(barangay_id):
    """Ranked vendors in a barangay: most active listings first, likes break ties, then name."""
    return (
        _vendor_annotated_queryset()
        .filter(location_id=barangay_id)
        .order_by('-active_count', '-total_likes', 'full_name')
    )

def get_top_vendors_all(limit=50):
    """Top vendors across all of Cebu City (capped at 50), ranked by active listings then likes."""
    return (
        _vendor_annotated_queryset()
        .order_by('-active_count', '-total_likes', 'full_name')[:limit]
    )

def get_vendor_with_stats(vendor_pk):
    """Fetch a single VENDOR profile with stats, or raise 404 for non-vendors / invalid IDs."""
    return get_object_or_404(_vendor_annotated_queryset(), pk=vendor_pk)


def get_vendor_top_products(vendor, limit=5):
    """Top active products for a vendor, ordered by likes descending then name."""
    return (
        Product.objects.filter(vendor=vendor, is_active=True)
        .annotate(like_count=Count('likes', distinct=True))
        .order_by('-like_count', 'name')[:limit]
    )


def get_vendor_active_products(vendor):
    """All active products for a vendor's public profile page, ordered by likes then name."""
    return (
        Product.objects.filter(vendor=vendor, is_active=True)
        .annotate(like_count=Count('likes', distinct=True))
        .order_by('-like_count', 'name')
    )


def build_google_maps_url(location):
    """Build a static Google Maps search URL for a barangay (no API key or live GPS per SDD)."""
    query = quote_plus(f"{location.barangay_name}, {location.city}")
    return f"https://www.google.com/maps/search/?api=1&query={query}"

def nearby_vendors(center_lat, center_lng, radius_km=DEFAULT_RADIUS_KM, limit=20, exclude_vendor_id=None):
    """
    Return nearby VENDOR profiles with at least one active product within radius_km (1..10).
    - Consumers only see vendors; vendors pass exclude_vendor_id=profile.pk so they only
      see fellow vendors around them (never themselves or consumers).
    - Excludes vendors whose barangay has NULL coordinates (unless they pinned a store area).
    - Sorts by ascending distance and caps results at `limit`.
    """
    if isinstance(radius_km, bool) or not isinstance(radius_km, int):
        raise ValueError(f"Radius must be an integer between {MIN_RADIUS_KM} and {MAX_RADIUS_KM} km.")
    if not (MIN_RADIUS_KM <= radius_km <= MAX_RADIUS_KM):
        raise ValueError(f"Radius must be between {MIN_RADIUS_KM} and {MAX_RADIUS_KM} km.")

    located_q = (
        Q(pinned_lat__isnull=False, pinned_lng__isnull=False)
        | Q(location__latitude__isnull=False, location__longitude__isnull=False)
    )

    qs = (
        _vendor_annotated_queryset()
        .filter(located_q, active_count__gt=0)
    )
    if exclude_vendor_id is not None:
        qs = qs.exclude(pk=exclude_vendor_id)

    matches = []
    for vendor in qs:
        pt = vendor_point(vendor, vendor.location)
        if pt is None:
            continue
        dist_km = haversine_km(center_lat, center_lng, pt[0], pt[1])
        if dist_km <= radius_km:
            matches.append({
                'vendor': vendor,
                'lat': pt[0],
                'lng': pt[1],
                'distance_km': dist_km,
            })

    matches.sort(key=lambda item: (item['distance_km'], item['vendor'].full_name.lower()))
    return matches[:limit]