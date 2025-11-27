#!/bin/bash

# Install netcat if not available (for checking PostgreSQL)
if ! command -v nc &> /dev/null; then
    apt-get update && apt-get install -y netcat-openbsd
fi

# Wait for PostgreSQL to be ready
echo "Waiting for PostgreSQL..."
while ! nc -z db 5432; do
  sleep 0.1
done
echo "PostgreSQL started"

# Run migrations
echo "Running migrations..."
python manage.py migrate --noinput

# Create superuser if it doesn't exist (optional)
echo "Creating superuser if needed..."
python manage.py shell << EOF
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print('Superuser created: admin/admin123')
else:
    print('Superuser already exists')
EOF

# Seed initial data (optional - uncomment if you want sample data)
# echo "Seeding initial data..."
# python manage.py seed_data

# Collect static files (if needed)
python manage.py collectstatic --noinput

# Run the server
exec "$@"
