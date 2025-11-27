from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
import stripe
import requests
import base64
from .forms import CustomUserCreationForm
from .models import Order, OrderItem

# Initialize Stripe with API key from settings
if not settings.STRIPE_SECRET_KEY:
    raise ValueError("STRIPE_SECRET_KEY is not set in environment variables. Please check your .env file.")

stripe.api_key = settings.STRIPE_SECRET_KEY


def landing(request):
    """Landing page with login and register buttons"""
    if request.user.is_authenticated:
        return redirect('index')
    return render(request, 'store/landing.html')


def register_view(request):
    """User registration view"""
    if request.user.is_authenticated:
        return redirect('index')
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            username = form.cleaned_data.get('username')
            messages.success(request, f'Account created successfully for {username}!')
            login(request, user)
            return redirect('index')
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'store/register.html', {'form': form})


def login_view(request):
    """User login view"""
    if request.user.is_authenticated:
        return redirect('index')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {username}!')
            return redirect('index')
        else:
            messages.error(request, 'Invalid username or password.')
    
    return render(request, 'store/login.html')


def logout_view(request):
    """User logout view"""
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('landing')


@login_required
def index(request):
    """Product listing page - main store page"""
    # Fixed products as mentioned in requirements
    products = [
        {
            'id': 1,
            'name': 'Keyboard',
            'price': 1200,
            'description': 'Mechanical gaming keyboard with RGB lighting',
            'image': 'https://images.unsplash.com/photo-1587829741301-dc798b83add3?w=400&h=300&fit=crop'
        },
        {
            'id': 2,
            'name': 'Headphone',
            'price': 4000,
            'description': 'Premium wireless noise-cancelling headphones',
            'image': 'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400&h=300&fit=crop'
        },
        {
            'id': 3,
            'name': 'Mouse',
            'price': 800,
            'description': 'Ergonomic wireless gaming mouse with precision sensor',
            'image': 'https://images.unsplash.com/photo-1527814050087-3793815479db?w=400&h=300&fit=crop'
        },
    ]
    
    # Get user's paid orders with their items
    orders = Order.objects.filter(user=request.user, status='paid').prefetch_related('items')[:10]  # Last 10 orders
    
    context = {
        'products': products,
        'user': request.user,
        'orders': orders,
        'stripe_publishable_key': settings.STRIPE_PUBLISHABLE_KEY
    }
    return render(request, 'store/index.html', context)


