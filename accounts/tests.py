from django.test import TestCase
from django.contrib.auth.models import User
from uuid import uuid4
from django.urls import reverse
from django.db import IntegrityError
from .models import Location, Product, UserProfile, CommunityPost, Message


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
