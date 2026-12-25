from django.db import transaction
from django.db.models import Count, Q
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from school.models import Classroom, Guardianship
from school.serializers import person_name
from sms.messages import attendance_saved

from .models import AttendanceRecord
from .serializers import (
    DateSerializer,
    RegisterQuerySerializer,
    RegisterSaveSerializer,
    may_edit,
)
from .stats import STATUSES, count_statuses, current_period, percent


class ClassesView(APIView):
    """Each class with its totals for one day. Teachers get only their own classes."""

    permission_classes = [RolePermission]
    read_roles = ("admin", "teacher")

    def get(self, request):
        query = DateSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        day = Q(attendance__date=query.validated_data["date"])

        classes = Classroom.objects.all()
        if request.user.role == "teacher":
            classes = classes.filter(class_teacher=request.user)
        # distinct stops learners and records from multiplying each other.
        classes = classes.annotate(
            learner_count=Count("learners", filter=Q(learners__status="active"), distinct=True),
            **{
                f"{s}_count": Count("attendance", filter=day & Q(attendance__status=s), distinct=True)
                for s in STATUSES
            },
        )
        return Response([
            {
                "id": c.id,
                "name": str(c),
                "learner_count": c.learner_count,
                **{s: getattr(c, f"{s}_count") for s in STATUSES},
            }
            for c in classes
        ])


class RegisterView(APIView):
    """Open or save the register of one class for one day."""

    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin", "teacher")

    def get(self, request):
        query = RegisterQuerySerializer(data=request.query_params, context={"request": request})
        query.is_valid(raise_exception=True)
        return self.register(request, **query.validated_data)

    def post(self, request):
        form = RegisterSaveSerializer(data=request.data, context={"request": request})
        form.is_valid(raise_exception=True)
        classroom, date = form.validated_data["classroom"], form.validated_data["date"]
        marks = form.validated_data["marks"]
        for mark in marks:
            if mark["status"] == "present":
                mark["note"] = ""  # a note only makes sense when something was unusual

        with transaction.atomic():  # save every mark, or none of them
            now = {
                r.learner_id: r
                for r in AttendanceRecord.objects.filter(
                    learner__in=[m["learner"] for m in marks], date=date
                )
            }
            if now and "base" in form.validated_data:
                same = len(now) == len(marks) and all(
                    (now[m["learner"]].status, now[m["learner"]].note) == (m["status"], m["note"])
                    for m in marks
                )
                if same:  # sent twice, for example when the first answer got lost
                    return self.register(request, classroom, date)
                if max(r.updated_at for r in now.values()) != form.validated_data["base"]:
                    return Response(
                        {"detail": "Someone else has saved this register since you opened it."},
                        status=409,
                    )
            for mark in marks:
                AttendanceRecord.objects.update_or_create(
                    learner_id=mark["learner"],
                    date=date,
                    defaults={
                        "classroom": classroom,
                        "status": mark["status"],
                        "note": mark["note"],
                        "marked_by": request.user,
                    },
                )
            # After saving, and "robust": a problem with SMS never stops the register.
            learners = [mark["learner"] for mark in marks]
            transaction.on_commit(lambda: attendance_saved(learners, date), robust=True)
        return self.register(request, classroom, date)

    def register(self, request, classroom, date):
        learners = list(classroom.learners.filter(status="active"))
        records = {
            r.learner_id: r
            for r in AttendanceRecord.objects.filter(
                learner__in=learners, date=date
            ).select_related("marked_by")
        }
        last = max(records.values(), key=lambda r: r.updated_at, default=None)
        return Response({
            "can_edit": may_edit(request.user, date),
            "saved_by": person_name(last.marked_by) if last else "",
            "saved_at": last.updated_at if last else None,
            "learners": [
                {
                    "id": learner.id,
                    "name": learner.full_name,
                    "admission_number": learner.admission_number,
                    "status": records[learner.id].status if learner.id in records else "",
                    "note": records[learner.id].note if learner.id in records else "",
                }
                for learner in learners
            ],
        })


class ChildrenView(APIView):
    """A parent's view: totals and recent days for each of their own children."""

    permission_classes = [RolePermission]
    read_roles = ("parent",)

    def get(self, request):
        start, label = current_period()
        result = []
        links = Guardianship.objects.filter(parent=request.user).select_related("learner")
        for link in links:
            records = link.learner.attendance.filter(date__gte=start)
            counts = count_statuses(records)
            result.append({
                "id": link.id,
                "name": link.learner.full_name,
                "period": label,
                "percent": percent(counts),
                "counts": counts,
                "days": [
                    {"date": r.date, "status": r.status, "note": r.note} for r in records[:30]
                ],
            })
        return Response(result)
