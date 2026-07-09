import django, os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from django.conf import settings
from pathlib import Path

print("=== CONFIG ===")
print(f"DEBUG: {settings.DEBUG}")
print(f"CSRF_COOKIE_SECURE: {settings.CSRF_COOKIE_SECURE}")
print(f"SESSION_COOKIE_SECURE: {settings.SESSION_COOKIE_SECURE}")
print(f"CSRF middleware: {any('CsrfViewMiddleware' in m for m in settings.MIDDLEWARE)}")
print(f"DB ENGINE: {settings.DATABASES['default']['ENGINE']}")
print(f"DB NAME: {settings.DATABASES['default']['NAME']}")

print("\n=== FORMULAIRES POST SANS csrf_token ===")
template_dir = Path('template')
issues = []
for html_file in template_dir.rglob('*.html'):
    try:
        content = html_file.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        continue
    content_lower = content.lower()
    has_post_form = ('method="post"' in content_lower or "method='post'" in content_lower)
    if has_post_form and 'csrf_token' not in content:
        issues.append(str(html_file))

for f in issues:
    print(f"  MANQUANT: {f}")
if not issues:
    print("  OK - Tous les formulaires POST ont csrf_token")

print("\n=== URLs URLS URLS ===")
from django.urls import reverse
tests = [
    ('core:home', []),
    ('userprofile:login', []),
    ('userprofile:dashboard', []),
    ('blog:list', []),
    ('catalogue:list', []),
]
for name, args in tests:
    try:
        url = reverse(name, args=args)
        print(f"  OK: {name} -> {url}")
    except Exception as e:
        print(f"  ERREUR: {name} -> {e}")

print("\n=== MODELES & MIGRATIONS ===")
from django.db import connection
with connection.cursor() as cursor:
    cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
    tables = [row[0] for row in cursor.fetchall()]
print(f"  Tables en BDD: {len(tables)}")
expected = ['auth_user', 'catalogue_work', 'catalogue_comment', 'userprofile_customuser', 'blog_blogpost']
for t in expected:
    status = "OK" if t in tables else "MANQUANT"
    print(f"  {status}: {t}")

print("\n=== UTILISATEURS DE TEST ===")
from userprofile.models import CustomUser
for username in ['admin', 'jeffjunior2']:
    try:
        u = CustomUser.objects.get(username=username)
        print(f"  OK: {username} | role={u.role} | staff={u.is_staff} | active={u.is_active}")
    except CustomUser.DoesNotExist:
        print(f"  MANQUANT: {username}")

print("\n=== CATEGORIES ===")
from catalogue.models import Category
cats = Category.objects.filter(is_active=True)
print(f"  Catégories actives: {cats.count()}")
for c in cats[:5]:
    print(f"    - {c.name} (slug={c.slug})")

print("\n=== DONE ===")
