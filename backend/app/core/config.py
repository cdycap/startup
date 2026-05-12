import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


_PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(_PROJECT_ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "StartupAgent")
    app_env: str = os.getenv("APP_ENV", "development")
    app_debug: bool = os.getenv("APP_DEBUG", "true").lower() == "true"
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    llm_provider: str = os.getenv("LLM_PROVIDER", "openai")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "")
    llm_model: str = os.getenv("LLM_MODEL", "")
    llm_fast_model: str = os.getenv("LLM_FAST_MODEL", "gemma4_2b:latest")
    llm_available_models: str = os.getenv("LLM_AVAILABLE_MODELS", "")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    agent_timeout_seconds: int = int(os.getenv("AGENT_TIMEOUT_SECONDS", "120"))
    agent_parallel_limit: int = int(os.getenv("AGENT_PARALLEL_LIMIT", "4"))
    ## funding_investment 추가
    regional_platform_enabled: bool = os.getenv("REGIONAL_PLATFORM_ENABLED", "false").lower() == "true"
    gsp_list_url: str = os.getenv("GSP_LIST_URL", "https://gsp.or.kr/main/index.do")
    seoul_startup_plus_api_url: str = os.getenv("SEOUL_STARTUP_PLUS_API_URL", "https://mplus.startup-plus.kr/api/project/list")
    enable_sample_provider: bool = os.getenv("ENABLE_SAMPLE_PROVIDER", "false").lower() == "true"

    public_data_service_key: str = os.getenv("PUBLIC_DATA_SERVICE_KEY", "")
    kstartup_api_key: str = os.getenv("KSTARTUP_API_KEY", "")
    kstartup_api_url: str = os.getenv("KSTARTUP_API_URL", "")
    kstartup_api_timeout_seconds: int = int(os.getenv("KSTARTUP_API_TIMEOUT_SECONDS", "20"))
    bizinfo_api_key: str = os.getenv("BIZINFO_API_KEY", "")
    bizinfo_api_url: str = os.getenv("BIZINFO_API_URL", "")
    enable_sample_provider: bool = os.getenv("ENABLE_SAMPLE_PROVIDER", "false").lower() == "true"
    regional_platform_enabled: bool = os.getenv("REGIONAL_PLATFORM_ENABLED", "true").lower() == "true"
    regional_platform_timeout_seconds: int = int(os.getenv("REGIONAL_PLATFORM_TIMEOUT_SECONDS", "20"))
    bizinfo_api_timeout_seconds: int = int(os.getenv("BIZINFO_API_TIMEOUT_SECONDS", "20"))
    gsp_list_url: str = os.getenv("GSP_LIST_URL", "")
    seoul_startup_plus_api_url: str = os.getenv("SEOUL_STARTUP_PLUS_API_URL", "")


    @property
    def allowed_llm_models(self) -> set[str]:
        configured = {
            model.strip()
            for model in self.llm_available_models.split(",")
            if model.strip()
        }
        configured.update({self.llm_model, self.llm_fast_model})
        return configured


settings = Settings()


@dataclass(frozen=True)
class LLMProfile:
    provider: str
    base_url: str
    model: str
    api_key: str


SUPPORTED_LLM_PROVIDERS = ("openai", "ollama")
DEFAULT_LLM_PROVIDER = "openai"


_OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"
_OPENAI_DEFAULT_MODEL = "gpt-4o-mini"
_OLLAMA_DEFAULT_BASE_URL = "http://ai.softline.co.kr:10909/v1"
_OLLAMA_DEFAULT_MODEL = "gemma4:26b"


def get_llm_profile(provider: str | None = None) -> LLMProfile:
    """주어진 provider(없으면 환경변수 디폴트)에 맞는 base_url/model/api_key 반환.

    UI 또는 호출자가 ``context.llm_provider``로 직접 provider를 지정할 수 있다.
    환경변수 LLM_PROVIDER가 시스템 디폴트가 된다.
    """
    requested = (provider or settings.llm_provider or DEFAULT_LLM_PROVIDER).lower().strip()
    if requested == "openai":
        return LLMProfile(
            provider="openai",
            base_url=os.getenv("OPENAI_BASE_URL") or _OPENAI_DEFAULT_BASE_URL,
            model=os.getenv("OPENAI_MODEL") or _OPENAI_DEFAULT_MODEL,
            api_key=os.getenv("OPENAI_API_KEY") or settings.llm_api_key,
        )
    if requested == "ollama":
        return LLMProfile(
            provider="ollama",
            base_url=os.getenv("OLLAMA_BASE_URL") or _OLLAMA_DEFAULT_BASE_URL,
            model=os.getenv("OLLAMA_MODEL") or _OLLAMA_DEFAULT_MODEL,
            api_key=os.getenv("OLLAMA_API_KEY") or settings.llm_api_key,
        )
    return LLMProfile(
        provider=requested,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        api_key=settings.llm_api_key,
    )
