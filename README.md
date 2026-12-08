# KaLocal

KaLocal is a web-based local product directory and community platform for barangays in Cebu City. It empowers residents to discover fresh produce, cooked food, sari-sari groceries, and home services right in their own neighborhood, while giving local vendors a digital storefront, direct messaging, and a shared barangay community board.

## Project Links & Live Deployment

- **Live Deployment:** https://kalocal.onrender.com *(Hosted on Render Web Service with Supabase PostgreSQL)*
- **GitHub Repository:** https://github.com/xoxokitkatxx/KaLocal-Sendin-KateMyriam-G01
- **Final SDD (PDF):** [docs/KaLocal-Sendin-KateMyriam-G01-SDD.pdf](docs/KaLocal-Sendin-KateMyriam-G01-SDD.pdf)
- **Project Documentation:** [docs/KaLocal-Sendin-KateMyriam-G01.pdf](docs/KaLocal-Sendin-KateMyriam-G01.pdf) · [PD2](docs/KaLocal-Sendin-KateMyriam-G01-PD2.pdf) · [PD3](docs/KaLocal-Sendin-KateMyriam-G01-PD3.pdf)

> **Note on Render Free Tier:** If the application has been idle, the first page load may take 30–50 seconds while Render wakes the web service.

## Test Accounts (Demo Credentials)

Use these ready-to-test accounts on the deployed site or seeded local database (one per role):

| Role | Username | Password | Description |
| --- | --- | --- | --- |
| **Local Vendor / Merchant (`VENDOR`)** | `lab` | `password123!` | Full vendor catalog management (up to 4 photos), vendor dashboard, store pin, direct messaging, community feed & boosts, and Top Vendors profile. |
| **Consumer (`CONSUMER`)** | `palit` | `password123!` | Consumer discovery dashboard, search/category/price/freshness/liked filters, interactive Leaflet nearby map & store location modals, direct messaging, community feed, and Top Vendors discovery. |

*(Additional accounts can be created anytime via `/accounts/register/`, including barangay selection through the interactive `"Where should we look?"` picker modal.)*

---

## Implemented Features (SDD F-01 through F-06)

### F-01: User Authentication, Profiles & Landing Page
- **Public Glassmorphic Landing Page (`/accounts/login/`):** Cached live platform stats, quick category tiles with safe `?next=` redirects, Top 3 active vendors preview, and an interactive FAQ accordion.
- **Role-Locked Registration (`/accounts/register/`):** Users register with unique email (`BR-01`), select permanent role (`VENDOR` or `CONSUMER`, `BR-02`), and bind to a Cebu City barangay (`BR-03`).
- **Profile & Theme Management (`/accounts/profile/`):** 400×400 Pillow-processed profile photo upload/removal, contact info & bio editing, vendor `is_active_member` visibility toggle, Light/Dark/System theme switcher, modal Forgot Password flow, POST-only logout, and permanent account deletion.

### F-02: Product Catalog Management (`VENDOR` Role)
- **Modal & Page CRUD:** Create, read, update, and delete listings via interactive Product Detail & Product Form modals (`_product_detail_modal.html`, `_product_form_modal.html`) as well as dedicated fallback routes.
- **Up to 4 Photos per Product:** Supports a primary `Product.image` plus gallery `ProductImage` rows (up to 4 photos total) with banig-striped placeholder fallbacks.
- **Hardened Validation & Access Control:** Enforces `price > 0` (`BR-04`), `VENDOR`-only ownership (`BR-05`), `ProductQuerySet.visible()`, `transaction.atomic()` saves, and `404` isolation against cross-vendor tampering.

### F-03: Location-Based Search, Likes & Interactive Nearby Map
- **Consumer Filtering:** Full-text query (`q`), barangay selector (`location`), category pills (`FOOD`, `PRODUCE`, `GROCERY`, `SERVICES`, `OTHER`), min/max price range, freshness (`today` / `3days`), active-only toggle, and **Liked Products** filter backed by `ProductLike` (`BR-10`).
- **Interactive Leaflet + OpenStreetMap Modals:**
  - **Nearby Vendors (`1–10 km` Haversine radius):** Uses one-time browser geolocation (`navigator.geolocation.getCurrentPosition`, no background tracking) or typed Cebu City barangay coordinates, displaying privacy-offset (100–300 m) vendor pins.
  - **Store Location Modal:** Shared modal opened from Consumer product detail cards and Top Vendor modals showing approximate `~110 m` vendor pin and distance, plus direct link to the vendor's storefront.

### F-04: Direct Messaging (`Chatbox`)
- **Real PostgreSQL Chat (`messages`):** Supports private conversations between any two users (`BR-06`, `CHECK sender_id != receiver_id` / `BR-07`).
- **Product Inquiry Cards & Live Badges:** Attach active products to messages (`Message.product`) with inline **View Product** modal triggers, AJAX fast message sending, role-tinted bubbles, live-polled `9+` unread navigation badges, user search, and mobile 1-pane back navigation (`?list=1`).

