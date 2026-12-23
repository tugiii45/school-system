from django.db import migrations

# A starting list. The administrator can change it in School Settings.
SUBJECTS = [
    "Agriculture",
    "Creative Arts",
    "English",
    "Integrated Science",
    "Kiswahili",
    "Mathematics",
    "Pre-Technical Studies",
    "Religious Education",
    "Science and Technology",
    "Social Studies",
]


def add_subjects(apps, schema_editor):
    School = apps.get_model("school", "School")
    Subject = apps.get_model("school", "Subject")
    school = School.objects.order_by("id").first() or School.objects.create()
    for name in SUBJECTS:
        Subject.objects.get_or_create(school=school, name=name)


class Migration(migrations.Migration):
    dependencies = [("school", "0002_subjects")]
    operations = [migrations.RunPython(add_subjects, migrations.RunPython.noop)]
