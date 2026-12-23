"""Changes the subject from typed text to a real subject, keeping existing homework."""

import django.db.models.deletion
from django.db import migrations, models


def link_subjects(apps, schema_editor):
    Assignment = apps.get_model("assignments", "Assignment")
    Subject = apps.get_model("school", "Subject")
    for assignment in Assignment.objects.select_related("classroom"):
        school_id = assignment.classroom.school_id
        name = assignment.old_subject.strip()
        subject = Subject.objects.filter(school_id=school_id, name__iexact=name).first()
        assignment.subject = subject or Subject.objects.create(school_id=school_id, name=name)
        assignment.save(update_fields=["subject"])


class Migration(migrations.Migration):
    dependencies = [
        ("assignments", "0002_question_pdf"),
        ("school", "0003_first_subjects"),
    ]
    operations = [
        migrations.RenameField("assignment", "subject", "old_subject"),
        migrations.AddField(
            "assignment",
            "subject",
            models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="assignments",
                to="school.subject",
            ),
        ),
        migrations.RunPython(link_subjects, migrations.RunPython.noop),
        migrations.RemoveField("assignment", "old_subject"),
        migrations.AlterField(
            "assignment",
            "subject",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="assignments",
                to="school.subject",
            ),
        ),
        migrations.AlterField(
            "assignment",
            "classroom",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="assignments",
                to="school.classroom",
            ),
        ),
    ]
