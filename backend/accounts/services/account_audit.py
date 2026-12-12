from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType


def record_change(user, event):
    LogEntry.objects.create(user_id=user.pk, content_type=ContentType.objects.get_for_model(user),
                            object_id=str(user.pk), object_repr=f"Account {user.pk}",
                            action_flag=CHANGE, change_message=event)


def signed_in(sender, user, **kwargs):
    record_change(user, "Signed in")


def signed_out(sender, user, **kwargs):
    if user is not None and user.is_authenticated:
        record_change(user, "Signed out")
