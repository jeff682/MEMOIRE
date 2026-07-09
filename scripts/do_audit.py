#!/usr/bin/env python
"""Audit script - run via: .venv\Scripts\python scripts/do_audit.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

import django
django.setup()

from pathlib import Path
from django.conf import settings

SEP = "=" * 50

# ── CONFIG ────────────────────────────────────────────
print(SEP)
print("CONFIG")
print(SEP)
print(f"  DEBUG                : {settings.DEBUG}")
print(f"  CSRF_COOKIE_SECURE   : {settings.CSRF_COOKIE_SECURE}")
print(f"  SESSION_COOKIE_SECURE: {settings.SESSION_COOKIE_SECURE}")
print(f"  CSRF middleware      : {any('CsrfViewMiddleware' in m for m in settings.MIDDLEWARE)}")
print(f"  DB ENGINE            : {settings.DATABASES['default']['ENGINE']}")
print(f"  DB NAME              : {settings.DATABASES['default']['NAME']}")

# ── CSRF - formulaires POST ────────────────────────────
print(SEP)
print("FORMULAIRES POST SANS csrf_token")
print(SEP)
template_dir = Path("template")
csrf_issues = []
for html_file in template_dir.rglob("*.html"):
    try:
        content = html_file.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        continue
    cl = content.lower()
    has_post = 'method="post"' in cl or "method='post'" in cl
    if has_post and "csrf_token" not in content:
        csrf_issues.append(str(html_file))

if csrf_issues:
    for f in csrf_issues:
        print(f"  MANQUANT: {f}")
else:
    print("  OK - Tous les formulaires POST ont csrf_token")

# ── URLs ───────────────────────────────────────────────
print(SEP)
print("URLS")
print(SEP)
from django.urls import reverse, NoReverseMatch
url_tests = [
    "core:home", "userprofile:login", "userprofile:register",
    "userprofile:dashboard", "blog:list", "catalogue:list",
    "catalogue:domain_list", "core:cgu", "core:privacy_policy",
    "core:moderation_charter",
]
for name in url_tests:
    try:
        print(f"  OK : {name:40s} -> {reverse(name)}")
    except NoReverseMatch as e:
        print(f"  ERR: {name:40s} -> {e}")

# ── BDD ────────────────────────────────────────────────
print(SEP)
print("TABLES BASE DE DONNEES")
print(SEP)
from django.db import connection
try:
    with connection.cursor() as cursor:
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
        tables = [r[0] for r in cursor.fetchall()]
    print(f"  Total: {len(tables)} tables")
    for t in ["catalogue_work", "catalogue_comment", "catalogue_category",
              "userprofile_customuser", "blog_blogpost", "catalogue_apikey",
              "catalogue_report", "catalogue_workview"]:
        status = "OK" if t in tables else "MANQUANT"
        print(f"  {status:8s}: {t}")
except Exception as e:
    print(f"  ERREUR connexion BDD: {e}")

# ── UTILISATEURS ──────────────────────────────────────
print(SEP)
print("UTILISATEURS DE TEST")
print(SEP)
from userprofile.models import CustomUser
for uname in ["admin", "jeffjunior2"]:
    try:
        u = CustomUser.objects.get(username=uname)
        print(f"  OK  : {uname:20s} role={u.role:15s} staff={u.is_staff} active={u.is_active}")
    except CustomUser.DoesNotExist:
        print(f"  ABSENT: {uname}")

# ── CATEGORIES ────────────────────────────────────────
print(SEP)
print("CATEGORIES")
print(SEP)
from catalogue.models import Category
cats = Category.objects.filter(is_active=True).order_by("name")
print(f"  Catégories actives: {cats.count()}")
for c in cats:
    print(f"    - {c.name} (slug={c.slug})")

# ── ŒUVRES ────────────────────────────────────────────
print(SEP)
print("OEUVRES")
print(SEP)
from catalogue.models import Work
print(f"  Total          : {Work.objects.count()}")
print(f"  Publiées       : {Work.objects.filter(status='published').count()}")
print(f"  En attente     : {Work.objects.filter(status='pending').count()}")
print(f"  Rejetées       : {Work.objects.filter(status='rejected').count()}")

# ── BLOG ──────────────────────────────────────────────
print(SEP)
print("BLOG")
print(SEP)
try:
    from blog.models import BlogPost
    print(f"  Total posts    : {BlogPost.objects.count()}")
    print(f"  Publiés        : {BlogPost.objects.filter(status='published').count()}")
except Exception as e:
    print(f"  ERREUR: {e}")

# ── IMPORTS MANQUANTS (views/urls) ────────────────────
print(SEP)
print("IMPORTS PYTHON (verif rapide)")
print(SEP)
modules = [
    "blog.views", "blog.forms", "blog.urls",
    "catalogue.api.viewsets", "catalogue.api.serializers",
    "userprofile.views", "userprofile.services",
    "userprofile.decorators", "core.views",
]
for mod in modules:
    try:
        __import__(mod)
        print(f"  OK : {mod}")
    except Exception as e:
        print(f"  ERR: {mod} -> {e}")

print(SEP)
print("AUDIT TERMINE")
print(SEP)
