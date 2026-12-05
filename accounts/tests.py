from django.test import TestCase, Client
from django.contrib.auth.models import User
from uuid import uuid4
from django.urls import reverse
from django.db import IntegrityError
from .models import Location, Product, UserProfile, CommunityPost, Message
from decimal import Decimal
from .geo import haversine_km, vendor_point
from .selectors import nearby_vendors


class DashboardTests(TestCase):
    def setUp(self):
        self.suffix = uuid4().hex
        self.home_location = Location.objects.create(
            barangay_name=f'Apas-{self.suffix}',
            city='Cebu City',
        )
        self.other_location = Location.objects.create(
            barangay_name=f'Lahug-{self.suffix}',
            city='Cebu City',
        )

    def create_profile(self, username, role, location):
        username = f'{username}-{self.suffix}'
        user = User.objects.create_user(username=username, password='test-password')
        profile = UserProfile.objects.create(
            user=user,
            full_name=username.title(),
            email=f'{username}@example.com',
            role=role,
            location=location,
        )
        return user, profile

    def create_product(self, vendor, name, is_active=True):
        return Product.objects.create(
            vendor=vendor,
            name=name,
            price='10.00',
            is_active=is_active,
        )

    def test_vendor_dashboard_shows_only_own_products(self):
        vendor_user, vendor = self.create_profile(
            'vendor',
            UserProfile.ROLE_VENDOR,
            self.home_location,
        )
        _, other_vendor = self.create_profile(
            'other-vendor',
            UserProfile.ROLE_VENDOR,
            self.home_location,
        )
        self.create_product(vendor, 'My product')
        self.create_product(other_vendor, 'Other product')
        self.create_product(vendor, 'Inactive product', is_active=False)

        self.client.force_login(vendor_user)
        response = self.client.get('/accounts/dashboard/')

        self.assertContains(response, 'My product')
        self.assertContains(response, 'Inactive product')
        self.assertNotContains(response, 'Other product')
        self.assertEqual(response.context['active_products_count'], 1)

    def test_consumer_can_filter_active_products_by_location(self):
        consumer_user, _ = self.create_profile(
            'consumer',
            UserProfile.ROLE_CONSUMER,
            self.home_location,
        )
        _, home_vendor = self.create_profile(
            'home-vendor',
            UserProfile.ROLE_VENDOR,
            self.home_location,
        )
        _, other_vendor = self.create_profile(
            'other-vendor',
            UserProfile.ROLE_VENDOR,
            self.other_location,
        )
        self.create_product(home_vendor, 'Apas product')
        self.create_product(other_vendor, 'Lahug product')
        self.create_product(other_vendor, 'Inactive Lahug product', is_active=False)

        self.client.force_login(consumer_user)
        response = self.client.get(
            '/accounts/dashboard/',
            {'location': self.other_location.pk},
        )

        self.assertContains(response, 'Lahug product')
        self.assertNotContains(response, 'Apas product')
        self.assertNotContains(response, 'Inactive Lahug product')
        self.assertEqual(response.context['selected_location'], self.other_location)
