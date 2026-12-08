from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração via ambiente. Nenhum segredo tem valor padrão."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    calc_service_token: str
    opencage_api_key: str = ""
    nominatim_user_agent: str = "filho-da-luz-calc"
    log_level: str = "info"
    # AGPL: onde está o código-fonte exato do serviço em produção.
    calc_source_repo_url: str = ""
    git_commit: str = "desconhecido"
