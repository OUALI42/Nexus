from django.db import migrations

# Same levels as the sheets : basic, intermediate, premium.
DAILY_QUIZ_GENERATIONS = {"basic": 3, "intermediate": 10, "premium": 30}


def set_daily_quiz_generations(apps, schema_editor):
    # Historical model: never import Plan directly in a migration.
    Plan = apps.get_model("billing", "Plan")
    for code, limit in DAILY_QUIZ_GENERATIONS.items():
        Plan.objects.filter(code=code).update(daily_quiz_generations=limit)


class Migration(migrations.Migration):
    dependencies = [
        ("billing", "0005_plan_daily_quiz_generations"),
    ]

    operations = [
        migrations.RunPython(set_daily_quiz_generations, migrations.RunPython.noop),
    ]
