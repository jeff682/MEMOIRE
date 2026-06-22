from django.db import models

class UserRole:
    USER = 'user'
    CONTRIBUTOR = 'contributor'
    ADMIN = 'admin'


ROLE_CHOICES = (
    (UserRole.USER, 'Utilisateur inscrit'),
    (UserRole.CONTRIBUTOR, 'Contributeur'),
    (UserRole.ADMIN, 'Administrateur'),
)


CONTRIBUTOR_THRESHOLD = {
    'min_approved_comments': 3,
    'min_approved_reviews': 1,
}