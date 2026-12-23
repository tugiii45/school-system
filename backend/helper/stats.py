from .models import Question


def worries_waiting(user):
    """How many worrying messages nobody has followed up yet, for the dashboard."""
    return Question.worries_for(user).filter(followed_up_at__isnull=True).count()
