"""Utilitaires transverses (sécurité, sanitisation HTML, etc.)."""
import bleach

# Balises autorisées pour le contenu riche (Quill / éditeurs WYSIWYG)
ALLOWED_TAGS = [
    'p', 'br', 'div', 'span', 'strong', 'b', 'em', 'i', 'u', 's', 'a',
    'ul', 'ol', 'li', 'blockquote', 'pre', 'code', 'h1', 'h2', 'h3', 'h4',
    'h5', 'h6', 'img', 'hr', 'sub', 'sup', 'table', 'thead', 'tbody',
    'tr', 'th', 'td',
]

# Attributs autorisés (bleach filtre automatiquement les schémas dangereux
# comme javascript: sur href/src)
ALLOWED_ATTRS = {
    'a': ['href', 'title', 'target', 'rel'],
    'img': ['src', 'alt', 'title'],
    '*': ['class'],
}


def sanitize_html(value):
    """Nettoie un contenu HTML utilisateur en ne gardant qu'un ensemble sûr
    de balises/attributs. Idempotent et sûr contre le XSS stocké."""
    if not value:
        return value
    return bleach.clean(
        value,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        strip=True,
        strip_comments=True,
    )
