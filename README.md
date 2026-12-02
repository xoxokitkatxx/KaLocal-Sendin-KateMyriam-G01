# KaLocal

KaLocal is a web-based local product directory and community platform for barangays in Cebu City. It empowers residents to discover fresh goods, cooked food, home services, and trusted sari-sari stores right in their own neighborhood, while giving local vendors and consumers a shared barangay discussion board.

## Current State of the Project

This repository reflects the latest increment of KaLocal—combining the **Phase 3 Hardening**, the **KaLocal Filipino-Themed UI Refresh**, and the **Community Feed Core Feature (SDD F-05)**:

- **Community Feed (SDD F-05):** Authenticated Vendors and Consumers can create, read, filter, edit, and delete public requests, inquiries, and barangay market updates backed by the `community_posts` PostgreSQL table (`CommunityPost`). Includes sidebar filters (`All Posts`, `My Barangay`, `Vendors`, Barangay dropdown), server-side validation (`CommunityPostForm` rejecting blank/whitespace and >1,000-character posts), server-side author binding, ownership checks (`404` for non-owners), and POST-only deletion with confirmation.
- **Product Catalog Management (SDD F-02):** Hardened Vendor CRUD (`Create`, `Read`, `Update`, `Delete`) enforcing `price > 0` (BR-04), `VENDOR`-only access (BR-05), strict ownership checks (`get_object_or_404`), `transaction.atomic()` saves, and optional product images with a banig-striped placeholder fallback.
- **Interactive Dashboard Search & Filters:** Working text search (`q`), barangay selector (`location`), category filters (`FOOD`, `PRODUCE`, `GROCERY`, `SERVICES`), min/max price range, freshness (`today` / `3days`), active listings toggle, and one-time browser geolocation (`navigator.geolocation.getCurrentPosition`, no background tracking per SDD Section 1.6).
- **KaLocal Filipino-Themed UI Refresh:** Sticky translucent top navigation bar (`Home`, `Community Feed`, `Chatbox`, `Top Vendors`), two-column sticky sidebar layout (`base_app.html` / `base_public.html`), custom `kl-*` CSS design tokens (`accounts/static/css/kalocal.css`), Google Fonts (`Lobster` and `Nunito`), responsive breakpoints (`900px` and `760px`), and visible keyboard focus states.
- **Upcoming Feature UI Previews:** Login-required **Chatbox** (`/chat/`, `chat:inbox`) and **Top Vendors** (`/vendors/top/`, `vendors:top`) pages rendered with clearly marked `"Sample data"` badges, slated for PostgreSQL backend integration in the Final Increment (SDD F-04 and F-06).
- **Security & Access Control:** `@login_required` on protected views, view-level role and ownership checks, `@require_POST` logout and account deletion, CSRF tokens on every POST form, `select_related()` query optimization, custom `404`/`500` error pages, and `.env` secret isolation.
- **Automated Testing:** **20 passing Django tests** in `accounts/tests.py` (`DashboardTests`, `ProductCatalogHardeningTests`, and `CommunityFeedTests`).

## Core Features

### 1. Community Feed (SDD F-05)
A shared barangay discussion board stored in PostgreSQL (`community_posts`):
- **Create:** Vendors and Consumers publish market updates, stock announcements, or product inquiries from the composer card.
- **Read & Filter:** Browse the live feed filtered by **All Posts**, **My Barangay**, **Vendors**, or any Cebu City barangay.
- **Update:** Post authors can edit their own posts at `/community/edit/<pk>/`.
- **Delete:** Post authors can permanently remove their own posts via POST confirmation at `/community/delete/<pk>/`.

### 2. Product Catalog Management (SDD F-02)
A localized product directory stored in PostgreSQL (`products`), linked directly to the vendor's assigned barangay:
- **Create:** Vendors add new product listings with names, prices, categories, descriptions, and optional images.
- **Read:** Products render on the Vendor's management dashboard and the Consumer's barangay directory with search and filter controls.
- **Update:** Vendors edit their own existing product listings.
- **Delete:** Vendors remove products from their catalog through a confirmation step.

## User Roles

1. **Local Vendor / Merchant (`VENDOR`):** Can create, read, update, and delete their own product listings; publish, filter, edit, and delete their own Community Feed posts; manage their profile (with locked role); delete their own account; and preview Chatbox and Top Vendors.
2. **Consumer (`CONSUMER`):** Can browse and filter active product listings across Cebu City barangays using search, category, price, and freshness filters; publish, filter, edit, and delete their own Community Feed posts; manage their profile (with locked role); delete their own account; and preview Chatbox and Top Vendors.

