# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Central configuration for the hub.

All settings can be overridden with environment variables (or a local ``.env``),
so the same code runs on the laptop (native Windows or WSL) without edits.
"""
from __future__ import annotations

import ipaddress
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Repo root = two levels up from this file (hub/app/config.py -> repo/).
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = REPO_ROOT / "data"

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Runtime settings for the Pathfinder God hub."""

    model_config = SettingsConfigDict(
        env_prefix="PFGOD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Pathfinder God Hub"
    version: str = "0.1.0"

    # --- Where the big rules databases live (laptop-only, git-ignored) ---
    data_dir: Path = DEFAULT_DATA_DIR

    # Ordered by preference; the first that exists is used. The unified DB
    # (pathfinder_rag.db) carries a `system` column so it can serve both editions.
    db_filenames: tuple[str, ...] = (
        "pathfinder_rag.db",
        "pathfinder_god.db",
        "pathfinder_1e_rag.db",
        "pathfinder_2e_rag.db",
    )

    # --- Local LLM (Ollama) ---
    # The laptop is CPU-only, so default to a small, fast model.
    ollama_host: str = "http://127.0.0.1:11450"
    # Read by scripts/check_ollama_bind.py and the start scripts, which start
    # `ollama serve` on this loopback address; the hub itself dials
    # ollama_host. docker-compose.yml uses PFGOD_OLLAMA_PORT too.
    ollama_port: int = 11450
    ollama_bind: str = ""
    ollama_model: str = "phi4-mini"
    ollama_num_predict: int = 1200  # room for full character JSON + bio
    ollama_temperature: float = 0.3
    ollama_timeout_s: float = 600.0
    llm_turn_budget_s: float = 30.0  # total LLM phase budget for one solo turn
    # H3 bounds (same wait_for(deadline) shape as the solo-turn budget):
    # continuity runs up to 4 sequential LLM calls per session, so its total
    # budget is 4x the single-call precedent; a builder attempt is one call;
    # /ask and /generate/{kind} run a fixed 3-turn ReAct loop plus tools.
    llm_continuity_budget_s: float = 120.0  # total LLM budget for one process_session / summarize_session call
    llm_builder_attempt_timeout_s: float = 30.0  # per-attempt timeout for builder JSON generations
    llm_ask_budget_s: float = 120.0  # total budget for one orchestrator.generate from a foreground endpoint
    # WO-07: websockets never passed the HTTP rate limiter. These cap open
    # sockets and new connections per socket address (never per header).
    ws_max_per_ip: int = 4
    ws_connects_per_min: int = 30
    # WO-09: every hub SQLite connection waits this long for a lock
    # (PRAGMA busy_timeout) before answering 'database busy'.
    sqlite_busy_ms: int = 15000
    # WO-11: comma-separated CIDRs of reverse proxies whose X-Forwarded-For
    # the audit log may read. Empty (the default) means none: the client IP is
    # always the socket peer. Never used for rate limits or allow-lists.
    trusted_proxies: str = ""

    # --- LLM gateway / queue ---
    # One resident model on the laptop: the semaphore serializes generations.
    # Interactive turns use priority 0; background builders use priority 1.
    llm_gateway_max_inflight: int = 1
    llm_gateway_queue_limit: int = 100
    # Max wait to enqueue when the gateway queue is full; admission used to
    # block indefinitely (H3). Past this the caller gets TimeoutError.
    llm_gateway_queue_admit_s: float = 60.0
    # Builder/JSON/rules summaries are deterministic and validated, so a short
    # cache is safe. Chat/GM/narration tasks are never cached.
    llm_gateway_cache_ttl_s: float = 600.0
    llm_gateway_cache_max_entries: int = 256

    # --- Task model routing (different agents earn different models) ---
    # The hub has two strong small models installed. qwen2.5:3b carries the
    # live GM chat because it is the only one that reliably performs the
    # ReAct tool loop (Rules Lawyer / NPC Compiler / Continuity), while
    # phi4-mini carries the hard reasoning the Rules Lawyer does. Override
    # any of these from .env with PFGOD_MODEL_*.
    model_chat: str = "qwen2.5:3b"      # /ask + /stream live GM narration (tool-capable)
    model_reasoning: str = "phi4-mini"  # Rules Lawyer grounding/citations
    model_builders: str = "qwen2.5:3b"   # character/npc/loot/map/encounter JSON
    model_continuity: str = "qwen2.5:3b" # session compression

    # Stage 5 routing: set true to force every turn through the Rules Lawyer
    # tool loop (slower, maximum citation fidelity). Default false lets the
    # orchestrator route rules-intent turns to the tools and narration turns to
    # a single fast pass.
    force_rules_tools: bool = False

    def model_for(self, task: str) -> str:
        """Return the model assigned to a logical task, falling back to the
        single all-purpose model name for unknown tasks."""
        table = {
            "chat": self.model_chat,
            "gm": self.model_chat,
            "narrator": self.model_chat,
            "reasoning": self.model_reasoning,
            "rules": self.model_reasoning,
            "lawyer": self.model_reasoning,
            "builder": self.model_builders,
            "builders": self.model_builders,
            "json": self.model_builders,
            "character": self.model_builders,
            "npc": self.model_builders,
            "map": self.model_builders,
            "encounter": self.model_builders,
            "loot": self.model_builders,
            "continuity": self.model_continuity,
            "summary": self.model_continuity,
        }
        return table.get(task, self.ollama_model)

    # --- Server ---
    # Loopback unless you name one address (WO-02). On the laptop that is the
    # Wi-Fi address the phone dials, set in .env as PFGOD_HOST. The startup
    # guard in app/netguard.py refuses IPv6, link-local, an address this
    # machine does not have, and any non-loopback bind without an API key.
    host: str = "127.0.0.1"
    port: int = 8000
    # Clients allowed to reach the hub besides loopback, as CIDRs
    # (PFGOD_ALLOWED_CLIENT_CIDRS, comma list). Empty means any peer that can
    # reach the bind address may try the key. The list never replaces the key.
    allowed_client_cidrs: Annotated[list[str], NoDecode] = []
    # Extra names the Host/Origin gate accepts (PFGOD_ALLOWED_HOSTS, comma
    # list), e.g. an mDNS .local name or a Tailscale address.
    allowed_hosts: Annotated[list[str], NoDecode] = []
    # IPv6 binds and hostnames stay off unless this is true.
    allow_ipv6: bool = False

    # --- TLS (Release HTTPS for LAN Spoke connections) ---
    tls_enabled: bool = False
    tls_certfile: Path | None = None
    tls_keyfile: Path | None = None

    # Referenced by monitoring.py /version and /health/detailed. It was missing
    # from this model, so both endpoints raised AttributeError and returned 500.
    environment: str = "local"
    # Set by the Docker build arg / CI (WO-08, audit L7). Unset -> /version
    # reports null instead of inventing "now" on every call.
    build_date: str | None = None

    # --- Storage bounds and ops (WO-08) ---
    misslog_max_bytes: int = 5_000_000  # misses.jsonl rotates to .1 past this
    import_max_bytes: int = 200 * 1024 * 1024  # campaign/character file uploads
    ready_cache_s: float = 5.0  # /ready reuses one Ollama probe this long

    # --- Auth ---
    # DEPRECATED and unused. It signed JWTs, but the hub never issued any
    # token and a Bearer request with this unset raised a 500 (audit M1).
    # The JWT path is gone; a Bearer value is now read as an API key. Kept
    # only so an existing .env that sets PFGOD_SECRET_KEY still loads.
    secret_key: str = ""
    # SHA-256 of the API key clients must present. Empty means keyless: only
    # this machine's loopback may call the hub (app/api/security.py).
    api_key_sha256: str = ""

    

    # --- Retrieval ---
    rag_limit: int = 4  # rule snippets pulled into context per request
    rag_enabled: bool = True

    # --- Semantic Sidecar (SS-001) ---
    semantic_enabled: bool = False
    semantic_recall_enabled: bool = True
    semantic_model: str = "embeddinggemma-2:270m"
    semantic_dimensions: int = 256
    semantic_index_path: Path = DEFAULT_DATA_DIR / "semantic_rules.sqlite3"
    semantic_candidates: int = 20
    semantic_timeout_s: float = 15.0

    # --- Campaign state ---
    campaign_state_path: Path = DEFAULT_DATA_DIR / "campaign_state.json"

    @field_validator("allowed_client_cidrs", "allowed_hosts", mode="before")
    @classmethod
    def _split_comma_list(cls, value: object) -> object:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    @field_validator("allowed_hosts")
    @classmethod
    def _normalize_hosts(cls, value: list[str]) -> list[str]:
        return [host.strip().strip("[]").rstrip(".").lower() for host in value if host.strip()]

    @field_validator("allowed_client_cidrs")
    @classmethod
    def _validate_cidrs(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for raw in value:
            try:
                network = ipaddress.ip_network(raw, strict=False)
            except ValueError as exc:
                raise ValueError(f"PFGOD_ALLOWED_CLIENT_CIDRS has a bad entry {raw!r}: {exc}") from exc
            if network.prefixlen == 0:
                raise ValueError(
                    f"PFGOD_ALLOWED_CLIENT_CIDRS entry {raw!r} allows every address; list the phone or the Wi-Fi subnet"
                )
            cleaned.append(str(network))
        return cleaned

    @property
    def db_paths(self) -> list[Path]:
        """Absolute paths of the configured DB files (whether or not they exist)."""
        return [self.data_dir / name for name in self.db_filenames]


# Names an old .env or compose file sets without the PFGOD_ prefix. The hub
# ignores them (extra="ignore" stays so old files still load), so warn once
# per name instead of failing silently (audit H5).
UNPREFIXED_NAMES: tuple[str, ...] = (
    "HOST",
    "PORT",
    "OLLAMA_HOST",
    "OLLAMA_MODEL",
    "OLLAMA_NUM_PREDICT",
    "OLLAMA_TEMPERATURE",
    "OLLAMA_TIMEOUT_S",
    "CAMPAIGN_STATE_PATH",
    "DATA_DIR",
    "API_KEY_SHA256",
    "LOG_LEVEL",
)


def _is_watched(name: str) -> bool:
    return name in UNPREFIXED_NAMES or name.startswith("RAG_")


def _dotenv_names(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    names = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name = line.split("=", 1)[0].removeprefix("export ").strip()
        names.append(name)
    return names


def warn_unprefixed_env(env_file: str | Path = ".env") -> list[str]:
    """Log one WARNING for each unprefixed setting name the hub ignores."""
    seen = [name for name in os.environ if _is_watched(name)]
    seen += _dotenv_names(Path(env_file))
    warned: list[str] = []
    fields = Settings.model_fields
    for name in dict.fromkeys(seen):
        if not _is_watched(name):
            continue
        message = f"{name} is ignored by the hub"
        if name.lower() in fields:
            message += f"; use PFGOD_{name}"
            if name.startswith("OLLAMA_"):
                message += " (fine if it is meant for ollama serve)"
        logger.warning(message)
        warned.append(name)
    return warned


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    loaded = Settings()
    warn_unprefixed_env()
    return loaded


settings = get_settings()
