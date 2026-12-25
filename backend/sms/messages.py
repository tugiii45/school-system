"""What each SMS says, and who gets it. 160 letters is one SMS, so the texts are short."""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from attendance.models import AttendanceRecord
from fees import mpesa
from fees.models import Payment
from fees.stats import accounts_for, money
from school.enrol import clean_phone
from school.models import School

from .models import SmsMessage, SmsSettings
from .services import queue, start


def short(text, length):
    return text if len(text) <= length else text[: length - 1].rstrip() + "."


def school_name():
    return short(School.get().name, 40)


def child(learner):
    return short(f"{learner.first_name} {learner.last_name}", 40)


def parents_of(learner):
    """Everyone linked to the child who can log in. Two parents who share a phone get one SMS."""
    found, seen = [], set()
    for link in learner.guardianships.select_related("parent"):
        phone = clean_phone(link.parent.phone)
        if link.parent.is_active and not (phone and phone in seen):
            seen.add(phone)
            found.append(link.parent)
    return found


def attendance_saved(learner_ids, date):
    """After a register is saved: tells parents about today's absences, once a day.

    If a child turns out to be at school after all, the parents hear that too.
    """
    if date != timezone.localdate() or not SmsSettings.get().absence:
        return
    told = {}
    for m in SmsMessage.objects.filter(
        learner__in=learner_ids, about=date, kind__in=("absence", "arrived")
    ).order_by("created_at", "id"):
        told.setdefault(m.learner_id, []).append(m)

    school, day = School.get(), f"{date:%a} {date.day} {date:%b}"
    call = f"please call the school on {school.phone}" if school.phone else "please call the school"
    new = []
    records = AttendanceRecord.objects.filter(learner__in=learner_ids, date=date)
    for record in records.select_related("learner"):
        learner, before = record.learner, told.get(record.learner_id, [])
        last = before[-1].kind if before else ""
        if record.status == "absent" and last != "absence":
            text = (f"{school_name()}: {child(learner)} was marked absent today, {day}. "
                    f"If you did not expect this, {call}.")
            for parent in parents_of(learner) or [None]:
                new.append(queue("absence", parent, text, learner, about=date))
        elif record.status in ("present", "late") and last == "absence":
            text = (f"{school_name()}: {child(learner)} is at school today, {day}. "
                    "Please ignore our earlier message about being absent.")
            # Only the parents who may have got the first message.
            for m in before:
                if m.kind == "absence" and m.status != "failed" and m.person:
                    new.append(queue("arrived", m.person, text, learner, about=date))
    start(new)


def payment_received(payment_id):
    """Thanks the parents, with the balance that is left."""
    payment = Payment.counted().select_related("learner").filter(pk=payment_id).first()
    if not payment or not payment.learner or not SmsSettings.get().payment:
        return
    learner = payment.learner
    balance = accounts_for([learner])[learner.id]["balance"]
    left = (f"Balance to pay: {money(balance)}." if balance > 0
            else "Nothing left to pay." if balance == 0 else f"Paid in advance: {money(-balance)}.")
    test = "TEST PAYMENT. " if payment.is_test else ""
    text = (f"{test}{school_name()}: we received {money(payment.amount)} for {child(learner)} "
            f"({learner.admission_number}). Receipt {payment.receipt_number}. {left} Thank you.")
    start([queue("payment", parent, text, learner) for parent in parents_of(learner)])


def reminder_plan(learners):
    """Who would get a fee reminder now, and why the others would not."""
    accounts = accounts_for(learners)
    yesterday = timezone.now() - timedelta(days=1)
    reminded = set(
        SmsMessage.objects.filter(
            kind="reminder", learner__in=learners, created_at__gte=yesterday
        ).exclude(status="failed").values_list("learner", flat=True)
    )
    plan = {"send": [], "reminded": 0, "no_phone": 0}
    for learner in learners:
        balance = accounts[learner.id]["balance"]
        if balance <= 0:
            continue
        parents = [p for p in parents_of(learner) if clean_phone(p.phone)]
        if learner.id in reminded:
            plan["reminded"] += 1
        elif not parents:
            plan["no_phone"] += 1
        else:
            plan["send"].append((learner, balance, parents))
    return plan


def reminder_text(learner, balance):
    school = School.get()
    how = ""
    if settings.MPESA_SHORTCODE and not mpesa.is_test():
        how = f" Paybill {settings.MPESA_SHORTCODE}, account {learner.admission_number}."
    elif school.phone:
        how = f" Questions? Call {school.phone}."
    return (f"{school_name()}: the fee balance for {child(learner)} ({learner.admission_number}) "
            f"is {money(balance)}.{how} If you have just paid, please ignore this.")


def send_reminders(learners):
    new = [
        queue("reminder", parent, reminder_text(learner, balance), learner)
        for learner, balance, parents in reminder_plan(learners)["send"] for parent in parents
    ]
    start(new)
    return len(new)


def password_code(user, code):
    """The saved copy hides the code, so that nobody can read it in the list."""
    def text(shown):
        return (f"{school_name()}: your password code is {shown}. It works for 10 minutes. "
                "Never tell it to anyone, even the school.")
    start([queue("reset", user, text("(hidden)"), secret=text(code))])
