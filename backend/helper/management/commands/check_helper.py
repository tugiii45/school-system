import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from helper import ai


class Command(BaseCommand):
    help = "Asks the AI helper one test question, to see whether it is set up correctly."

    def handle(self, *args, **options):
        name = settings.HELPER_AI
        model = {"ollama": settings.OLLAMA_MODEL, "claude": settings.CLAUDE_MODEL}.get(name)
        self.stdout.write(f"Service: {name}" + (f", model: {model}" if model else ""))
        self.stdout.write("Asking a test question. The first one can take a few minutes...")
        rules = ai.RULES.format(
            grade="Grade 4", subject="Mathematics", title="Fractions",
            instructions="Work out 1/4 + 2/4.", pdf_note="", alarm=ai.ALARM,
        )
        start = time.monotonic()
        try:
            answer = ai.ask(rules, [{"role": "user", "content": "How do I start?"}])
        except ai.HelperProblem as problem:
            raise CommandError(str(problem))
        self.stdout.write(f"\n{answer}\n")
        seconds = time.monotonic() - start
        self.stdout.write(self.style.SUCCESS(f"It works. That took {seconds:.0f} seconds."))
