from django.core.exceptions import ValidationError
import re


def validate_phone(value):
    if value and not re.match(r'^[\d\s\-\+\(\)]+$', value):
        raise ValidationError('Numéro de téléphone invalide.')


def validate_bio(value):
    if value and len(value) > 500:
        raise ValidationError('La biographie ne peut pas dépasser 500 caractères.')