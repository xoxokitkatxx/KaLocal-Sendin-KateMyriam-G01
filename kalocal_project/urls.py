from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from django.conf import settings
from django.conf.urls.static import static
from accounts import views as account_views

community_patterns = (
    [
        path('', account_views.community_feed_view, name='feed'),
        path('edit/<int:pk>/', account_views.community_post_update_view, name='post_update'),
        path('delete/<int:pk>/', account_views.community_post_delete_view, name='post_delete'),
        path('boost/<int:pk>/', account_views.community_post_boost_view, name='post_boost'),
        path('seen/<int:pk>/', account_views.community_post_seen_view, name='post_seen'),
    ],
    'community',
)

chat_patterns = (
    [
        path('', account_views.chat_inbox_view, name='inbox'),
        path('unread-count/', account_views.chat_unread_count_view, name='unread_count'),
        path('<int:partner_id>/', account_views.chat_inbox_view, name='thread'),
    ],
    'chat',
)

vendors_patterns = (
    [
        path('top/', account_views.top_vendors_view, name='top'),
        path('nearby/', account_views.nearby_vendors_view, name='nearby'),
        path('pin-location/', account_views.vendor_pin_location_view, name='pin_location'),
        path('<int:pk>/summary/', account_views.vendor_summary_view, name='summary'),
        path('<int:pk>/location/', account_views.vendor_location_view, name='location'),
        path('<int:pk>/', account_views.vendor_detail_view, name='detail'),
    ],
    'vendors',
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('community/', include(community_patterns)),
    path('chat/', include(chat_patterns)),
    path('vendors/', include(vendors_patterns)),
    path('', RedirectView.as_view(pattern_name='dashboard', permanent=False)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)