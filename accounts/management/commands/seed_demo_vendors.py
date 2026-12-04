import random
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.db import transaction
from accounts.models import Location, UserProfile, Product, ProductCategory, ProductLike


class Command(BaseCommand):
    help = 'Idempotently seeds 40 mock consumers, 6 mock vendors in IT Park / Lahug, products, and likes.'

    def handle(self, *args, **kwargs):
        rng = random.Random(42)  # Deterministic seed so demo likes stay consistent

        with transaction.atomic():
            # 1. Ensure product_categories lookup table is populated per SDD
            for _, label in Product.CATEGORY_CHOICES:
                ProductCategory.objects.get_or_create(category_name=label)

            # 2. Ensure IT Park / Lahug exists, and gather other barangays for consumers
            lahug, _ = Location.objects.get_or_create(
                barangay_name='IT Park / Lahug',
                defaults={'city': 'Cebu City'},
            )
            for extra_brgy in ['Apas', 'Banilad', 'Basak San Nicolas', 'Guadalupe', 'Mabolo']:
                Location.objects.get_or_create(
                    barangay_name=extra_brgy,
                    defaults={'city': 'Cebu City'},
                )
            all_locations = list(Location.objects.all())

            # 3. Create 40 mock consumers (consumer01..consumer40) with unusable passwords
            consumer_profiles = []
            for i in range(1, 41):
                username = f'consumer{i:02d}'
                email = f'{username}@example.com'
                user, created = User.objects.get_or_create(
                    username=username,
                    defaults={'email': email},
                )
                if created:
                    user.set_unusable_password()
                    user.save(update_fields=['password'])

                # Put half in IT Park / Lahug and spread the rest across other barangays
                loc = lahug if i <= 20 else all_locations[i % len(all_locations)]
                profile, _ = UserProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        'full_name': f'Demo Consumer {i:02d}',
                        'email': email,
                        'role': UserProfile.ROLE_CONSUMER,
                        'location': loc,
                    },
                )
                consumer_profiles.append(profile)

            # 4. Define the 6 mock vendors in IT Park / Lahug (matching the UI sample)
            vendors_spec = [
                {
                    'username': 'demo_nanay_maria',
                    'email': 'nanay.maria@example.com',
                    'full_name': "Nanay Maria's Lutong Bahay",
                    'bio': 'Home-cooked Cebuano meals, ngohiong and merienda, made fresh every day.',
                    'like_range': (18, 36),
                    'products': [
                        ('Ngohiong (6 pcs)', '120.00', 'FOOD', True),
                        ('Chicken Tinola Meal', '95.00', 'FOOD', True),
                        ('Puso & Lechon Kawali', '150.00', 'FOOD', True),
                        ('Pork Humba Rice Bowl', '135.00', 'FOOD', True),
                        ('Bam-i Guisado Solo', '110.00', 'FOOD', True),
                        ('Lumpia Shanghai (10 pcs)', '100.00', 'FOOD', True),
                        ('Sikwate & Putomaya Set', '85.00', 'FOOD', True),
                        ('Bicol Express Meal', '125.00', 'FOOD', True),
                        ('Pork Sisig Platter', '195.00', 'FOOD', True),
                        ('Sinigang na Baboy Bowl', '140.00', 'FOOD', True),
                        ('Ginataan Bilobilo', '65.00', 'FOOD', True),
                        ('Turon with Langka (4 pcs)', '60.00', 'FOOD', True),
                        ('Garlic Fried Rice & Longganisa', '115.00', 'FOOD', True),
                        ('Cebu Chorizo BBQ (3 sticks)', '90.00', 'FOOD', True),
                    ],
                },
                {
                    'username': 'demo_kuya_ben',
                    'email': 'kuya.ben@example.com',
                    'full_name': "Kuya Ben's Talipapa Stall",
                    'bio': 'Fresh Cebu mangoes, Busay highland vegetables, and farm harvests delivered daily.',
                    'like_range': (14, 30),
                    'products': [
                        ('Fresh Ripe Mangoes (1kg)', '130.00', 'PRODUCE', True),
                        ('Highland Cabbage & Carrots Bundle', '110.00', 'PRODUCE', True),
                        ('Sweet Lakatan Bananas (1kg)', '95.00', 'PRODUCE', True),
                        ('Fresh Calamansi Pack (500g)', '55.00', 'PRODUCE', True),
                        ('Native Tomatoes (1kg)', '80.00', 'PRODUCE', True),
                        ('Busay Lettuce Head', '75.00', 'PRODUCE', True),
                        ('Red Onions (500g)', '90.00', 'PRODUCE', True),
                        ('Fresh Malunggay & Alugbati Bundle', '40.00', 'PRODUCE', True),
                        ('Sweet Corn (3 pcs)', '70.00', 'PRODUCE', True),
                        ('Green Papaya (1 pc)', '60.00', 'PRODUCE', True),
                        ('Native Ginger & Garlic Pack', '65.00', 'PRODUCE', True),
                    ],
                },
                {
                    'username': 'demo_jk_minimart',
                    'email': 'jk.minimart@example.com',
                    'full_name': 'J&K Neighborhood Mini Mart',
                    'bio': 'Your trusted sari-sari store and purified water refill station in IT Park / Lahug.',
                    'like_range': (12, 26),
                    'products': [
                        ('Purified Water (1 Gallon)', '35.00', 'GROCERY', True),
                        ('Sari-Sari Breakfast Bundle', '195.00', 'GROCERY', True),
                        ('5-Gallon Alkaline Refill', '45.00', 'GROCERY', True),
                        ('Cebu Tablea Pack (12 tabs)', '110.00', 'GROCERY', True),
                        ('Jasmine Rice (5kg)', '290.00', 'GROCERY', True),
                        ('Fresh Farm Eggs (1 Dozen)', '105.00', 'GROCERY', True),
                        ('Cooking Oil (1 Liter)', '95.00', 'GROCERY', True),
                        ('Pandesal Morning Pack (12 pcs)', '60.00', 'GROCERY', True),
                        ('Soy Sauce & Vinegar Combo', '75.00', 'GROCERY', True),
                    ],
                },
                {
                    'username': 'demo_aling_rosa',
                    'email': 'aling.rosa@example.com',
                    'full_name': 'Tindahan ni Aling Rosa',
                    'bio': 'Everyday pantry goods, snacks, and cold drinks just around the corner.',
                    'like_range': (10, 22),
                    'products': [
                        ('Instant Coffee & Sugar Saver Pack', '120.00', 'GROCERY', True),
                        ('Medium Eggs (Half Tray)', '130.00', 'GROCERY', True),
                        ('Canned Sardines Bundle (4 pcs)', '112.00', 'GROCERY', True),
                        ('Laundry Detergent Bar & Powder Set', '95.00', 'GROCERY', True),
                        ('Biscuits & Merienda Assortment', '85.00', 'GROCERY', True),
                        ('Chilled Buko Juice Bottle (500ml)', '45.00', 'GROCERY', True),
                    ],
                },
                {
                    'username': 'demo_lahug_services',
                    'email': 'lahug.services@example.com',
                    'full_name': 'Lahug Home Services',
                    'bio': 'Dependable neighborhood technicians for aircon cleaning, plumbing, and home repairs.',
                    'like_range': (8, 18),
                    'products': [
                        ('Aircon Cleaning Service', '750.00', 'SERVICES', True),
                        ('Home Plumbing & Faucet Repair', '450.00', 'SERVICES', True),
                        ('Electric Fan Deep Clean & Tune-Up', '250.00', 'SERVICES', True),
                        ('Outlet & Light Fixture Installation', '350.00', 'SERVICES', True),
                        ('Washing Machine Checkup & Cleaning', '550.00', 'SERVICES', True),
                    ],
                },
                {
                    'username': 'demo_mang_pedro',
                    'email': 'mang.pedro@example.com',
                    'full_name': 'Danggit ni Mang Pedro',
                    'bio': 'Crispy Taboan-style dried fish, pusit, and Cebuano pasalubong packs.',
                    'like_range': (6, 16),
                    'products': [
                        ('Danggit and Pusit Pack (250g)', '250.00', 'FOOD', True),
                        ('Boneless Danggit Special (200g)', '230.00', 'FOOD', True),
                        ('Spicy Dried Squid / Pusit (150g)', '190.00', 'FOOD', True),
                        ('Sweet & Spicy Fish Tocino (250g)', '180.00', 'FOOD', True),
                        ('Seasonal Dried Buwad Assortment', '210.00', 'FOOD', False),  # 1 inactive item
                    ],
                },
            ]

            likes_to_create = []
            created_vendors = 0
            created_products = 0

            for spec in vendors_spec:
                user, u_created = User.objects.get_or_create(
                    username=spec['username'],
                    defaults={'email': spec['email']},
                )
                if u_created:
                    user.set_unusable_password()
                    user.save(update_fields=['password'])

                vendor_profile, v_created = UserProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        'full_name': spec['full_name'],
                        'email': spec['email'],
                        'role': UserProfile.ROLE_VENDOR,
                        'location': lahug,
                        'bio': spec['bio'],
                    },
                )
                if v_created:
                    created_vendors += 1
                else:
                    # Ensure bio/location stay aligned if re-run
                    vendor_profile.bio = spec['bio']
                    vendor_profile.location = lahug
                    vendor_profile.save(update_fields=['bio', 'location'])

                low, high = spec['like_range']
                for idx, (prod_name, price_str, cat_code, is_active) in enumerate(spec['products']):
                    product, p_created = Product.objects.get_or_create(
                        vendor=vendor_profile,
                        name=prod_name,
                        defaults={
                            'price': Decimal(price_str),
                            'category': cat_code,
                            'description': f"Fresh local offering from {spec['full_name']} in IT Park / Lahug.",
                            'is_active': is_active,
                        },
                    )
                    if p_created:
                        created_products += 1

                    # Give earlier products slightly higher like counts so Top 5 ordering is distinct
                    target_likes = max(1, min(len(consumer_profiles), rng.randint(low, high) - idx))
                    likers = rng.sample(consumer_profiles, k=target_likes)
                    for consumer in likers:
                        likes_to_create.append(ProductLike(user=consumer, product=product))

            # Single batched insert; ignore_conflicts=True guarantees idempotency & BR-10
            ProductLike.objects.bulk_create(likes_to_create, ignore_conflicts=True)

        self.stdout.write(self.style.SUCCESS(
            f"Demo seed complete! Consumers: {len(consumer_profiles)}, "
            f"new vendors: {created_vendors}, new products: {created_products}, "
            f"total ProductLikes in DB: {ProductLike.objects.count()}."
        ))