### F-05: Community Feed & Post Boosting
- **Rich Local Posts (`community_posts`):** Publish updates/requests with up to 4 photos (`CommunityPostImage`), optional barangay, category, price, privacy-rounded (`~110 m`, 3 decimal places) coordinates, and an optional attached active vendor product (`CommunityPost.product`) with a consumer **View Product** modal trigger.
- **Post Boosts (`CommunityPostBoost`):** Users can boost community posts once per post (`BR-11` unique constraint), triggering unseen boost badges (`is_seen`) and boost-first feed ordering, alongside sidebar filters (`All Posts`, `My Barangay`, `Vendors`, Barangay dropdown), edit, and POST-only delete.

### F-06: Top Vendors Activity Report & Storefronts
- **Activity Rankings (`/vendors/top/`):** Ranks active vendors per barangay or Top 50 across Cebu City using `accounts/selectors.py` aggregations.
- **Vendor Summary & Public Storefronts:** AJAX Vendor Summary modal showcasing Top 5 active products, stacked Store Location modal, and full storefront pages (`/vendors/<pk>/`) with interactive product detail modals and one-click **Message Vendor**.

### Security, UI & Production Hardening
- **Production Security (`kalocal_project/settings.py`):** `DEBUG = False` by default in production, `RENDER_EXTERNAL_HOSTNAME` auto-injected into `ALLOWED_HOSTS` & `CSRF_TRUSTED_ORIGINS`, `SECURE_PROXY_SSL_HEADER`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, WhiteNoise static file compression (`CompressedStaticFilesStorage`), `NoCacheAuthenticatedMiddleware`, and custom `404.html` / `500.html` error templates.
- **Responsive Filipino-Themed UI:** Bootstrap 5.3 + custom `kl-*` glass design tokens (`kalocal.css`, `landing.css`), animated banig header stripe, Google Fonts (`Lobster` & `Nunito`), Light/Dark/System theme persistence, mobile bottom navigation bar, offcanvas filters, and bottom-sheet modals.

---

## Application Routes

| Module | URL Path | Route Name(s) | Access |
| --- | --- | --- | --- |
| Root Redirect | `/` | `dashboard` redirect | Redirects to dashboard/login |
| Auth & Reset | `/accounts/register/`, `/accounts/login/`, `/accounts/forgot-password/`, `/accounts/logout/` | `register`, `login`, `forgot_password`, `logout` | Public (`logout` is POST-only) |
| Profile & Account | `/accounts/profile/`, `/accounts/profile/edit/`, `/accounts/profile/photo/`, `/accounts/profile/photo/remove/`, `/accounts/delete-account/` | `profile`, `profile_edit`, `profile_photo_upload`, `profile_photo_remove`, `delete_account` | Authenticated (`request.user` only) |
| Dashboards | `/accounts/`, `/accounts/dashboard/`, `/accounts/dashboard/vendor/`, `/accounts/dashboard/consumer/` | `home`, `dashboard`, `dashboard_redirect`, `vendor_dashboard`, `consumer_dashboard` | Authenticated (role-routed) |
| Product Catalog & Likes | `/accounts/dashboard/vendor/product/add/`, `edit/<pk>/`, `delete/<pk>/`, `/accounts/products/<pk>/like/`, `/accounts/products/<pk>/detail/` | `product_create`, `product_update`, `product_delete`, `product_like_toggle`, `product_detail_json` | Authenticated (`add`/`edit`/`delete` are `VENDOR`-owned) |
| Community Feed | `/community/`, `/community/edit/<pk>/`, `/community/delete/<pk>/`, `/community/boost/<pk>/`, `/community/seen/<pk>/` | `community:feed`, `community:post_update`, `community:post_delete`, `community:post_boost`, `community:post_seen` | Authenticated (edit/delete author-checked) |
| Direct Messaging | `/chat/`, `/chat/unread-count/`, `/chat/<partner_id>/` | `chat:inbox`, `chat:unread_count`, `chat:thread` | Authenticated (`BR-07` self-message blocked) |
| Vendors & Maps | `/vendors/top/`, `/vendors/nearby/`, `/vendors/pin-location/`, `/vendors/<pk>/summary/`, `/vendors/<pk>/location/`, `/vendors/<pk>/` | `vendors:top`, `vendors:nearby`, `vendors:pin_location`, `vendors:summary`, `vendors:location`, `vendors:detail` | Authenticated (`pin-location` is `VENDOR` only) |
| Django Admin | `/admin/` | `admin:index` | Superuser / Staff |

---

## Database Schema Summary (Supabase PostgreSQL)

All domain models reside in `accounts/models.py` alongside Django's built-in `auth_user`:

