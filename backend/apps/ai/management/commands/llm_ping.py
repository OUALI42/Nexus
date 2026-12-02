from django.core.management.base import BaseCommand, CommandError

from apps.ai.llm import LLMError, LLMRequest, complete_with_retry, get_llm_client


class Command(BaseCommand):
    help = "Sends a tiny request to the configured LLM provider (a few tokens)."

    def handle(self, *args, **options):
        client = get_llm_client()
        request = LLMRequest(
            system='Réponds uniquement avec le JSON {"ok": true}.',
            user="Test de connexion.",
            max_output_tokens=20,
        )
        try:
            response = complete_with_retry(client, request)
        except LLMError as error:
            raise CommandError(f"{error.__class__.__name__}: {error.detail}") from error

        self.stdout.write(f"Provider client: {client.__class__.__name__}")
        self.stdout.write(f"Model: {response.model}")
        self.stdout.write(
            f"Tokens: {response.prompt_tokens} in, {response.completion_tokens} out"
        )
        self.stdout.write(f"Content: {response.content}")
