from django.core.management.base import BaseCommand

from calorieapp.models import DailyLog, DailySteps, FoodEntry, Profile, WorkoutEntry


class Command(BaseCommand):
    help = "Create missing DailyLog rows and refresh every log's food, burn and net totals."

    def add_arguments(self, parser):
        parser.add_argument("--user", help="Only this username")

    def handle(self, *args, **options):
        for model in (FoodEntry, WorkoutEntry, DailySteps):
            rows = model.objects.filter(day__isnull=True)
            if options["user"]:
                rows = rows.filter(user__username=options["user"])
            for row in rows.select_related("user"):
                row.save()  # links it to its day's log

        logs = DailyLog.objects.select_related("user")
        if options["user"]:
            logs = logs.filter(user__username=options["user"])
        profiles = {}
        count = 0
        for log in logs:
            if log.user_id not in profiles:
                profiles[log.user_id] = Profile.objects.get_or_create(user=log.user)[0]
            log.recalculate(profile=profiles[log.user_id])
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Recalculated {count} daily logs."))
