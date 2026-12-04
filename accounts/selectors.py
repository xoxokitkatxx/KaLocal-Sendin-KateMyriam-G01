from urllib.parse import quote_plus
from django.db.models import CharField, Count, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from .models import Product, UserProfile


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
        UserProfile.objects.filter(role=UserProfile.ROLE_VENDOR)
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