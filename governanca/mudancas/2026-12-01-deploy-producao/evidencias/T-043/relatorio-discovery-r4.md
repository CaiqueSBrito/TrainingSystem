# T-043 — correção da descoberta padrão (R4)

- **Passou**: uma execução focal `uv run --no-sync pytest -v`, sem `-p` e sem `PYTEST_PLUGINS` fornecido pelo runner, com 38 casos passados. Comando completo, casos individualizados e saída em `pytest-discovery-r4.txt`. A prova cobre os dois módulos congelados da T-043, os casos A2/A3/A4 de R3 e o hardening `test_I1_no_store_and_I2_docs_optional`. Não é prova da suíte integral.
- **Passou**: os oito casos de caplog (dois HTTP e seis parametrizados ASGI) por descoberta normal. O antigo adaptador `apps/api/tests/security_capture_t043.py` foi movido para `apps/api/conftest.py`, carregado pelo pytest como ancestral de `tests/`. A fixture conecta/remove apenas o handler do caplog; nenhuma alteração adicional no produto nem no `propagate=False`. O caso A4 também confirma handler JSON próprio e ausência de duplicação na raiz.
- **Passou**: `test_api_auth_hardening.py` não consta dos `casos_aprovados` das tarefas de governança; apenas a expectativa de `/openapi.json` com `docs_enabled=False` mudou de 200 para 404. Não foi preciso propor alteração de caso congelado.
- **Passou**: os dois módulos aprovados de T-043 e `apps/api/tests/conftest.py` (aprovado na T-024) foram preservados byte a byte, conforme `frozen-discovery-before.json` e `frozen-discovery-after.json`. Provas anteriores não foram sobrescritas.
- **Passou**: runner gerou `API_ATTEMPT_KEY_SECRET` e `API_CSRF_SECRET` distintos e efêmeros com `secrets.token_hex(32)`, apenas no ambiente do subprocesso, sem imprimi-los nem gravá-los em arquivo. Fixtures existentes usaram Postgres real e bancos descartáveis por teste; não houve chamada a modelo.
- **Passou**: README da API alinhado ao 404 de `/openapi.json`, `/healthz` e descoberta automática da captura, incluindo remoção da descrição histórica de senhas comuns adiadas. `git diff --check -- apps/api` sem erros.
- **Falhou**: validador de governança, tanto na retomada quanto após a correção, na retomada por três hashes divergentes da T-033 e ao final por seis divergências fora do escopo: T-033 (`infra/tests/test_dep_bd_papeis.py`, `test_dep_r2_hardening.py`, `test_dep_r2_n1_n2.py`, `test_dep_bkp_backup.py`, `test_dep_top_compose.py`) e T-035 (`infra/tests/test_dep_jornada_prod.py`). O checkout é compartilhado e continuou recebendo alterações externas; saída final em `validador-discovery-r4.txt`. Nenhum desses arquivos foi editado neste despacho.

## Documentação fora do escopo (não editada)

- `.env.example:91`: ainda diz que `/openapi.json` permanece disponível com docs desativadas. Deve descrever 404 nas três rotas.
- `docs/operacao/deploy.md:112`: healthcheck ainda usa `/openapi.json`; deve usar `/healthz`, sem afirmar prontidão do chat.
- `docs/adr/0019-topologia-producao.md:108`: afirma inexistência de healthcheck dedicado e preservação do OpenAPI; encaminhar ao arquiteto, respeitando o processo de ADR aceita.
- `docs/operacao/deploy.md`, seção 11.2 (linha 442 na revisão): exemplo `login_failed` não corresponde ao esquema atual (`event=login`, `result=failure`). Revisar os alertas junto do dono operacional.

## Ressalvas em aberto

- **Não executado — F2**: contexto da ação se perde nas recusas; cadastro ausente do mapa; falta correlação suficiente. Esta correção da captura não altera o esquema congelado de eventos.
- **Não executado — F3**: rotação por volume não comprova retenção temporal sob flood; exige decisão/implementação operacional.
- **Não executado — F5**: normalização PostgreSQL `lower()` versus Python `str.lower()` pode divergir para e-mails não ASCII; falta uniformização e prova própria.

A correção focal requer nova revisão independente; não declara F2/F3/F5 resolvidos, nem G4. Sem commit, push ou deploy.
