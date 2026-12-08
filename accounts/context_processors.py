from django.urls import reverse
from .models import CommunityPostBoost, Message, UserProfile


def navigation_and_unread(request):
    raw_theme = request.COOKIES.get('kl_theme', '')
    kl_theme = raw_theme if raw_theme in ('light', 'dark') else ''

    if not request.user.is_authenticated:
        return {
            'kl_theme': kl_theme,
            'nav_items': [],
            'active_nav': '',
            'unread_count': 0,
            'unread_badge_text': '',
            'unseen_boost_count': 0,
            'unseen_boost_badge_text': '',
        }
    
    # Determine home dashboard URL based on user role
    try:
        role = request.user.profile.role
    except UserProfile.DoesNotExist:
        role = UserProfile.ROLE_CONSUMER
    home_url = reverse('vendor_dashboard' if role == UserProfile.ROLE_VENDOR else 'consumer_dashboard')

    nav_items = [
        {'key': 'home', 'url': home_url, 'label': 'Home', 'icon': 'home'},
        {'key': 'community', 'url': reverse('community:feed'), 'label': 'Community Feed', 'icon': 'community'},
        {'key': 'chat', 'url': reverse('chat:inbox'), 'label': 'Chatbox', 'icon': 'chat'},
        {'key': 'vendors', 'url': reverse('vendors:top'), 'label': 'Top Vendors', 'icon': 'vendors'},
    ]

    # Server-side active nav detection (never decided in JS)
    match = getattr(request, 'resolver_match', None)
    view_name = match.view_name if match else ''
    url_name = match.url_name if match else ''

    active_nav = ''
    if url_name in ('dashboard', 'vendor_dashboard', 'consumer_dashboard', 'home'):
        active_nav = 'home'
    elif view_name.startswith('community:'):
        active_nav = 'community'
    elif view_name.startswith('chat:'):
        active_nav = 'chat'
    elif view_name.startswith('vendors:'):
        active_nav = 'vendors'

    # One efficient COUNT query for unread incoming messages
    unread_count = (
        Message.objects.filter(receiver__user=request.user, is_read=False)
        .exclude(sender__user=request.user)
        .count()
    )
    unread_badge_text = (
        '9+' if unread_count > 9 else (str(unread_count) if unread_count > 0 else '')
    )

    unseen_boost_count = (
        CommunityPostBoost.objects.filter(post__author__user=request.user, is_seen=False)
        .exclude(user__user=request.user)
        .count()
    )
    unseen_boost_badge_text = (
        '9+' if unseen_boost_count > 9 else (str(unseen_boost_count) if unseen_boost_count > 0 else '')
    )

    return {
        'kl_theme': kl_theme,
        'nav_items': nav_items,
        'active_nav': active_nav,
        'unread_count': unread_count,
        'unread_badge_text': unread_badge_text,
        'unseen_boost_count': unseen_boost_count,
        'unseen_boost_badge_text': unseen_boost_badge_text,
    }