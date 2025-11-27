"""
Management command to seed initial data into PostgreSQL database
Usage: python manage.py seed_data
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from store.models import Order, OrderItem


class Command(BaseCommand):
    help = 'Seed initial data into the database'

    def handle(self, *args, **options):
        self.stdout.write('Starting to seed data...')
        
        # Create test users if they don't exist
        test_users = [
            {'username': 'testuser1', 'email': 'test1@example.com'},
            {'username': 'testuser2', 'email': 'test2@example.com'},
        ]
        
        for user_data in test_users:
            user, created = User.objects.get_or_create(
                username=user_data['username'],
                defaults={'email': user_data['email']}
            )
            if created:
                user.set_password('testpass123')
                user.save()
                self.stdout.write(
                    self.style.SUCCESS(f'Created user: {user.username}')
                )
            else:
                self.stdout.write(f'User {user.username} already exists')
        
        # Create sample orders for test users
        users = User.objects.filter(username__in=['testuser1', 'testuser2'])
        
        sample_orders = [
            {
                'user': 'testuser1',
                'status': 'paid',
                'total_amount': 6000.00,
                'items': [
                    {'name': 'Keyboard', 'quantity': 2, 'price': 1200.00},
                    {'name': 'Headphone', 'quantity': 1, 'price': 4000.00},
                ]
            },
            {
                'user': 'testuser1',
                'status': 'paid',
                'total_amount': 800.00,
                'items': [
                    {'name': 'Mouse', 'quantity': 1, 'price': 800.00},
                ]
            },
            {
                'user': 'testuser2',
                'status': 'paid',
                'total_amount': 12000.00,
                'items': [
                    {'name': 'Keyboard', 'quantity': 5, 'price': 1200.00},
                    {'name': 'Headphone', 'quantity': 1, 'price': 4000.00},
                    {'name': 'Mouse', 'quantity': 2, 'price': 800.00},
                ]
            },
        ]
        
        orders_created = 0
        for order_data in sample_orders:
            try:
                user = User.objects.get(username=order_data['user'])
                
                # Check if order already exists (to avoid duplicates)
                existing_order = Order.objects.filter(
                    user=user,
                    total_amount=order_data['total_amount'],
                    status=order_data['status']
                ).first()
                
                if existing_order:
                    self.stdout.write(
                        f'Order for {user.username} with total {order_data["total_amount"]} already exists'
                    )
                    continue
                
                # Create order
                order = Order.objects.create(
                    user=user,
                    status=order_data['status'],
                    total_amount=order_data['total_amount'],
                    stripe_session_id=f'cs_test_seed_{orders_created + 1}'
                )
                
                # Create order items
                for item_data in order_data['items']:
                    OrderItem.objects.create(
                        order=order,
                        product_name=item_data['name'],
                        quantity=item_data['quantity'],
                        price=item_data['price']
                    )
                
                orders_created += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Created order #{order.id} for {user.username} with {len(order_data["items"])} items'
                    )
                )
                
            except User.DoesNotExist:
                self.stdout.write(
                    self.style.WARNING(f'User {order_data["user"]} not found, skipping order')
                )
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error creating order: {str(e)}')
                )
        
        self.stdout.write(
            self.style.SUCCESS(
                f'\nData seeding completed! Created {orders_created} orders.'
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'Total users: {User.objects.count()}'
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'Total orders: {Order.objects.count()}'
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'Total order items: {OrderItem.objects.count()}'
            )
        )