## Key Application Routes

| Module | URL Path | Route Name | Access |
| --- | --- | --- | --- |
| Account Auth | `/accounts/register/`, `/accounts/login/`, `/accounts/logout/` | `register`, `login`, `logout` | Public (`logout` is POST-only) |
| Profile | `/accounts/profile/`, `/accounts/delete-account/` | `profile`, `delete_account` | Authenticated (`request.user` only) |
| Dashboards | `/accounts/dashboard/`, `/accounts/dashboard/vendor/`, `/accounts/dashboard/consumer/` | `dashboard`, `vendor_dashboard`, `consumer_dashboard` | Authenticated (role-routed) |
| Product CRUD | `/accounts/dashboard/vendor/product/add/`, `edit/<pk>/`, `delete/<pk>/` | `product_create`, `product_update`, `product_delete` | `VENDOR` only (owner-checked) |
| Community Feed CRUD | `/community/`, `/community/edit/<pk>/`, `/community/delete/<pk>/` | `community:feed`, `community:post_update`, `community:post_delete` | Authenticated (edit/delete author-checked) |
| UI Previews | `/chat/`, `/vendors/top/` | `chat:inbox`, `vendors:top` | Authenticated (sample data placeholders) |

## Technology Stack

- **Backend & Frontend:** Full-Stack Django 6.1.3 (Django Templates with `templates/base_public.html`, `templates/base_app.html`, and `templates/includes/`)
- **Database:** PostgreSQL (Configured via `.env` for Supabase or local PostgreSQL)
- **Styling & Fonts:** Plain custom CSS (`accounts/static/css/kalocal.css` with `kl-*` design tokens) + Google Fonts (`Lobster` & `Nunito`)
- **Language:** Python 3.12+

## Local Setup Instructions

Follow these steps to run the KaLocal project on your local machine:

### 1. Clone the Repository

```bash
git clone https://github.com/xoxokitkatxx/KaLocal-Sendin-KateMyriam-G01.git
cd KaLocal-Sendin-KateMyriam-G01
```

### 2. Set Up the Virtual Environment

Create and activate an isolated Python environment:

```bash
python -m venv venv

# Windows:
.\venv\Scripts\Activate.ps1
# Mac/Linux:
source venv/bin/activate
```

### 3. Install Dependencies

Install all required packages from the `requirements.txt` file:

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

This project uses PostgreSQL and requires connection details to run. It defaults to a local PostgreSQL connection but can be easily pointed to a remote host like Supabase.

1. Create a new file in the root folder named `.env`.
2. Configure your database by providing the following `DB_*` environment variables:

```ini
SECRET_KEY=your-django-secret-key
DEBUG=True

# PostgreSQL Connection Variables
DB_NAME=your_database_name
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=localhost # Or your Supabase host URL
DB_PORT=5432
```

*(Note: Never commit your `.env` file to version control).*

### 5. Run Database Migrations

Apply the schema (including `locations`, `user_profiles`, `products`, and `community_posts`) to your PostgreSQL database:

```bash
python manage.py migrate
```

### 6. Add Locations and Seed Mock Data

The seeding script requires existing barangays in the database to attach vendors and products to.

1. **Add Barangays:** Start the server, create a superuser (`python manage.py createsuperuser`), and log in to the Django Admin panel to manually create a few `Location` records (e.g., "Apas", "Lahug").
2. **Seed Data:** Once locations exist, run the seeding script:

```bash
python manage.py seed_data
```

*Note: This command generates mock vendors and products for **existing** locations. If the database has no locations, the script will exit with an error. For the new vendor accounts automatically created by this command, you can log in using the generated username (e.g., `vendor_apas`) and the password `KalocalVendor123!`. This password does not apply to any previously existing user accounts.*

### 7. Run the Development Server

Start the local Django server:

```bash
python manage.py runserver
```

Open your browser and navigate to `http://127.0.0.1:8000/` to access the application.

### 8. Running Automated Tests

To run the Django test suite (20 tests across `DashboardTests`, `ProductCatalogHardeningTests`, and `CommunityFeedTests`):

```bash
python manage.py test
```

*(Note: If you are connected to Supabase's Session Pooler and encounter a database teardown lock, run the tests with `--keepdb` instead:)*

```bash
python manage.py test --keepdb
```
