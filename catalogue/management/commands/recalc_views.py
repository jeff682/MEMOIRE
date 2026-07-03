from django.core.management.base import BaseCommand
from catalogue.models import Work, WorkView


class Command(BaseCommand):
    help = "Recalcule les compteurs de vues et téléchargements à partir des données réelles."

    def handle(self, *args, **options):
        works = Work.objects.all()
        updated = 0
        for work in works:
            real_views = WorkView.objects.filter(work=work).count()
            if work.views_count != real_views:
                work.views_count = real_views
                work.save(update_fields=['views_count'])
                updated += 1
        self.stdout.write(self.style.SUCCESS(f"Vues recalculées pour {updated} œuvre(s)."))
