from django.core.management.base import BaseCommand
from django.utils import timezone
from assessments.models import QuizAttempt
from assessments.quiz_attempt_service import finalize_expired_attempt

class Command(BaseCommand):
    help = "Finalize overdue in-progress quiz attempts using saved answers."

    def handle(self, *args, **options):
        ids = QuizAttempt.objects.filter(status=QuizAttempt.Status.IN_PROGRESS, expires_at__lte=timezone.now()).values_list("pk", flat=True)
        for attempt_id in ids.iterator(chunk_size=200):
            finalize_expired_attempt(attempt_id)
        self.stdout.write(self.style.SUCCESS("Expired quiz processing finished."))
