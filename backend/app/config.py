import re
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    JWT_SECRET: str
    JWT_EXPIRE_MINUTES: int = 720
    LABS_DIR: Path = Path("../labs")
    VOLUMES_DIR: Path = Path("/srv/labbox/volumes")
    CHECKS_DIR: Path = Path("/srv/labbox/checks")
    DATABASE_URL: str = "sqlite:///./data/labbox.db"
    # Shared state between workers (Phase H2, app/shared.py): redis://... from scripts/devdb.sh url.
    # Empty: in this process's memory, so run one worker.
    REDIS_URL: str = ""
    # Background worker (Phase H3, app/worker.py): nightly database backups, newest BACKUP_KEEP kept.
    BACKUP_DIR: Path = Path("/srv/labbox/backups")
    LIBRARY_UPLOADS_DIR: Path = Path("/srv/labbox/library")  # pictures admins upload for Library items
    BACKUP_KEEP: int = 14
    BACKUP_HOUR_UTC: int = 21  # 21:00 UTC is 02:30 in India, the quietest hour
    # Safety limits (Phase H5, app/limits.py). 0 turns a limit off.
    DISK_QUOTA_MB: int = 500  # a learner's own files, all labs together
    # Payments (owner, 9 December; app/billing.py). Keys in backend/.env; RAZORPAY_FAKE never calls Razorpay (tests).
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    RAZORPAY_FAKE: bool = False
    FREE_STEPS: int = 5  # without Pro: the first 5 lesson steps of chapter 1 of every lab
    PAYWALL: bool = True  # false: every lab open to every account (tests; a local dev server if wanted)
    # Custom labs (owner, 9 December; app/custom_labs.py): Pro learners, 2 a month, a stronger model, a daily spend cap.
    CUSTOM_LABS_DIR: Path = Path("/srv/labbox/custom-labs")
    # Was gpt-4.1 (OpenAI switches it off on 14 January 2027). gpt-6.1-terra wrote three test labs that passed their own
    # checks at the first try, for half the price a token (DECISIONS.md, 24 December).
    CUSTOM_LAB_MODEL: str = "gpt-6.1-terra"
    CUSTOM_LAB_PRICE_IN: float = 1.0  # USD per million tokens
    CUSTOM_LAB_PRICE_OUT: float = 5.0
    CUSTOM_LAB_MONTHLY: int = 2
    CUSTOM_LAB_DAILY_USD: float = 10.0  # the whole site, per India day
    CUSTOM_LAB_FIX_ROUNDS: int = 3
    CUSTOM_LAB_REASONING: str = "medium"  # how long a gpt-5 or newer model thinks first: none, low, medium, high
    CUSTOM_LAB_PROVIDER: str = "openai"  # fake in tests: a canned spec, no OpenAI
    CUSTOM_LAB_INLINE: bool = False  # build in the request (tests) instead of a background thread
    SERVICE_DATA_MAX_MB: int = 1024  # one lab's databases (seeded data included)
    MAX_RUNNING_LABS: int = 2  # per learner; starting a third stops the least recently used one
    # Server busy (owner, 2 December): no new lab machine starts while the server has less free memory than this
    # (MemAvailable in /proc/meminfo); machines already running carry on. 0 turns it off.
    MIN_FREE_MEMORY_MB: int = 768
    SESSION_HOURS: float = 4  # a machine running this long is stopped (files kept; start it again)
    CPU_STUCK_MINUTES: float = 10  # a machine using all its CPU this long is stopped (an endless loop)
    SIGNUPS_PER_IP_HOUR: int = 60  # generous: a whole classroom can share one address
    LOGIN_FAILS_PER_IP_MINUTE: int = 30
    LOGIN_FAILS_PER_USER_MINUTE: int = 10
    CHECKS_PER_IP_MINUTE: int = 120
    # Work that waits in threads, per worker (24 December). Python alone would allow processors + 4 of them.
    BLOCKING_THREADS: int = 64  # short calls: Docker, files
    CHECKS_AT_ONCE: int = 0  # checks have their own threads; more than this wait in line. 0: one per processor, at least 2
    # Operations (Phase H6). LOG_FORMAT: "text" (people) or "json" (one JSON object a line, for log tools).
    LOG_FORMAT: str = "text"
    METRICS_TOKEN: str = ""  # /metrics answers the machine itself, or a request with "Authorization: Bearer <this>"
    SENTRY_DSN: str = ""  # error reports to Sentry; empty: off (nothing is sent anywhere)
    SENTRY_ENVIRONMENT: str = "development"
    CONTAINER_RUNTIME: str = ""
    # Lab machines with workspace.runtime: sysbox (Docker and Kubernetes inside; deploy/SYSBOX.md)
    SYSBOX_RUNTIME: str = "sysbox-runc"
    # Optional Docker Hub account for the shared pull-through cache (raises the pull limit); empty: anonymous
    DOCKERHUB_USERNAME: str = ""
    DOCKERHUB_TOKEN: str = ""
    # A second LabBox on the same Docker (the live site on the owner's laptop, 27 November) sets its own name, e.g.
    # "prod": its lab machines, check containers and lab networks are then named lab-prod-u1-..., carry the label
    # labbox.instance=prod, and each instance's cleanup touches only its own. Empty (the default): the names and
    # labels of before, so existing machines keep working.
    INSTANCE: str = ""
    # The commit being served (the release script sets it); /api/health reports it so a deploy can wait for it.
    RELEASE: str = ""
    # The site's public address, e.g. https://labbox.gauravships.systems: certificate QR codes point at its /verify
    # page, and Google and GitHub send learners back to it after sign-in. Empty: the address of the request (development).
    PUBLIC_URL: str = ""
    # Sign in with Google and GitHub (owner, 27 November). Written into .env by the owner; a provider's button shows only
    # when both its values are set. Redirect address to register: <site>/api/auth/oauth/<google|github>/callback.
    # Username and password sign-in (owner, 27 November: "all sign-ups and logins via Google and GitHub"). Off by default:
    # the login page never shows a form, and the API refuses it. Development turns it on only for the automatic tests
    # (browser tests make their accounts this way; real Google cannot run in a test).
    PASSWORD_LOGIN: bool = False
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    # Per-user lab networks get a /28 each from this range (4,096 networks); empty: Docker's own pool.
    LAB_SUBNET_POOL: str = "10.88.0.0/16"
    # A machine with no visit, terminal ping, file save or check for this long is stopped (files kept). An open lab page
    # pings every 25 s, so this counts from when the page was closed. 15 until 2 December, then 10 (memory savings).
    IDLE_STOP_MINUTES: float = 10
    REAPER_INTERVAL_SECONDS: float = 60
    MAX_FILE_BYTES: int = 1_000_000
    CORS_ORIGINS: str = "http://localhost:5173"
    ALLOW_SIGNUP: bool = True
    PEXELS_API_KEY: str = ""  # only for `labbox cover` (stock photos for lab cards); free at pexels.com/api
    # Only for `labbox cover --generate` (AI cover art). Never used by the running app.
    # OpenAI is used when its key is set, otherwise Gemini.
    OPENAI_API_KEY: str = ""
    OPENAI_IMAGE_MODEL: str = "gpt-image-2"
    GEMINI_API_KEY: str = ""
    GEMINI_IMAGE_MODEL: str = "gemini-nano-banana-2.1"

    # LLM gateway (Phase E). Labs call model aliases; this maps each alias to provider/model.
    # Providers: ollama (free, local: scripts/ollama.sh), openai, gemini, fake (tests). Paid providers
    # use the keys above, so pointing an alias at one needs the owner's approval.
    LLM_GATEWAY_ENABLED: bool = True
    LLM_GATEWAY_HOST: str = ""  # empty: the Docker bridge address, so lab relays can reach it
    LLM_GATEWAY_PORT: int = 9000
    # OpenAI for every alias (owner, 23 November: "use open ai" for the tutor; Ollama no longer runs on this
    # laptop). ai-chat and ai-embed are the Spring AI course's; lab-chat-smart is the tutor and the design grader.
    # Every call still goes through the gateway's budget and log. lab-code (editor ghost text) needs a
    # fill-in-the-middle model, which OpenAI's chat models are not; since 1 December (owner: "turn it on") code_complete
    # asks one in chat form for the text at the cursor instead, within the completion bucket's own limits.
    # gpt-6-luna since 24 December: OpenAI switches gpt-4o-mini off on 14 January 2027 (DECISIONS.md).
    LLM_MODELS: str = (
        "lab-chat=openai/gpt-6-luna,lab-chat-smart=openai/gpt-6-luna,lab-embed=openai/text-embedding-3-small,lab-code=openai/gpt-6-luna,"
        "ai-chat=openai/gpt-6-luna,ai-embed=openai/text-embedding-3-small"
    )
    OLLAMA_URL: str = "http://127.0.0.1:11434"
    # Per user, per UTC day, all labs and the tutor together. 50,000 until 24 December: one pass through a chapter of MCP in production
    # uses 45,000, so a second try stopped the model until the next morning. Some lessons name this number (grep "200,000" in labs).
    LLM_DAILY_TOKENS: int = 200_000
    LLM_RPM: int = 60  # requests per minute per user (20 until 24 December: one command of the evals course makes 30 calls)
    LLM_MAX_TOKENS: int = 1024  # cap on the reply length of one request
    LLM_TIMEOUT_SECONDS: float = 120
    # VS Code in the lab (openvscode-server, downloaded once by scripts/openvscode.sh and mounted
    # read-only into every lab machine). Off, or not downloaded: labs use the classic editor.
    IDE_ENABLED: bool = True
    IDE_DIR: Path = Path("/srv/labbox/openvscode")
    IDE_EXTRA_MEMORY_MB: int = 512  # added to a lab machine's memory while VS Code runs in it
    # VS Code and Preview on their own address (owner, 5 December), e.g. https://ide.labs.telusko.com: code running
    # there (a learner's app, its packages) cannot read or drive the main site. Empty: the app's own address, as before.
    # The address needs its DNS record and a site in Caddy (deploy/aws/Caddyfile). Development: http://localhost:5175
    # (a second Vite on that port; see README).
    IDE_ORIGIN: str = ""
    # Where VS Code's webviews (Markdown preview, extension panels) load from. Empty: Microsoft's vscode-cdn.net, VS Code's
    # default. Self-hosting needs an address per webview: a wildcard name and certificate (see app/ide.py, ROADMAP).
    IDE_WEBVIEW_ENDPOINT: str = ""
    AI_COMPLETION: bool = True  # ghost-text code completion in the editor (alias lab-code)
    LLM_COMPLETION_RPM: int = 30  # editor completions have their own limits
    LLM_COMPLETION_DAILY_TOKENS: int = 200_000
    LLM_EMBED_RPM: int = 300  # embeddings have their own limits: a vector store embeds one document per request
    LLM_EMBED_DAILY_TOKENS: int = 500_000  # about 1 US cent of text-embedding-3-small

    # Jarvis, the learner's realtime voice assistant (owner, 28 November). Speech to speech with OpenAI's realtime
    # model, Pro learners only, with a one-time trial for free learners. The owner approved the paid realtime model
    # with these limits: $1.50 a day, a hard stop at $40 a month (OpenAI credit is $50). An admin can change the
    # budgets and minutes in Admin, Jarvis (site settings); these are the defaults. "fake" (tests) never calls OpenAI.
    JARVIS_ENABLED: bool = True
    # Which Jarvis learners meet (owner, 28 November, night: "switch back to fish audio"): "fish" (specs/jarvis.md:
    # OpenAI text and speech recognition, Fish Audio's voice, one live WebSocket, app-level) or "realtime"
    # (specs/jarvis-realtime.md: OpenAI Realtime over WebRTC, per page). Both stay in the code.
    JARVIS_ENGINE: str = "fish"
    JARVIS_PROVIDER: str = "openai"
    JARVIS_MODEL: str = "gpt-realtime-2.1-mini"
    # His voice, in one place (owner, 28 November, after the audition in tools/jarvis_voices.py: "verse cinematic and
    # verse ai system"). JARVIS_VOICE_FX is the browser's processing of that voice (frontend jarvisVoice.ts):
    # "cinematic", "ai-system" or "off"; a learner may pick another in his settings. Speed: 0.25 to 1.5, 1 is normal.
    JARVIS_VOICE: str = "verse"
    JARVIS_VOICE_SPEED: float = 1.0
    JARVIS_VOICE_FX: str = "cinematic"
    # What the learner says is transcribed for captions ($0.0045 a minute); "" turns it off.
    JARVIS_TRANSCRIBE_MODEL: str = "gpt-transcribe"
    JARVIS_PRICE_TRANSCRIBE_MINUTE: float = 0.0045
    JARVIS_DAILY_BUDGET_USD: float = 1.50
    JARVIS_MONTHLY_BUDGET_USD: float = 40.0
    JARVIS_PRO_DAILY_MINUTES: int = 20
    JARVIS_TRIAL_MINUTES: int = 3
    JARVIS_TRIALS_PER_DAY: int = 10
    # USD per million tokens for the realtime mini model (third-party price lists, November 2026; checked against
    # the usage OpenAI reports per response). Text rates are an estimate on the high side.
    JARVIS_PRICE_AUDIO_IN: float = 10.0
    JARVIS_PRICE_AUDIO_CACHED: float = 0.30
    JARVIS_PRICE_TEXT_IN: float = 0.60
    JARVIS_PRICE_TEXT_CACHED: float = 0.06
    JARVIS_PRICE_AUDIO_OUT: float = 20.0
    JARVIS_PRICE_TEXT_OUT: float = 2.40

    # Jarvis live (owner's specification, specs/jarvis.md, 28 November): OpenAI writes text only, Fish Audio speaks
    # every word in one fixed voice, OpenAI gpt-transcribe listens. Keys live in backend/.env (written by the owner).
    # Prices are the providers' published ones (developers.openai.com/api/docs/pricing; docs.fish.audio, "Pricing and
    # rate limits"), read 28 November 2026; JARVIS.md records them.
    JARVIS_TEXT_MODEL: str = "gpt-6-luna"
    JARVIS_TEXT_MAX_OUTPUT_TOKENS: int = 450  # room for a full explanation when asked (about 150 words), so it never stops mid-sentence; most replies are short
    JARVIS_TEXT_REASONING: str = "none"  # gpt-6-luna reasons by default; "none" answers at once (measured 28 Nov)
    JARVIS_PRICE_LLM_IN: float = 0.10  # USD per million tokens
    JARVIS_PRICE_LLM_CACHED: float = 0.01
    JARVIS_PRICE_LLM_OUT: float = 0.50
    # Jarvis live's ears and mind (owner, 28 November, night: "open ai real time ... to answer and listen and fish audio
    # to just speak"): JARVIS_MODEL over a server-side Realtime connection, text out; semantic turn detection.
    # Jarvis leads (owner, 29 November: "I want Jarvis to lead the conversation ... not like now where I have to start
    # it"): when he speaks up by himself (jarvis_live/initiative.py). Seconds unless named otherwise.
    JARVIS_STUCK_SECONDS: int = 240  # on a lab page with no typing, step change or Check for this long: a gentle check-in
    JARVIS_TIP_SECONDS: int = 420  # a quiet stretch this long while they work: a tip or a question (Leading only)
    JARVIS_BREAK_MINUTES: int = 90  # working this long in one go: he suggests a break, once
    JARVIS_MOMENT_GAP: int = 20  # at least this long after anyone last spoke before he speaks up about something
    JARVIS_IDLE_END_MINUTES: float = 30  # no activity at all for this long (or a hidden tab): the conversation ends
    JARVIS_EAGERNESS: str = "high"  # how soon he decides they have finished ("low", "medium", "high", "auto"). Owner, 29 November, measured on test speech: medium waited 1.6 to 2.1 s and merged short answers in a room with hum; high ended turns in about 0.8 s with no merges and no sentence cut at a 1.2 s pause
    JARVIS_NOISE_REDUCTION: str = "far_field"  # laptop microphones and speakers; "near_field" for headsets; "" off
    JARVIS_CAPTION_MODEL: str = "gpt-4o-mini-transcribe"  # their words for captions, history and memory; "" off
    # The language of the captions: "" lets OpenAI detect it (owner, 30 November: "en" forced Hindi and other voices into
    # made-up English, "At Salahat, now have tea"); captions in another script are rewritten in English letters anyway.
    JARVIS_CAPTION_LANGUAGE: str = ""
    # Who decides what the learner said (owner, 30 November: "do all the work via gpt real time, just tts to fish audio"):
    # "openai": OpenAI's turn detection alone; every turn it hears gets a reply (the model hears the audio itself; the
    # transcript is only for captions), speech over him stops him at once, and only an echo of his own words is dropped.
    # "guarded": the earlier layer on top (noise words, too many words for the sound, a voice check before stopping him).
    JARVIS_LISTEN: str = "openai"
    # How he addresses a learner who has not set "Call me" (owner, 30 November: "every 4 conversations he should say Sir
    # at least once ... keep it by default hardcoded"); a learner changes it in his settings.
    JARVIS_DEFAULT_ADDRESS: str = "Sir"
    JARVIS_PRICE_CAPTION_AUDIO_IN: float = 3.0  # USD per million tokens (gpt-4o-mini-transcribe; check the pricing page)
    JARVIS_PRICE_CAPTION_TEXT_OUT: float = 5.0
    JARVIS_STT_MODEL: str = "gpt-transcribe"
    JARVIS_PRICE_STT_MINUTE: float = 0.0045
    FISH_API_KEY: str = ""
    FISH_VOICE_ID: str = ""  # the reference_id of the one voice Jarvis speaks with
    FISH_TTS_MODEL: str = "s2.1-pro-free"  # s2.1-pro in production (paid)
    FISH_SPEED: float = 1.1  # his speaking rate (owner, 28 November: "speaking slow", then "a little speed", then 1.1 to compare with 1.2, then "tone it down to 1.05"; 29 November: 1.08; 30 November: 1.09, then 1.1); 1 is the voice's own pace
    FISH_VOLUME: float = 0.0  # decibels added by Fish Audio; boosting distorted him (owner, 28 November), so 0; -10 to 10
    FISH_PRICE_PER_MILLION_BYTES: float = 0.0  # 15.0 for s2.1-pro
    JARVIS_TIMEZONE: str = "Asia/Kolkata"  # greetings use IST unless the learner chose another zone
    JARVIS_DAILY_INITIATIONS: int = 5  # proactive greetings a day
    JARVIS_DAILY_VOICE_MINUTES: int = 20  # the learner's speech plus Jarvis's, measured on the server (owner, 30 November: 20)
    JARVIS_GUEST_VOICE_MINUTES: int = 2  # a visitor with no account, on the home page (owner, 1 December: "2 min talk ... without login")
    JARVIS_GUESTS_PER_DAY: int = 100  # visitor conversations the whole site allows a day (owner, 1 December: 100)
    JARVIS_ADMIN_VOICE_MINUTES: int = 60  # the same for admins (owner, 30 November: "admin ... 60 mins, rest all 20")

    @field_validator("JWT_SECRET")
    @classmethod
    def secret_long_enough(cls, v: str) -> str:
        if len(v) < 16:
            raise ValueError("JWT_SECRET must be at least 16 characters")
        return v

    @field_validator("INSTANCE")
    @classmethod
    def instance_name(cls, v: str) -> str:
        if v and not re.fullmatch(r"[a-z][a-z0-9]{0,11}", v):
            raise ValueError("INSTANCE must be lowercase letters and digits, starting with a letter, at most 12")
        return v

    @field_validator("LABS_DIR", "VOLUMES_DIR", "CHECKS_DIR")
    @classmethod
    def relative_to_backend(cls, v: Path) -> Path:
        # Relative paths are relative to backend/, not to wherever uvicorn was started.
        return v if v.is_absolute() else (BACKEND_DIR / v).resolve()

    @field_validator("DATABASE_URL")
    @classmethod
    def sqlite_relative_to_backend(cls, v: str) -> str:
        prefix = "sqlite:///"
        if v.startswith(prefix) and not v.startswith(prefix + "/"):
            return prefix + str((BACKEND_DIR / v[len(prefix):]).resolve())
        return v

    @property
    def llm_models(self) -> dict[str, tuple[str, str]]:
        """alias -> (provider, model), from LLM_MODELS ("alias=provider/model,...")."""
        out: dict[str, tuple[str, str]] = {}
        for part in self.LLM_MODELS.split(","):
            if "=" not in part:
                continue
            alias, target = (x.strip() for x in part.split("=", 1))
            provider, _, model = target.partition("/")
            if alias and provider and model:
                out[alias] = (provider, model)
        return out

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
