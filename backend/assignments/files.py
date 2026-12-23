from django.db import transaction
from django.http import FileResponse, Http404
from rest_framework import serializers

MAX_PDF_MB = 10


def check_pdf(upload):
    """Refuses files that are too big or are not really PDFs."""
    if upload.size > MAX_PDF_MB * 1024 * 1024:
        raise serializers.ValidationError(f"The file is too big. The most is {MAX_PDF_MB} MB.")
    start = upload.read(5)
    upload.seek(0)
    # Look inside the file: a name ending in .pdf proves nothing.
    if start != b"%PDF-":
        raise serializers.ValidationError("This is not a PDF file.")


def delete_after_save(storage, name):
    """Removes a file we no longer need, but only once the change is safely saved."""
    transaction.on_commit(lambda: storage.delete(name))


def pdf_response(item):
    """Sends the PDF of an assignment or a submission. Check who is asking first."""
    if not item.pdf:
        raise Http404
    try:
        file = item.pdf.open("rb")
    except FileNotFoundError:
        raise Http404
    response = FileResponse(file, content_type="application/pdf", filename="homework.pdf")
    response["Cache-Control"] = "private, no-store"  # don't leave copies on shared devices
    return response
