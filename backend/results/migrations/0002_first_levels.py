from django.db import migrations

# The 4 levels, with KNEC's ranges to start from. Change them in School Settings.
LEVELS = [
    (1, "EE", "Exceeding Expectation", 75),
    (2, "ME", "Meeting Expectation", 41),
    (3, "AE", "Approaching Expectation", 21),
    (4, "BE", "Below Expectation", 0),
]


def add_levels(apps, schema_editor):
    School = apps.get_model("school", "School")
    Level = apps.get_model("results", "Level")
    school = School.objects.order_by("id").first() or School.objects.create()
    for position, code, name, min_percent in LEVELS:
        Level.objects.get_or_create(
            school=school, position=position,
            defaults={"code": code, "name": name, "min_percent": min_percent},
        )


class Migration(migrations.Migration):
    dependencies = [("results", "0001_initial"), ("school", "0003_first_subjects")]
    operations = [migrations.RunPython(add_levels, migrations.RunPython.noop)]
