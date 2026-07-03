#!/usr/bin/env python
"""Debug script to check comments/reviews status."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DJANGO_SETTINGS_MODULE'] = 'core.settings'

import django
django.setup()

from catalogue.models import Comment, Work, Report

print("=== ALL COMMENTS/REVIEWS ===")
for c in Comment.objects.select_related('work', 'author').order_by('-created_at'):
    is_review = 'REVIEW' if c.rating else 'COMMENT'
    work_status = c.work.status if c.work else 'N/A'
    print(f"  {is_review} id={c.id} status={c.status} rating={c.rating} work_status={work_status} author={c.author.username}")

print("\n=== COUNTS ===")
print(f"Total comments: {Comment.objects.count()}")
print(f"Reviews (has rating): {Comment.objects.filter(rating__isnull=False).count()}")
print(f"Pending reviews: {Comment.objects.filter(status='pending', rating__isnull=False).count()}")
print(f"Approved reviews: {Comment.objects.filter(status='approved', rating__isnull=False).count()}")
print(f"Rejected reviews: {Comment.objects.filter(status='rejected', rating__isnull=False).count()}")
print(f"Pending comments (no rating): {Comment.objects.filter(status='pending', rating__isnull=True).count()}")
print(f"Approved comments (no rating): {Comment.objects.filter(status='approved', rating__isnull=True).count()}")

print("\n=== WORKS ===")
for w in Work.objects.all():
    print(f"  id={w.id} status={w.status} title={w.title[:60]}")

print("\n=== REPORTS ===")
for r in Report.objects.select_related('reporter', 'comment__work').order_by('-created_at'):
    print(f"  id={r.id} status={r.status} reason={r.reason} by={r.reporter.username} on_work={r.comment.work.title[:40] if r.comment.work else 'N/A'}")
