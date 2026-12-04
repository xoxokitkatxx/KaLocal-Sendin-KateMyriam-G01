from django.conf import settings


class NoCacheAuthenticatedMiddleware:
    """Prevent browsers from caching authenticated pages (including bfcache)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        was_authenticated = bool(
            getattr(request, 'user', None) and request.user.is_authenticated
        )
        response = self.get_response(request)
        is_authenticated = bool(
            getattr(request, 'user', None) and request.user.is_authenticated
        )

        # Skip static and media assets so images/CSS can still be cached normally
        static_url = getattr(settings, 'STATIC_URL', None) or ''
        media_url = getattr(settings, 'MEDIA_URL', None) or ''
        is_asset = (
            (static_url and request.path.startswith(static_url))
            or (media_url and request.path.startswith(media_url))
        )

        if (was_authenticated or is_authenticated) and not is_asset:
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'

        return response
