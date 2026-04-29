import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django_q.models import Schedule
from payouts.tasks import retry_stuck_payouts_task

def run():
    if not Schedule.objects.filter(func='payouts.tasks.retry_stuck_payouts_task').exists():
        Schedule.objects.create(
            func='payouts.tasks.retry_stuck_payouts_task',
            schedule_type=Schedule.MINUTES,
            minutes=1,
            repeats=-1
        )
        print("Scheduled retry task.")
    else:
        print("Retry task already scheduled.")

if __name__ == "__main__":
    run()
