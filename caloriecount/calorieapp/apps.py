from django.apps import AppConfig


class CalorieappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'calorieapp'

    def ready(self):
        from .models import connect_day_signals

        connect_day_signals()
