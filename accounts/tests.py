from django.test import TestCase
from django.contrib.auth.models import User
from uuid import uuid4
from django.urls import reverse
from .models import Location, Product, UserProfile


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