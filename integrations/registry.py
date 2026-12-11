from dataclasses import asdict, dataclass
from typing import Any, Dict, List

import httpx

from configuration.settings import get_settings
from database.session import check_db_connection


@dataclass
class IntegrationStatus:
    id: str
    name: str
    category: str
    phase: int
    configured: bool
    connected: bool
    status_label: str
    details: str
    required_env_vars: List[str]
    setup_instructions: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


async def get_integrations_status() -> List[IntegrationStatus]:
    """Return honest live status of all platform integrations."""
    settings = get_settings()
    db_ok, db_err = await check_db_connection()

    n8n_connected = False
    n8n_details = "n8n API key not configured."
    if settings.n8n_configured:
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(
                    f"{settings.N8N_BASE_URL.rstrip('/')}/healthz",
                    headers={"X-N8N-API-KEY": settings.N8N_API_KEY},
                )
                n8n_connected = resp.status_code < 400
                n8n_details = (
                    f"Reachable at {settings.N8N_BASE_URL}"
                    if n8n_connected
                    else f"n8n returned HTTP {resp.status_code}"
                )
        except Exception as exc:  # noqa: BLE001
            n8n_details = f"Configured, but unreachable: {exc}"

    return [
        IntegrationStatus(
            id="postgresql",
            name="PostgreSQL Database",
            category="Infrastructure",
            phase=1,
            configured=bool(settings.DATABASE_URL),
            connected=db_ok,
            status_label="Connected" if db_ok else "Connection Error",
            details="Healthy PostgreSQL connection."
            if db_ok
            else f"Database unreachable: {db_err}",
            required_env_vars=["DATABASE_URL", "DATABASE_SYNC_URL"],
            setup_instructions=(
                "Set DATABASE_URL and DATABASE_SYNC_URL in .env to a running PostgreSQL "
                "instance and run 'alembic upgrade head'."
            ),
        ),
        IntegrationStatus(
            id="llm",
            name="LLM Provider",
            category="AI Engine",
            phase=2,
            configured=settings.llm_configured,
            connected=settings.llm_configured,
            status_label="Configured" if settings.llm_configured else "Not Configured",
            details=(
                f"Provider '{settings.LLM_PROVIDER}' with model '{settings.LLM_MODEL}'."
                if settings.llm_configured
                else "No LLM provider API key configured. Phase 1 deterministic planner active."
            ),
            required_env_vars=["LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY"],
            setup_instructions=(
                "Set LLM_PROVIDER (openai, anthropic, gemini, or openai_compatible), "
                "LLM_MODEL, and LLM_API_KEY in .env (Phase 2)."
            ),
        ),
        IntegrationStatus(
            id="n8n",
            name="n8n Workflow Engine",
            category="Automation",
            phase=3,
            configured=settings.n8n_configured,
            connected=n8n_connected,
            status_label="Connected"
            if n8n_connected
            else ("Configured (Offline)" if settings.n8n_configured else "Not Configured"),
            details=n8n_details,
            required_env_vars=["N8N_BASE_URL", "N8N_API_KEY", "N8N_WEBHOOK_SECRET"],
            setup_instructions=(
                "Start n8n (locally or via docker-compose.yml) and configure N8N_BASE_URL, "
                "N8N_API_KEY, and N8N_WEBHOOK_SECRET in .env."
            ),
        ),
        IntegrationStatus(
            id="google_oauth",
            name="Google Workspace (Gmail & Calendar)",
            category="External Apps",
            phase=4,
            configured=settings.google_oauth_configured,
            connected=False,
            status_label="Ready for OAuth"
            if settings.google_oauth_configured
            else "Not Configured",
            details=(
                "OAuth client credentials present; authorize user consent in Phase 4."
                if settings.google_oauth_configured
                else "Google OAuth Client ID and Secret are not configured."
            ),
            required_env_vars=[
                "GOOGLE_CLIENT_ID",
                "GOOGLE_CLIENT_SECRET",
                "GOOGLE_REDIRECT_URI",
            ],
            setup_instructions=(
                "Create OAuth 2.0 credentials in Google Cloud Console with Gmail and "
                "Calendar scopes, then set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env."
            ),
        ),
        IntegrationStatus(
            id="tavily",
            name="Web Research Engine",
            category="Research",
            phase=4,
            configured=settings.tavily_configured,
            connected=settings.tavily_configured,
            status_label="Configured" if settings.tavily_configured else "Not Configured",
            details=(
                "Tavily search API key configured."
                if settings.tavily_configured
                else "No web search API key configured."
            ),
            required_env_vars=["TAVILY_API_KEY"],
            setup_instructions=(
                "Obtain an API key from Tavily and set TAVILY_API_KEY in .env."
            ),
        ),
    ]