1. `locations` — Cebu City barangays with unique `barangay_name` (`BR-08`) and reference coordinates.
2. `user_profiles` — 1:1 with `auth_user`, enforcing unique `email` (`BR-01`), `CHECK role IN ('VENDOR','CONSUMER')` (`BR-02`), mandatory `location_id` (`PROTECT`, `BR-03`), avatar, `is_active_member`, and optional pinned store coordinates.
3. `product_categories` — Seeded category reference lookup (`category_id`, `category_name`).
4. `products` — Vendor product listings enforcing `CHECK price > 0` (`BR-04`), `VENDOR` ownership (`BR-05`), `ON DELETE CASCADE` (`BR-09`), category, harvest date, and active status.
5. `product_images` — Additional product gallery photos (supporting up to 4 photos total per product).
6. `product_likes` — Consumer favorites with `UNIQUE (user_id, product_id)` (`BR-10`).
7. `community_posts` — Community feed posts with optional barangay, attached active `product_id`, category, price, and privacy-rounded `~110 m` coordinates (`NUMERIC(6,3)`).
8. `community_post_images` — Up to 4 attached photos per community post.
9. `community_post_boosts` — Post boosts with `UNIQUE (user_id, post_id)` (`BR-11`) and `is_seen` notification flag.
10. `messages` — Direct messages enforcing mandatory `sender_id`/`receiver_id` (`BR-06`), `CHECK (sender_id != receiver_id)` (`BR-07`), `is_read`, and optional attached `product_id`.

---

## Technology Stack

- **Backend:** Django 6.1.3 (Python 3.12)
- **Database:** Hosted PostgreSQL on Supabase (`psycopg` 3.3.9 + `psycopg-binary`)
- **Frontend:** Django Templates (`templates/`), Bootstrap 5.3, jQuery 3.7.1, Leaflet 1.9.4 + OpenStreetMap, custom glassmorphic CSS (`accounts/static/css/`)
- **Media Processing:** Pillow 13.0.0
- **Production Serving & Hosting:** Gunicorn 27.0.1 + WhiteNoise 6.12.0 on Render (`main` branch)

---

## Production Deployment Steps (Render + Supabase)

1. **Provision Supabase PostgreSQL:**
   - Create a PostgreSQL project on Supabase and copy the **Session Pooler** connection credentials (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`).
   - SSL is enforced automatically in `kalocal_project/settings.py` (`sslmode: 'require'`) whenever `DB_HOST` is non-local.
2. **Create a Render Web Service (from `main` branch):**
   - Connect the public GitHub repository and select branch **`main`**.
   - **Runtime:** Python 3.12
   - **Build Command:**
     ```bash
     pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate
     ```
   - **Start Command:**
     ```bash
     gunicorn kalocal_project.wsgi:application
     ```
3. **Configure Environment Variables on Render** *(never store real secrets in git)*:
   ```ini
   DEBUG=False
   SECRET_KEY=<your-strong-production-secret-key>
   ALLOWED_HOSTS=kalocal.onrender.com
   CSRF_TRUSTED_ORIGINS=https://kalocal.onrender.com
   DB_ENGINE=django.db.backends.postgresql
   DB_NAME=<your-supabase-db-name>
   DB_USER=<your-supabase-pooler-user>
   DB_PASSWORD=<your-supabase-db-password>
   DB_HOST=<your-supabase-pooler-host>
   DB_PORT=5432
   ```
   *(Render also provides `RENDER_EXTERNAL_HOSTNAME`, which `settings.py` automatically appends to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.)*
4. **Verify Production Readiness:**
   - Confirm `/accounts/login/` loads over HTTPS with static styles and images served by WhiteNoise.
   - Sign in with both test accounts (`lab` and `palit`) and verify dashboards, product modals, nearby map, chatbox, community feed, and Top Vendors.
   - Visit a nonexistent URL (e.g., `/this-page-does-not-exist/`) to confirm the custom `404.html` error page renders (`DEBUG = False`).

---

## Local Setup & Running Automated Tests

### 1. Clone & Create Virtual Environment
```bash
git clone https://github.com/xoxokitkatxx/KaLocal-Sendin-KateMyriam-G01.git
cd KaLocal-Sendin-KateMyriam-G01
python -m venv venv

# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure `.env` (Local)
Create a `.env` file in the project root *(never commit `.env` to git)*:
```ini
SECRET_KEY=<your-local-secret-key>
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DB_NAME=<your_database_name>
DB_USER=<your_database_user>
DB_PASSWORD=<your_database_password>
DB_HOST=localhost
DB_PORT=5432
```

### 4. Migrate, Seed Locations & Data, Collect Static Files, and Run
```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_data
python manage.py runserver
```
Open `http://127.0.0.1:8000/`. *(Note: `seed_data` requires `Location` records in the database; see `accounts/management/commands/seed_data.py`.)*

### 5. Run the Automated Test Suite (**46 Tests**)
Tests cover all 7 suites in `accounts/tests.py`:
`DashboardTests`, `ProductCatalogHardeningTests`, `CommunityFeedTests`, `DirectMessagingTests`, `NoCacheAuthenticatedMiddlewareTests`, `NearbyVendorGeoTests`, and `NearbyVendorsEndpointTests`.

```bash
python manage.py test
```

*(If running against Supabase Session Pooler and encountering database teardown locks, pass `--keepdb`:)*
```bash
python manage.py test --keepdb
```
