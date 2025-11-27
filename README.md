# Stripe Store - Django Application

A Django e-commerce application integrated with Stripe for payment processing.

## Quick Start (Docker)

1. **Create `.env` file**:
   ```bash
   cp env.example .env
   ```
   Then edit `.env` and add your Stripe API keys (see [Environment Variables section](#4-setuprun-steps) below).

2. **Build and start containers**:
   ```bash
   docker-compose up --build
   ```

3. **Access the application**:
   - Web app: http://localhost:8000
   - Admin panel: http://localhost:8000/admin
     - Username: `admin`
     - Password: `admin123`

For detailed Docker setup instructions, see [Docker Setup Guide](#docker-setup-guide) below.

---

# Implementation Details

This section covers the key implementation decisions and architecture of the Stripe Store application.

## 1. Your Assumptions (Since the Spec is Intentionally Sparse)

### Product Management
- Products are fixed/hardcoded in the application (Keyboard ₹1200, Headphone ₹4000, Mouse ₹800)
- Products don't need a separate Product model since they're static
- Product prices are stored in the OrderItem model at the time of purchase to maintain price history

### User Flow
- Users must register/login before accessing the store
- After successful registration or login, users are redirected to the product listing page
- Cart functionality is simplified - users can add items directly to checkout
- Each order can contain multiple items (OrderItem model supports this)

### Payment Flow
- Using Stripe Checkout Sessions (indicated by `stripe_session_id` field in Order model)
- Orders are created with 'pending' status before redirecting to Stripe
- Order status is updated via webhook after payment confirmation
- Failed payments are tracked with 'failed' status

### Security & State Management
- Each Stripe session ID is unique (enforced at database level)
- Orders are tied to authenticated users
- Webhook verification ensures only legitimate Stripe events update orders

---

## 2. Flow Chosen (Checkout vs Payment Intents) & Why

### Chosen: **Stripe Checkout Sessions**

**Why Checkout Sessions over Payment Intents:**

1. **Simplicity**: Checkout Sessions handle the entire payment UI, redirect flow, and customer collection automatically
2. **Security**: Stripe hosts the payment form, reducing PCI compliance burden
3. **Mobile-Friendly**: Checkout Sessions automatically adapt to mobile devices
4. **International Support**: Built-in support for multiple payment methods and currencies
5. **Less Code**: No need to build custom payment forms or handle card tokenization
6. **Better UX**: Stripe's optimized checkout flow has higher conversion rates

**Implementation Approach:**
- Create a Checkout Session when user clicks "Add to Cart" or proceeds to checkout
- Store the `session_id` in the Order model before redirecting
- Use webhooks to update order status when payment succeeds/fails
- Redirect users back to success/cancel pages after payment

**Alternative Considered: Payment Intents**
- Would require building custom payment forms
- More complex state management
- Better for embedded payments, but overkill for this use case
- Requires more frontend JavaScript and security considerations

---

## 3. How You Avoid Double Charge / Inconsistent State

### Database-Level Constraints
- `stripe_session_id` has `unique=True` constraint - prevents duplicate sessions for the same order
- Order status transitions are controlled (pending → paid/failed)

### Idempotency Keys
- Use Stripe's idempotency keys when creating checkout sessions
- Ensures that retrying a failed request doesn't create duplicate charges

### Webhook Verification
- Verify webhook signatures from Stripe to ensure events are legitimate
- Only process webhook events once (check if order status already updated)
- Use webhook event IDs to prevent duplicate processing

### Order State Management
```python
# Pseudo-code flow:
1. User adds items to cart
2. Create Order with status='pending' and calculate total
3. Create Stripe Checkout Session with order metadata
4. Store session_id in Order (unique constraint prevents duplicates)
5. Redirect to Stripe Checkout
6. Webhook receives payment_intent.succeeded event
7. Verify webhook signature
8. Check if order status is still 'pending' (prevents double processing)
9. Update order status to 'paid' atomically
10. Create OrderItem records
```

### Transaction Safety
- Use database transactions when creating orders and checkout sessions
- If Stripe session creation fails, rollback order creation
- Atomic updates when processing webhooks

### Race Condition Prevention
- Use `select_for_update()` when checking/updating order status in webhooks
- Check order status before updating to prevent concurrent webhook processing

---

## 4. Setup/Run Steps

### Prerequisites
- Python 3.8+
- Django 5.2+
- Stripe account (get API keys from https://dashboard.stripe.com)

### Installation Steps

1. **Clone/Navigate to project directory**
   ```bash
   cd Stripe_store
   ```

2. **Create virtual environment (recommended)**
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # Linux/Mac
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install django stripe python-dotenv
   ```

4. **Create `.env` file** (see `.env.example` below)

5. **Run migrations**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. **Create superuser (optional, for admin access)**
   ```bash
   python manage.py createsuperuser
   ```

7. **Run development server**
   ```bash
   python manage.py runserver
   ```

8. **Access the application**
   - Landing page: http://127.0.0.1:8000/
   - Admin panel: http://127.0.0.1:8000/admin/

9. **Setup Stripe Webhook** (for production)
   - Go to Stripe Dashboard → Developers → Webhooks
   - Add endpoint: `https://yourdomain.com/webhooks/stripe/`
   - Select events: `checkout.session.completed`, `payment_intent.succeeded`, `payment_intent.payment_failed`
   - Copy webhook signing secret to `.env` file

### Environment Variables (.env.example)

```env
# Stripe API Keys
# Get these from: https://dashboard.stripe.com/apikeys
STRIPE_PUBLISHABLE_KEY=pk_test_51...
STRIPE_SECRET_KEY=sk_test_51...
STRIPE_WEBHOOK_SECRET=whsec_...

# Django Settings (optional)
DEBUG=True
SECRET_KEY=your-secret-key-here

# Database (optional, defaults to SQLite)
# DATABASE_URL=postgresql://user:password@localhost/dbname
```

### Required Stripe Events for Webhooks
- `checkout.session.completed` - When payment is successful
- `payment_intent.succeeded` - Alternative success event
- `payment_intent.payment_failed` - When payment fails

---

## 5. Notes on Code Quality & Logic

### Architecture Decisions

**Models:**
- `BaseModel` abstract class provides `created_at` and `updated_at` timestamps for all models
- `Order` model tracks payment state with status field and Stripe session ID
- `OrderItem` stores product details at time of purchase (price snapshot) for historical accuracy
- Foreign key relationships ensure data integrity (CASCADE deletes)

**Views:**
- Separation of concerns: authentication views separate from store views
- `@login_required` decorator protects store pages
- Redirect logic prevents authenticated users from accessing login/register pages
- Messages framework provides user feedback

**Forms:**
- Custom `UserCreationForm` with enhanced validation
- Client-side and server-side validation
- Helpful error messages and field descriptions
- Bootstrap-compatible CSS classes for styling

**Templates:**
- Modern, responsive design with CSS Grid and Flexbox
- Gradient backgrounds and smooth animations
- Mobile-first approach with media queries
- Semantic HTML structure
- Accessible form labels and inputs

### Code Quality Features

1. **Error Handling**
   - Try-except blocks for Stripe API calls
   - Graceful error messages to users
   - Logging for debugging (to be implemented)

2. **Security**
   - CSRF protection on all forms
   - User authentication required for store access
   - SQL injection prevention (Django ORM)
   - XSS prevention (Django template auto-escaping)

3. **Maintainability**
   - Clear function and variable names
   - Docstrings on views
   - Consistent code formatting
   - Modular structure (separate apps, templates, static files)

4. **Scalability Considerations**
   - Products currently hardcoded but can easily be moved to database
   - Order model supports multiple items per order
   - Ready for cart functionality expansion
   - Webhook endpoint designed for async processing

### Future Enhancements (Not Yet Implemented)

1. **Stripe Integration** (To be implemented)
   - Checkout session creation
   - Webhook handler for payment events
   - Success/cancel pages
   - Cart management

2. **Additional Features**
   - Order history page
   - Email notifications
   - Inventory management (if products move to database)
   - Discount codes
   - User profiles

3. **Testing**
   - Unit tests for models
   - Integration tests for views
   - Stripe webhook testing with Stripe CLI

### Known Limitations

- Products are hardcoded (not in database)
- No cart persistence (session-based cart needed)
- No inventory tracking
- Webhook endpoint not yet implemented
- No email notifications
- Static file serving configured but no custom CSS/JS files yet

---

## Implementation Status

✅ **Completed:**
- User authentication (register, login, logout)
- Product listing page with 3 fixed products
- Order and OrderItem models
- Admin interface for orders
- Beautiful, responsive UI templates
- URL routing and view structure

⏳ **Pending:**
- Stripe Checkout Session creation
- Webhook handler for payment events
- Cart functionality
- Success/cancel pages
- Environment variable configuration
- Requirements.txt file

---

# Docker Setup Guide

## Prerequisites

- Docker Desktop installed (for Windows/Mac) or Docker Engine (for Linux)
- Docker Compose (usually included with Docker Desktop)

## Database Setup

PostgreSQL is automatically configured and will:
- Create database `stripe_store`
- Run migrations on startup
- Create admin superuser

## Seed Sample Data

To insert sample orders and users into PostgreSQL:

```bash
docker-compose exec web python manage.py seed_data
```

This will create:
- 2 test users (testuser1, testuser2)
- 3 sample paid orders with items

## Useful Commands

### Start containers
```bash
docker-compose up
```

### Start in background
```bash
docker-compose up -d
```

### Stop containers
```bash
docker-compose down
```

### View logs
```bash
docker-compose logs -f web
```

### Run Django commands
```bash
docker-compose exec web python manage.py <command>
```

### Access Django shell
```bash
docker-compose exec web python manage.py shell
```

### Access PostgreSQL
```bash
docker-compose exec db psql -U stripe_user -d stripe_store
```

### Reset database (WARNING: deletes all data)
```bash
docker-compose down -v
docker-compose up --build
```

## Database Configuration

The database settings are automatically configured when running in Docker:
- **Host**: `db` (service name)
- **Database**: `stripe_store`
- **User**: `stripe_user`
- **Password**: `stripe_password`
- **Port**: `5432`

For local development without Docker, the app will use SQLite by default.

## Troubleshooting

### Port already in use
If port 8000 or 5432 is already in use, modify `docker-compose.yml`:
```yaml
ports:
  - "8001:8000"  # Change 8001 to any available port
```

### Database connection errors
Make sure the `db` service is healthy:
```bash
docker-compose ps
```

### Reset everything
```bash
docker-compose down -v
docker-compose up --build
```

## Production Notes

For production:
1. Change database passwords in `docker-compose.yml`
2. Set `DEBUG=False` in `.env`
3. Use a proper secret key
4. Configure proper static file serving
5. Use environment variables for sensitive data
