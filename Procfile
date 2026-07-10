web: python manage.py migrate --noinput && python manage.py seed_admin && python manage.py collectstatic --noinput && gunicorn config.wsgi --bind 0.0.0.0:$PORT
worker: python manage.py procrastinate worker
