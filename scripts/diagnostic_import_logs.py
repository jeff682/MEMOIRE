#!/usr/bin/env python
"""Diagnostic complet des logs d'import CSV/API."""
import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
django.setup()

from django.db.models import Count, Sum, Q, Avg
from catalogue.models import APIImportLog, Work
from userprofile.models import CustomUser
from django.utils import timezone
from datetime import timedelta


def global_stats():
    """Statistiques globales."""
    total_logs = APIImportLog.objects.count()
    success = APIImportLog.objects.filter(status='success').count()
    errors = APIImportLog.objects.filter(status='error').count()
    partial = APIImportLog.objects.filter(status='partial').count()

    total_imported = APIImportLog.objects.aggregate(s=Sum('records_imported'))['s'] or 0
    total_failed = APIImportLog.objects.aggregate(s=Sum('records_failed'))['s'] or 0

    success_rate = round((success / total_logs) * 100, 1) if total_logs else 0

    print("=" * 60)
    print("📊 DIAGNOSTIC GLOBAL DES IMPORTS")
    print("=" * 60)
    print(f"Total d'opérations d'import : {total_logs}")
    print(f"  ✅ Succès                  : {success} ({success_rate}%)")
    print(f"  ⚠️  Partiels               : {partial}")
    print(f"  ❌ Erreurs                : {errors}")
    print(f"\nTotal enregistrements :")
    print(f"  📥 Importés             : {total_imported}")
    print(f"  🚫 Échecs              : {total_failed}")
    print(f"  📊 Taux de réussite     : {round((total_imported / max(total_imported + total_failed, 1)) * 100, 1)}%")

    stats = {
        'total_logs': total_logs,
        'success': success,
        'partial': partial,
        'errors': errors,
        'total_imported': total_imported,
        'total_failed': total_failed,
        'success_rate': success_rate,
    }
    return stats


def by_type():
    """Répartition par type."""
    print("\n" + "=" * 60)
    print("📁 RÉPARTITION PAR TYPE")
    print("=" * 60)

    by_type_qs = APIImportLog.objects.values('import_type').annotate(
        count=Count('id'),
        imported=Sum('records_imported'),
        failed=Sum('records_failed'),
    )

    for t in by_type_qs:
        label = {'csv': 'CSV', 'api': 'API'}.get(t['import_type'], t['import_type'])
        pct = round((t['imported'] or 0) / max((t['imported'] or 0) + (t['failed'] or 0), 1) * 100, 1)
        print(f"\n  📄 {label} : {t['count']} import(s)")
        print(f"     Importés : {t['imported'] or 0}  |  Échecs : {t['failed'] or 0}  |  Taux : {pct}%")


def by_user():
    """Top utilisateurs."""
    print("\n" + "=" * 60)
    print("👤 PAR UTILISATEUR (top 10)")
    print("=" * 60)

    by_user_qs = APIImportLog.objects.values('performed_by__username').annotate(
        count=Count('id'),
        imported=Sum('records_imported'),
        failed=Sum('records_failed'),
    ).order_by('-count')[:10]

    fmt = f"{'User':<20} {'Ops':<6} {'Importés':<12} {'Échecs':<8}"
    print(fmt)
    print("-" * 50)
    for u in by_user_qs:
        username = u['performed_by__username'] or 'inconnu'
        print(f"{username:<20} {u['count']:<6} {u['imported'] or 0:<12} {u['failed'] or 0:<8}")


def by_day(days=30):
    """Par jour."""
    print("\n" + "=" * 60)
    print(f"📅 DERNIERS {days} JOURS")
    print("=" * 60)

    cutoff = timezone.now() - timedelta(days=days)
    daily = APIImportLog.objects.filter(created_at__gte=cutoff).extra(
        select={'day': "date(created_at)"}
    ).values('day').annotate(
        count=Count('id'),
        imported=Sum('records_imported'),
    ).order_by('day')

    fmt = f"{'Date':<14} {'Ops':<6} {'Importés':<12}"
    print(fmt)
    print("-" * 35)
    for d in daily:
        print(f"{str(d['day']):<14} {d['count']:<6} {d['imported'] or 0:<12}")


def error_logs(limit=20):
    """Détail des logs en erreur."""
    print("\n" + "=" * 60)
    print(f"❌ LOGS EN ERREUR (derniers {limit})")
    print("=" * 60)

    error_logs_qs = APIImportLog.objects.filter(status='error').order_by('-created_at')[:limit]
    if not error_logs_qs:
        print("  ✅ Aucune erreur !")
        return

    for log in error_logs_qs:
        print(f"\n  [{log.id}] {log.get_import_type_display()} par {log.performed_by.username}")
        print(f"      Date : {log.created_at.strftime('%d/%m/%Y %H:%M')}")
        print(f"      Fichier : {log.file_name or 'N/A'}")
        print(f"      Message : {(log.error_message or 'Non spécifié')[:120]}")


def partial_logs(limit=20):
    """Détail des logs partiels."""
    print("\n" + "=" * 60)
    print(f"⚠️  LOGS PARTIELS (derniers {limit})")
    print("=" * 60)

    partial = APIImportLog.objects.filter(status='partial').order_by('-created_at')[:limit]
    if not partial:
        print("  ✅ Aucun import partiel !")
        return

    for log in partial:
        pct = round((log.records_imported / max(log.records_imported + log.records_failed, 1)) * 100, 1)
        print(f"\n  [{log.id}] {log.get_import_type_display()} par {log.performed_by.username}")
        print(f"      Date : {log.created_at.strftime('%d/%m/%Y %H:%M')}")
        print(f"      Importés : {log.records_imported}  |  Échecs : {log.records_failed}  |  Taux : {pct}%")
        print(f"      Fichier : {log.file_name or 'N/A'}")
        if log.error_message:
            print(f"      Message : {log.error_message[:120]}")


def list_all(limit=50):
    """Liste tous les logs récents."""
    print("\n" + "=" * 80)
    print(f"📋 DERNIERS {limit} LOGS")
    print("=" * 80)
    logs = APIImportLog.objects.select_related('performed_by').order_by('-created_at')[:limit]

    fmt = f"{'#':<4} {'Type':<6} {'Par':<15} {'Importés':<10} {'Erreurs':<8} {'Statut':<10} {'Date'}"
    print(fmt)
    print("-" * 80)
    for log in logs:
        status_icon = {'success': '✅', 'error': '❌', 'partial': '⚠️'}.get(log.status, '?')
        print(
            f"{log.id:<4} {log.import_type.upper():<6} "
            f"{str(log.performed_by.username):<15} "
            f"{log.records_imported:<10} {log.records_failed:<8} "
            f"{status_icon:<10} {log.created_at.strftime('%d/%m %H:%M')}"
        )


def full_diagnostic():
    """Diagnostic complet."""
    stats = global_stats()
    by_type()
    by_user()
    by_day()
    error_logs()
    partial_logs()
    list_all()

    print("\n" + "=" * 60)
    print("✅ Diagnostic terminé")
    print("=" * 60)


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'full'
    if mode == 'stats':
        global_stats()
    elif mode == 'errors':
        error_logs()
    elif mode == 'partial':
        partial_logs()
    elif mode == 'type':
        by_type()
    elif mode == 'users':
        by_user()
    elif mode == 'list':
        list_all()
    else:
        full_diagnostic()
