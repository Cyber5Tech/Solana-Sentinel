from typing import Protocol


class InvestigationProvider(Protocol):
    """Minimal provider contract used by the investigation service."""

    name: str
    model: str

    async def generate_json(
        self,
        *,
        system_prompt: str,
        evidence_json: str,
    ) -> str:
        """Return a bounded JSON response string."""
