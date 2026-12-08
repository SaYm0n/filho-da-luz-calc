# Filho da Luz — calc-service

Serviço HTTP de cálculo astrológico (mapa natal, sinastria, trânsitos e escolha de data) usado pela
plataforma Filho da Luz. Tropical, Placidus, geocêntrico aparente, nodo verdadeiro, Lilith média e
Quíron, com fuso histórico (inclusive o horário de verão brasileiro) e geocoding.

## Licença

Este serviço é software livre sob a **GNU Affero General Public License v3 ou posterior**
([LICENSE](LICENSE)). Ele usa o [Swiss Ephemeris](https://www.astro.com/swisseph/) da Astrodienst AG
(binding oficial `pyswisseph3`), também sob a AGPL. A rota `GET /source` informa o repositório e o
commit exato em execução.

Só este serviço é distribuído sob a AGPL. Ele roda como processo separado e conversa com o resto da
plataforma apenas por HTTP.

## Rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install .
CALC_SERVICE_TOKEN=um-token-local uvicorn app.main:app
```

Ou com Docker: `docker build -t calc . && docker run -e CALC_SERVICE_TOKEN=... -p 8000:8000 calc`.

## Rotas

Todas exigem o cabeçalho `X-Internal-Token`, exceto `/health` e `/source`.

| Rota | O que faz |
| --- | --- |
| `GET /health` | status e versão do Swiss Ephemeris |
| `GET /source` | licença, repositório e commit em produção |
| `POST /chart` | mapa natal; sem hora responde 422 `hora_obrigatoria` |
| `POST /synastry` | dois mapas + aspectos cruzados |
| `POST /transits` | trânsitos exatos num período (até 400 dias) |
| `POST /elective` | 3 melhores datas e horários para um objetivo (até 120 dias) |

## Variáveis

`CALC_SERVICE_TOKEN` (obrigatória), `OPENCAGE_API_KEY` (opcional; sem ela usa Nominatim),
`NOMINATIM_USER_AGENT`, `CALC_SOURCE_REPO_URL`, `GIT_COMMIT`.