@login_required
@require_http_methods(["POST"])
def create_checkout_session(request):
    """Create Stripe checkout session"""
    try:
        # Ensure Stripe API key is set
        api_key = settings.STRIPE_SECRET_KEY
        if not api_key:
            return JsonResponse({
                'error': 'Stripe API key not configured. Please set STRIPE_SECRET_KEY in your .env file.'
            }, status=500)
        
        # Strip whitespace and set API key
        api_key = api_key.strip()
        stripe.api_key = api_key
        
        data = json.loads(request.body)
        items = data.get('items', [])
        
        if not items:
            return JsonResponse({'error': 'No items selected'}, status=400)
        
        # Calculate total amount
        total_amount = sum(item['quantity'] * item['price'] for item in items)
        
        # Create order in database with pending status
        order = Order.objects.create(
            user=request.user,
            status='pending',
            total_amount=total_amount
        )
        
        # Create order items
        for item in items:
            OrderItem.objects.create(
                order=order,
                product_name=item['name'],
                quantity=item['quantity'],
                price=item['price']
            )
        
        # Build line items for Stripe API (using USD to match curl example)
        # Note: Your curl example uses USD, so we'll use USD here
        line_items_data = []
        for item in items:
            line_items_data.append({
                'price_data': {
                    'currency': 'usd',  # Using USD to match your working curl example
                    'product_data': {
                        'name': item['name'],
                    },
                    'unit_amount': int(item['price'] * 100),  # Convert to cents
                },
                'quantity': item['quantity'],
            })
        
        # Get base URL for success and cancel URLs
        base_url = request.build_absolute_uri('/').rstrip('/')
        
        # Use direct API call (matching Postman/curl) since SDK has auth issues
        api_key = settings.STRIPE_SECRET_KEY.strip()
        
        # Prepare data for Stripe API (form-urlencoded format like curl)
        form_data = {
            'mode': 'payment',
            'success_url': f'{base_url}/success/?session_id={{CHECKOUT_SESSION_ID}}',
            'cancel_url': f'{base_url}/cancel/',
        }
        
        # Add line items in the exact format from curl command
        # Using USD currency to match your working curl example
        for idx, item in enumerate(items):
            form_data[f'line_items[{idx}][price_data][currency]'] = 'usd'
            form_data[f'line_items[{idx}][price_data][product_data][name]'] = item['name']
            form_data[f'line_items[{idx}][price_data][unit_amount]'] = str(int(item['price'] * 100))  # Convert to cents
            form_data[f'line_items[{idx}][quantity]'] = str(item['quantity'])
        
        # Add metadata
        form_data['metadata[order_id]'] = str(order.id)
        form_data['metadata[user_id]'] = str(request.user.id)
        
        # Make API call with Basic Auth (exactly like Postman/curl)
        # Use the exact base64 encoding from your curl command
        auth_string = f"{api_key}:"
        encoded_auth = base64.b64encode(auth_string.encode()).decode()
        
        # Debug: Log the auth (remove in production)
        if settings.DEBUG:
            import logging
            logger = logging.getLogger(__name__)
            logger.debug(f"Using API key: {api_key[:10]}... (length: {len(api_key)})")
            logger.debug(f"Auth header: Basic {encoded_auth[:20]}...")
        
        response = requests.post(
            'https://api.stripe.com/v1/checkout/sessions',
            headers={
                'Content-Type': 'application/x-www-form-urlencoded',
                'Authorization': f'Basic {encoded_auth}'
            },
            data=form_data
        )
        
        if response.status_code == 200:
            session_data = response.json()
            session_id = session_data['id']
            checkout_url = session_data['url']
        else:
            # Parse error response
            try:
                error_data = response.json()
                error_message = error_data.get('error', {}).get('message', 'Failed to create checkout session') if isinstance(error_data, dict) else str(error_data)
            except:
                error_message = f'HTTP {response.status_code}: {response.text[:200]}'
                error_data = {}
            
            # If it's an auth error, provide helpful message
            if response.status_code == 401:
                return JsonResponse({
                    'error': f'Stripe authentication failed: {error_message}',
                    'hint': 'Please verify your STRIPE_SECRET_KEY in .env file matches the key from your Stripe dashboard',
                    'status_code': response.status_code
                }, status=401)
            
            return JsonResponse({
                'error': error_message,
                'status_code': response.status_code,
                'details': error_data
            }, status=response.status_code)
        
        # Save Stripe session ID to order
        order.stripe_session_id = session_id
        order.save()
        
        # Return checkout URL
        return JsonResponse({
            'checkout_url': checkout_url,
            'session_id': session_id
        })
        
    except stripe.error.AuthenticationError as e:
        return JsonResponse({
            'error': 'Stripe authentication failed. Please check your API key in .env file.',
            'details': str(e)
        }, status=401)
    except stripe.error.StripeError as e:
        return JsonResponse({
            'error': f'Stripe error: {str(e)}',
            'type': e.__class__.__name__
        }, status=400)
    except Exception as e:
        import traceback
        return JsonResponse({
            'error': f'Server error: {str(e)}',
            'traceback': traceback.format_exc() if settings.DEBUG else None
        }, status=500)


@login_required
def success(request):
    """Payment success page"""
    session_id = request.GET.get('session_id')
    
    if session_id:
        try:
            # Retrieve the checkout session
            session = stripe.checkout.Session.retrieve(session_id)
            
            # Find and update order
            order = Order.objects.get(stripe_session_id=session_id)
            if order.status == 'pending':
                order.status = 'paid'
                order.save()
            
            context = {
                'session': session,
                'order': order
            }
            return render(request, 'store/success.html', context)
        except Order.DoesNotExist:
            messages.error(request, 'Order not found.')
        except Exception as e:
            messages.error(request, f'Error: {str(e)}')
    
    return render(request, 'store/success.html')


@login_required
def cancel(request):
    """Payment cancel page"""
    return render(request, 'store/cancel.html')
