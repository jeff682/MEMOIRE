#!/usr/bin/env python
"""Script de diagnostic pour les clés API."""
import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
django.setup()

from catalogue.models import APIKey


def check_api_key(api_key=None, name=None):
    """Diagnostique complet d'une clé API."""
    if api_key:
        try:
            key = APIKey.objects.get(key=api_key)
        except APIKey.DoesNotExist:
            print("❌ Clé API invalide")
            return None
    elif name:
        try:
            key = APIKey.objects.get(name=name)
        except APIKey.DoesNotExist:
            print(f"❌ Aucune clé nommée '{name}'")
            return None
    else:
        key = None

    if key is None:
        print("Usage: python check_api_key.py [api_key|name]")
        return None

    print("=" * 60)
    print(f"🔑 Clé: {key.name}")
    print("=" * 60)
    print(f"Utilisateur: {key.user.username}")
    print(f"Statut: {'✅ Actif' if key.is_active else '❌ Inactif'}")
    print(f"Valide: {'✅ Oui' if key.is_valid else '❌ Non'}")
    if key.is_expired:
        print("  ⚠️ Expirée!")
    if key.is_rate_limited:
        print("  ⚠️ Limite de requêtes atteinte!")
    print("-" * 60)
    print(" PERMISSIONS:")
    print(f"    Lecture: {'✅' if key.can_read else '❌'}")
    print(f"     Écriture: {'✅' if key.can_write else '❌'}")
    print(f"     Suppression: {'✅' if key.can_delete else '❌'}")
    print(f"    Gestion utilisateurs: {'✅' if key.can_manage_users else '❌'}")
    print(f"    Gestion œuvres: {'✅' if key.can_manage_works else '❌'}")
    print(f"    Gestion critiques: {'✅' if key.can_manage_reviews else '❌'}")
    print("-" * 60)
    print(" STATISTIQUES:")
    print(f"   Requêtes: {key.requests_count}/{key.rate_limit}")
    print(f"   Restantes: {key.rate_limit_remaining}")
    print(f"   Dernière utilisation: {key.last_used_at}")
    print(f"   Créée le: {key.created_at}")
    if key.expires_at:
        print(f"   Expire le: {key.expires_at}")

    return key


def list_all_keys():
    """Liste toutes les clés API."""
    keys = APIKey.objects.all()
    if not keys:
        print("Aucune clé API dans la base de données.")
        return

    print("=" * 80)
    print(f"{'Nom':<25} {'User':<15} {'Actif':<8} {'R':<2} {'W':<2} {'D':<2} {'Req':<10} {'Créée'}")
    print("=" * 80)
    for k in keys:
        r = 'Y' if k.can_read else 'N'
        w = 'Y' if k.can_write else 'N'
        d = 'Y' if k.can_delete else 'N'
        active = '✅' if k.is_active else '❌'
        reqs = f"{k.requests_count}/{k.rate_limit}"
        print(f"{k.name:<25} {str(k.user.username):<15} {active:<8} {r:<2} {w:<2} {d:<2} {reqs:<10} {k.created_at.strftime('%d/%m/%Y')}")
    print("=" * 80)
    print(f"Total: {keys.count()} clés")


if __name__ == '__main__':
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == 'list':
            list_all_keys()
        else:
            check_api_key(api_key=arg) or check_api_key(name=arg)
    else:
        list_all_keys()