class ProductCatalogHardeningTests(TestCase):
    def setUp(self):
        self.suffix = uuid4().hex
        self.location = Location.objects.create(
            barangay_name=f'Basak-{self.suffix}',
            city='Cebu City',
        )
        self.vendor_user = User.objects.create_user(
            username=f'vendor1_{self.suffix}', password='Password123!'
        )
        self.vendor_profile = UserProfile.objects.create(
            user=self.vendor_user,
            full_name='Vendor One',
            email=f'vendor1_{self.suffix}@example.com',
            role=UserProfile.ROLE_VENDOR,
            location=self.location,
        )
        self.other_vendor_user = User.objects.create_user(
            username=f'vendor2_{self.suffix}', password='Password123!'
        )
        self.other_vendor_profile = UserProfile.objects.create(
            user=self.other_vendor_user,
            full_name='Vendor Two',
            email=f'vendor2_{self.suffix}@example.com',
            role=UserProfile.ROLE_VENDOR,
            location=self.location,
        )
        self.consumer_user = User.objects.create_user(
            username=f'consumer_{self.suffix}', password='Password123!'
        )
        self.consumer_profile = UserProfile.objects.create(
            user=self.consumer_user,
            full_name='Consumer One',
            email=f'consumer_{self.suffix}@example.com',
            role=UserProfile.ROLE_CONSUMER,
            location=self.location,
        )
        self.product = Product.objects.create(
            vendor=self.vendor_profile,
            name='Cebu Mangoes',
            price='120.00',
            category='PRODUCE',
            is_active=True,
        )

    def test_create_product_valid(self):
        self.client.force_login(self.vendor_user)
        response = self.client.post(reverse('product_create'), {
            'name': 'Fresh Danggit',
            'description': 'Crispy dried fish',
            'price': '250.00',
            'category': 'FOOD',
            'is_active': True,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Product.objects.filter(name='Fresh Danggit', vendor=self.vendor_profile).exists())

    def test_create_product_invalid_negative_price(self):
        self.client.force_login(self.vendor_user)
        response = self.client.post(reverse('product_create'), {
            'name': 'Bad Price Item',
            'price': '-50.00',
            'category': 'FOOD',
            'is_active': True,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            'price',
            'Price must be greater than ₱0.00 (BR-04).'
        )
        self.assertFalse(Product.objects.filter(name='Bad Price Item').exists())

    def test_create_product_invalid_zero_price(self):
        self.client.force_login(self.vendor_user)
        response = self.client.post(reverse('product_create'), {
            'name': 'Free Item',
            'price': '0.00',
            'category': 'FOOD',
            'is_active': True,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Product.objects.filter(name='Free Item').exists())

    def test_create_product_requires_login(self):
        response = self.client.get(reverse('product_create'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_consumer_cannot_create_product(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(reverse('product_create'), {
            'name': 'Unauthorized Item',
            'price': '99.00',
            'category': 'OTHER',
        })
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Product.objects.filter(name='Unauthorized Item').exists())

    def test_vendor_can_update_own_product(self):
        self.client.force_login(self.vendor_user)
        response = self.client.post(reverse('product_update', args=[self.product.pk]), {
            'name': 'Sweet Cebu Mangoes',
            'price': '150.00',
            'category': 'PRODUCE',
            'is_active': True,
        })
        self.assertEqual(response.status_code, 302)
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, 'Sweet Cebu Mangoes')

    def test_vendor_cannot_update_other_vendors_product(self):
        self.client.force_login(self.other_vendor_user)
        response = self.client.post(reverse('product_update', args=[self.product.pk]), {
            'name': 'Hacked Name',
            'price': '1.00',
            'category': 'OTHER',
        })
        self.assertEqual(response.status_code, 404)
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, 'Cebu Mangoes')

    def test_vendor_can_delete_own_product(self):
        self.client.force_login(self.vendor_user)
        response = self.client.post(reverse('product_delete', args=[self.product.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Product.objects.filter(pk=self.product.pk).exists())

    def test_vendor_cannot_delete_other_vendors_product(self):
        self.client.force_login(self.other_vendor_user)
        response = self.client.post(reverse('product_delete', args=[self.product.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_invalid_product_id_returns_404(self):
        self.client.force_login(self.vendor_user)
        response = self.client.get(reverse('product_update', args=[999999]))
        self.assertEqual(response.status_code, 404)


class CommunityFeedTests(TestCase):
    def setUp(self):
        self.suffix = uuid4().hex
        self.apas = Location.objects.create(barangay_name=f'Apas-{self.suffix}', city='Cebu City')
        self.lahug = Location.objects.create(barangay_name=f'Lahug-{self.suffix}', city='Cebu City')

        self.vendor_user = User.objects.create_user(username=f'cf_vendor_{self.suffix}', password='Password123!')
        self.vendor_profile = UserProfile.objects.create(
            user=self.vendor_user, full_name='Nanay Maria',
            email=f'cf_vendor_{self.suffix}@example.com', role=UserProfile.ROLE_VENDOR, location=self.apas,
        )
        self.consumer_user = User.objects.create_user(username=f'cf_consumer_{self.suffix}', password='Password123!')
        self.consumer_profile = UserProfile.objects.create(
            user=self.consumer_user, full_name='Kit Kaon',
            email=f'cf_consumer_{self.suffix}@example.com', role=UserProfile.ROLE_CONSUMER, location=self.lahug,
        )
        self.vendor_post = CommunityPost.objects.create(
            author=self.vendor_profile, content='Fresh ngohiong ready at 3pm!'
        )

    def test_community_feed_requires_login(self):
        response = self.client.get(reverse('community:feed'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_create_community_post_valid(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(reverse('community:feed'), {'content': 'Looking for fresh buko juice!'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            CommunityPost.objects.filter(author=self.consumer_profile, content='Looking for fresh buko juice!').exists()
        )

    def test_create_community_post_blank_rejected(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(reverse('community:feed'), {'content': '   '})
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'content', 'Post content cannot be empty.')

    def test_filter_my_barangay_and_vendors(self):
        CommunityPost.objects.create(author=self.consumer_profile, content='Lahug request')
        self.client.force_login(self.consumer_user)

        res_brgy = self.client.get(reverse('community:feed'), {'filter': 'my_barangay'})
        self.assertContains(res_brgy, 'Lahug request')
        self.assertNotContains(res_brgy, 'Fresh ngohiong ready at 3pm!')

        res_vendors = self.client.get(reverse('community:feed'), {'filter': 'vendors'})
        self.assertContains(res_vendors, 'Fresh ngohiong ready at 3pm!')
        self.assertNotContains(res_vendors, 'Lahug request')

    def test_author_can_update_own_post(self):
        self.client.force_login(self.vendor_user)
        response = self.client.post(
            reverse('community:post_update', args=[self.vendor_post.pk]),
            {'content': 'Updated ngohiong time: 4pm!'}
        )
        self.assertEqual(response.status_code, 302)
        self.vendor_post.refresh_from_db()
        self.assertEqual(self.vendor_post.content, 'Updated ngohiong time: 4pm!')

    def test_other_user_cannot_update_post(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(
            reverse('community:post_update', args=[self.vendor_post.pk]),
            {'content': 'Hacked post'}
        )
        self.assertEqual(response.status_code, 404)

    def test_author_can_delete_own_post(self):
        self.client.force_login(self.vendor_user)
        response = self.client.post(reverse('community:post_delete', args=[self.vendor_post.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(CommunityPost.objects.filter(pk=self.vendor_post.pk).exists())

    def test_other_user_cannot_delete_post(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(reverse('community:post_delete', args=[self.vendor_post.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(CommunityPost.objects.filter(pk=self.vendor_post.pk).exists())

class DirectMessagingTests(TestCase):
    def setUp(self):
        self.suffix = uuid4().hex
        self.apas = Location.objects.create(
            barangay_name=f'Apas-DM-{self.suffix}', city='Cebu City'
        )
        self.lahug = Location.objects.create(
            barangay_name=f'Lahug-DM-{self.suffix}', city='Cebu City'
        )

        self.vendor_user = User.objects.create_user(
            username=f'dm_vendor_{self.suffix}', password='Password123!'
        )
        self.vendor_profile = UserProfile.objects.create(
            user=self.vendor_user,
            full_name='Nanay Maria',
            email=f'dm_vendor_{self.suffix}@example.com',
            role=UserProfile.ROLE_VENDOR,
            location=self.apas,
        )

        self.consumer_user = User.objects.create_user(
            username=f'dm_consumer_{self.suffix}', password='Password123!'
        )
        self.consumer_profile = UserProfile.objects.create(
            user=self.consumer_user,
            full_name='Kit Kaon',
            email=f'dm_consumer_{self.suffix}@example.com',
            role=UserProfile.ROLE_CONSUMER,
            location=self.lahug,
        )

        self.other_consumer_user = User.objects.create_user(
            username=f'dm_other_{self.suffix}', password='Password123!'
        )
        self.other_consumer_profile = UserProfile.objects.create(
            user=self.other_consumer_user,
            full_name='Other Buyer',
            email=f'dm_other_{self.suffix}@example.com',
            role=UserProfile.ROLE_CONSUMER,
            location=self.lahug,
        )

    def test_chat_inbox_requires_login(self):
        response = self.client.get(reverse('chat:inbox'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_send_message_valid(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(
            reverse('chat:thread', args=[self.vendor_profile.pk]),
            {'body': 'Good day! Is the ngohiong still available today?'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Message.objects.filter(
                sender=self.consumer_profile,
                receiver=self.vendor_profile,
                body='Good day! Is the ngohiong still available today?',
            ).exists()
        )

    def test_send_message_blank_rejected(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(
            reverse('chat:thread', args=[self.vendor_profile.pk]),
            {'body': '    '},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'body', 'Message cannot be empty.')
        self.assertEqual(Message.objects.count(), 0)

    def test_send_message_over_max_length_rejected(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(
            reverse('chat:thread', args=[self.vendor_profile.pk]),
            {'body': 'x' * 1001},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            'body',
            'Message cannot exceed 1,000 characters.',
        )
        self.assertEqual(Message.objects.count(), 0)

    def test_cannot_message_self_view_br07(self):
        self.client.force_login(self.consumer_user)
        response = self.client.post(
            reverse('chat:thread', args=[self.consumer_profile.pk]),
            {'body': 'Talking to myself'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('chat:inbox'))
        self.assertEqual(Message.objects.count(), 0)

    def test_cannot_message_self_db_constraint_br07(self):
        with self.assertRaises(IntegrityError):
            Message.objects.create(
                sender=self.consumer_profile,
                receiver=self.consumer_profile,
                body='Bypass attempt',
            )

    def test_invalid_partner_id_returns_404(self):
        self.client.force_login(self.consumer_user)
        response = self.client.get(reverse('chat:thread', args=[999999]))
        self.assertEqual(response.status_code, 404)

    def test_private_thread_isolation(self):
        Message.objects.create(
            sender=self.consumer_profile,
            receiver=self.vendor_profile,
            body='Secret price negotiation',
        )
        self.client.force_login(self.other_consumer_user)
        response = self.client.get(reverse('chat:thread', args=[self.vendor_profile.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Secret price negotiation')

    def test_two_way_conversation_displays_for_both_users(self):
        Message.objects.create(
            sender=self.consumer_profile,
            receiver=self.vendor_profile,
            body='Do you have mangoes?',
        )
        Message.objects.create(
            sender=self.vendor_profile,
            receiver=self.consumer_profile,
            body='Yes po! Ready by 3 pm.',
        )

        self.client.force_login(self.vendor_user)
        response = self.client.get(reverse('chat:inbox'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Kit Kaon')
        self.assertContains(response, 'Do you have mangoes?')
        self.assertContains(response, 'Yes po! Ready by 3 pm.')

    def test_search_user_filters_by_name_and_excludes_self(self):
        self.client.force_login(self.consumer_user)

        res_match = self.client.get(reverse('chat:inbox'), {'q': 'Nanay'})
        self.assertEqual(res_match.status_code, 200)
        results = list(res_match.context['search_results'])
        self.assertIn(self.vendor_profile, results)
        self.assertNotIn(self.other_consumer_profile, results)

        # BR-07: Searching your own name should never include yourself
        res_self = self.client.get(reverse('chat:inbox'), {'q': 'Kit Kaon'})
        self.assertNotIn(self.consumer_profile, list(res_self.context['search_results']))
        
class NoCacheAuthenticatedMiddlewareTests(TestCase):
    def setUp(self):
        self.suffix = uuid4().hex
        self.location = Location.objects.create(
            barangay_name=f'Apas-{self.suffix}',
            city='Cebu City',
        )
        username = f'cacheuser-{self.suffix}'
        self.user = User.objects.create_user(username=username, password='test-password')
        self.profile = UserProfile.objects.create(
            user=self.user,
            full_name=username.title(),
            email=f'{username}@example.com',
            role=UserProfile.ROLE_CONSUMER,
            location=self.location,
        )

    def test_authenticated_pages_include_no_store_headers(self):
        self.client.force_login(self.user)
        for url_name in ('dashboard', 'profile', 'community:feed', 'chat:inbox'):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response['Cache-Control'],
                'no-store, no-cache, must-revalidate, max-age=0',
            )
            self.assertEqual(response['Pragma'], 'no-cache')
            self.assertEqual(response['Expires'], '0')

    def test_public_login_page_is_not_forced_no_store(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('no-store', response.get('Cache-Control', ''))

    def test_logout_clears_session_and_sets_no_store_headers(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('logout'))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('login'))
        self.assertEqual(
            response['Cache-Control'],
            'no-store, no-cache, must-revalidate, max-age=0',
        )

        dashboard_response = self.client.get(reverse('dashboard'))
        self.assertEqual(dashboard_response.status_code, 302)
        self.assertIn(reverse('login'), dashboard_response['Location'])

class NearbyVendorGeoTests(TestCase):
    def setUp(self):
        self.suffix = uuid4().hex
        # IT Park / Lahug (verified centroid)
        self.it_park = Location.objects.create(
            barangay_name=f'IT-Park-{self.suffix}',
            city='Cebu City',
            latitude=Decimal('10.329700'),
            longitude=Decimal('123.907200'),
        )
        # Mabolo (~1.9 km from IT Park)
        self.mabolo = Location.objects.create(
            barangay_name=f'Mabolo-{self.suffix}',
            city='Cebu City',
            latitude=Decimal('10.313800'),
            longitude=Decimal('123.913700'),
        )
        # Pardo (~7.9 km from IT Park)
        self.pardo = Location.objects.create(
            barangay_name=f'Pardo-{self.suffix}',
            city='Cebu City',
            latitude=Decimal('10.279800'),
            longitude=Decimal('123.855700'),
        )
        # Unlocated barangay (NULL coordinates)
        self.unlocated = Location.objects.create(
            barangay_name=f'Unverified-{self.suffix}',
            city='Cebu City',
            latitude=None,
            longitude=None,
        )

    def _make_profile(self, prefix, role, location, pinned_lat=None, pinned_lng=None):
        username = f'{prefix}_{self.suffix}'
        user = User.objects.create_user(username=username, password='Password123!')
        return UserProfile.objects.create(
            user=user,
            full_name=f'{prefix.title()} Store',
            email=f'{username}@example.com',
            role=role,
            location=location,
            pinned_lat=pinned_lat,
            pinned_lng=pinned_lng,
        )

    def test_haversine_same_point_and_known_cebu_pair(self):
        self.assertEqual(haversine_km(10.3297, 123.9072, 10.3297, 123.9072), 0.0)
        dist = haversine_km(10.3297, 123.9072, 10.2798, 123.8557)
        # Exact great-circle distance is ~7.9077 km (must be within 1%)
        self.assertAlmostEqual(dist, 7.9077, delta=0.079)

    def test_vendor_point_offset_is_deterministic_and_privacy_safe(self):
        vendor = self._make_profile('offset_v', UserProfile.ROLE_VENDOR, self.it_park)
        pt1 = vendor_point(vendor, self.it_park)
        pt2 = vendor_point(vendor, self.it_park)
        self.assertEqual(pt1, pt2)
        self.assertNotEqual(pt1, (float(self.it_park.latitude), float(self.it_park.longitude)))

        offset_km = haversine_km(self.it_park.latitude, self.it_park.longitude, pt1[0], pt1[1])
        self.assertGreaterEqual(offset_km, 0.09)
        self.assertLessEqual(offset_km, 0.40)

    def test_vendor_point_uses_pinned_location_when_set(self):
        vendor = self._make_profile(
            'pinned_v',
            UserProfile.ROLE_VENDOR,
            self.unlocated,
            pinned_lat=Decimal('10.330000'),
            pinned_lng=Decimal('123.907000'),
        )
        pt = vendor_point(vendor, self.unlocated)
        self.assertIsNotNone(pt)
        self.assertNotEqual(pt, (10.330000, 123.907000))
        dist = haversine_km(10.330000, 123.907000, pt[0], pt[1])
        self.assertLessEqual(dist, 0.40)

    def test_nearby_vendors_filters_by_radius_sorts_and_validates_slider_bounds(self):
        near_v = self._make_profile('near_v', UserProfile.ROLE_VENDOR, self.it_park)
        mid_v = self._make_profile('mid_v', UserProfile.ROLE_VENDOR, self.mabolo)
        far_v = self._make_profile('far_v', UserProfile.ROLE_VENDOR, self.pardo)
        for v in (near_v, mid_v, far_v):
            Product.objects.create(vendor=v, name='Mango Pack', price='100.00', category='PRODUCE', is_active=True)

        # Within 1 km: only IT Park vendor
        r1 = [item['vendor'].pk for item in nearby_vendors(10.3297, 123.9072, radius_km=1)]
        self.assertIn(near_v.pk, r1)
        self.assertNotIn(mid_v.pk, r1)
        self.assertNotIn(far_v.pk, r1)

        # Within 3 km: IT Park then Mabolo (sorted nearest-first)
        r3 = [item['vendor'].pk for item in nearby_vendors(10.3297, 123.9072, radius_km=3)]
        self.assertIn(near_v.pk, r3)
        self.assertIn(mid_v.pk, r3)
        self.assertLess(r3.index(near_v.pk), r3.index(mid_v.pk))
        self.assertNotIn(far_v.pk, r3)

        # Within 10 km (slider max): includes Pardo vendor too
        r10 = [item['vendor'].pk for item in nearby_vendors(10.3297, 123.9072, radius_km=10)]
        self.assertIn(far_v.pk, r10)

        # Outside 1..10 km raises ValueError
        with self.assertRaises(ValueError):
            nearby_vendors(10.3297, 123.9072, radius_km=0)
        with self.assertRaises(ValueError):
            nearby_vendors(10.3297, 123.9072, radius_km=11)

    def test_nearby_vendors_excludes_inactive_null_coords_consumers_and_self(self):
        active_v = self._make_profile('active_v', UserProfile.ROLE_VENDOR, self.it_park)
        fellow_v = self._make_profile('fellow_v', UserProfile.ROLE_VENDOR, self.it_park)
        inactive_v = self._make_profile('inactive_v', UserProfile.ROLE_VENDOR, self.it_park)
        null_loc_v = self._make_profile('null_v', UserProfile.ROLE_VENDOR, self.unlocated)
        consumer = self._make_profile('cons', UserProfile.ROLE_CONSUMER, self.it_park)

        Product.objects.create(vendor=active_v, name='Ngohiong', price='120.00', category='FOOD', is_active=True)
        Product.objects.create(vendor=fellow_v, name='Tinola', price='95.00', category='FOOD', is_active=True)
        Product.objects.create(vendor=inactive_v, name='Old Item', price='50.00', category='FOOD', is_active=False)
        Product.objects.create(vendor=null_loc_v, name='Mystery Item', price='80.00', category='OTHER', is_active=True)

        results = nearby_vendors(10.3297, 123.9072, radius_km=5, exclude_vendor_id=active_v.pk)
        returned_pks = {item['vendor'].pk for item in results}

        self.assertIn(fellow_v.pk, returned_pks)
        self.assertNotIn(active_v.pk, returned_pks)      # self excluded for fellow-vendors view
        self.assertNotIn(inactive_v.pk, returned_pks)    # no active products
        self.assertNotIn(null_loc_v.pk, returned_pks)    # NULL coordinates
        self.assertNotIn(consumer.pk, returned_pks)      # never include consumers

class NearbyVendorsEndpointTests(TestCase):
    def setUp(self):
        self.suffix = uuid4().hex
        self.it_park = Location.objects.create(
            barangay_name=f'IT-Park-EP-{self.suffix}',
            city='Cebu City',
            latitude=Decimal('10.329700'),
            longitude=Decimal('123.907200'),
        )
        self.unlocated = Location.objects.create(
            barangay_name=f'NoCoord-EP-{self.suffix}',
            city='Cebu City',
            latitude=None,
            longitude=None,
        )

        self.consumer_user = User.objects.create_user(
            username=f'ep_cons_{self.suffix}', password='Password123!'
        )
        self.consumer_profile = UserProfile.objects.create(
            user=self.consumer_user,
            full_name='EP Consumer',
            email=f'ep_cons_{self.suffix}@example.com',
            role=UserProfile.ROLE_CONSUMER,
            location=self.it_park,
        )

        self.vendor_user = User.objects.create_user(
            username=f'ep_vend_{self.suffix}', password='Password123!'
        )
        self.vendor_profile = UserProfile.objects.create(
            user=self.vendor_user,
            full_name='Nanay EP Kitchen',
            email=f'secret_vendor_{self.suffix}@example.com',
            contact_number='09179998888',
            role=UserProfile.ROLE_VENDOR,
            location=self.it_park,
        )
        Product.objects.create(
            vendor=self.vendor_profile,
            name='Ngohiong',
            price='120.00',
            category='FOOD',
            is_active=True,
        )

        self.fellow_vendor_user = User.objects.create_user(
            username=f'ep_fellow_{self.suffix}', password='Password123!'
        )
        self.fellow_vendor_profile = UserProfile.objects.create(
            user=self.fellow_vendor_user,
            full_name='Fellow Vendor Stall',
            email=f'fellow_{self.suffix}@example.com',
            role=UserProfile.ROLE_VENDOR,
            location=self.it_park,
        )
        Product.objects.create(
            vendor=self.fellow_vendor_profile,
            name='Mangoes',
            price='130.00',
            category='PRODUCE',
            is_active=True,
        )

        self.url = reverse('vendors:nearby')

    def test_anonymous_redirected_to_login(self):
        response = self.client.post(self.url, {'mode': 'typed', 'barangay': self.it_park.pk})
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_get_returns_405(self):
        self.client.force_login(self.consumer_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)

    def test_missing_csrf_token_rejected(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.consumer_user)
        response = csrf_client.post(self.url, {'mode': 'typed', 'barangay': self.it_park.pk})
        self.assertEqual(response.status_code, 403)

    def test_invalid_inputs_return_400_and_unknown_barangay_returns_404(self):
        self.client.force_login(self.consumer_user)

        for bad_payload in [
            {'mode': 'gps', 'lat': '10.33', 'lng': '123.90', 'radius_km': '2'},
            {'mode': 'live', 'lat': '10.33', 'lng': '123.90', 'radius_km': '0'},
            {'mode': 'live', 'lat': '10.33', 'lng': '123.90', 'radius_km': '11'},
            {'mode': 'live', 'lat': 'not-a-float', 'lng': '123.90', 'radius_km': '2'},
            {'mode': 'live', 'lat': '95.0', 'lng': '123.90', 'radius_km': '2'},
            {'mode': 'live', 'lat': '10.33', 'lng': '190.0', 'radius_km': '2'},
            {'mode': 'typed', 'barangay': self.unlocated.pk, 'radius_km': '2'},
        ]:
            res = self.client.post(self.url, bad_payload)
            self.assertEqual(res.status_code, 400, f"Expected 400 for {bad_payload}")
            self.assertIn('no-store', res['Cache-Control'])

        # Unknown barangay -> 404
        res_404 = self.client.post(
            self.url, {'mode': 'typed', 'barangay': 'Nonexistent Barangay XYZ', 'radius_km': '2'}
        )
        self.assertEqual(res_404.status_code, 404)

    def test_live_coordinates_outside_cebu_return_400(self):
        self.client.force_login(self.consumer_user)
        # Manila coordinates (~570 km from Cebu)
        response = self.client.post(
            self.url,
            {'mode': 'live', 'lat': '14.5995', 'lng': '120.9842', 'radius_km': '2'},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('outside Cebu', response.json()['error'])

    def test_valid_live_response_privacy_offset_and_no_persistence(self):
        self.client.force_login(self.consumer_user)
        session_before = dict(self.client.session.items())

        response = self.client.post(
            self.url,
            {'mode': 'live', 'lat': '10.329712', 'lng': '123.907234', 'radius_km': '2'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])

        raw_text = response.content.decode('utf-8')
        # Privacy: no email, username, or contact number anywhere in JSON
        self.assertNotIn(self.vendor_profile.email, raw_text)
        self.assertNotIn(self.vendor_user.username, raw_text)
        self.assertNotIn('09179998888', raw_text)

        data = response.json()
        self.assertEqual(data['center']['label'], 'Your location (approximate)')
        self.assertEqual(data['radius_km'], 2)

        found = [v for v in data['vendors'] if v['id'] == self.vendor_profile.pk]
        self.assertEqual(len(found), 1)
        v_item = found[0]
        # Offset must differ from centroid and stay within ~400 m
        self.assertNotEqual(
            (v_item['lat'], v_item['lng']),
            (float(self.it_park.latitude), float(self.it_park.longitude)),
        )
        offset_km = haversine_km(self.it_park.latitude, self.it_park.longitude, v_item['lat'], v_item['lng'])
        self.assertLessEqual(offset_km, 0.40)

        # No coordinates persisted to session or user profile
        self.assertEqual(dict(self.client.session.items()), session_before)
        self.consumer_profile.refresh_from_db()
        self.assertIsNone(self.consumer_profile.pinned_lat)
        self.assertIsNone(self.consumer_profile.pinned_lng)

    def test_vendor_only_sees_fellow_vendors_never_self_or_consumers(self):
        self.client.force_login(self.vendor_user)
        response = self.client.post(
            self.url,
            {'mode': 'typed', 'barangay': self.it_park.barangay_name, 'radius_km': '5'},
        )
        self.assertEqual(response.status_code, 200)
        returned_ids = {v['id'] for v in response.json()['vendors']}
        self.assertIn(self.fellow_vendor_profile.pk, returned_ids)
        self.assertNotIn(self.vendor_profile.pk, returned_ids)
        self.assertNotIn(self.consumer_profile.pk, returned_ids)

    def test_vendor_can_pin_and_clear_approximate_location_and_consumer_blocked(self):
        pin_url = reverse('vendors:pin_location')

        # Consumer gets 403
        self.client.force_login(self.consumer_user)
        res_cons = self.client.post(pin_url, {'lat': '10.330123', 'lng': '123.907891'})
        self.assertEqual(res_cons.status_code, 403)

        # Vendor saves approximate pin (rounded to 3 decimals)
        self.client.force_login(self.vendor_user)
        res_save = self.client.post(pin_url, {'lat': '10.330123', 'lng': '123.907891'})
        self.assertEqual(res_save.status_code, 200)
        self.vendor_profile.refresh_from_db()
        self.assertEqual(self.vendor_profile.pinned_lat, Decimal('10.330000'))
        self.assertEqual(self.vendor_profile.pinned_lng, Decimal('123.908000'))

        # Vendor clears pin
        res_clear = self.client.post(pin_url, {'action': 'clear'})
        self.assertEqual(res_clear.status_code, 200)
        self.vendor_profile.refresh_from_db()
        self.assertIsNone(self.vendor_profile.pinned_lat)
        self.assertIsNone(self.vendor_profile.pinned_lng)