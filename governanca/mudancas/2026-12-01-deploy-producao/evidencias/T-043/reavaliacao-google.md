# T-043 — reavaliação independente Google

Revisor `ctx_a6300c4db403`, autor OpenAI. Análise estática: sem edição e sem testes. Veredito: **Falhou**.

- **Passou por inspeção (A1–A4):** OpenAPI da web atualizado com `/auth/logout-all`; lista SecLists MIT de 46.825 senhas de pelo menos 12 caracteres, hash conferido; checagem do contexto do e-mail; logger JSON isolado com `propagate=False`.
- **Falhou (CI padrão):** `apps/api/tests/security_capture_t043.py` exige `-p` e não é carregado no pytest padrão, afetando oito casos de captura do logger congelados. `apps/api/tests/test_api_auth_hardening.py:189` espera HTTP 200 para `/openapi.json` com documentação desativada, em desacordo com o comportamento da API.
- **Documentação divergente:** `apps/api/README.md:61`, `docs/operacao/deploy.md:112,442` e `docs/adr/0019-*.md:108` precisam alinhar a descrição do OpenAPI.
- **Ressalvas da revisão de segurança ainda abertas:** as recusas perdem contexto da ação e não são todas correlacionáveis (F2); a rotação de 50 MiB não garante retenção temporal (F3); `lower()` do PostgreSQL e `str.lower()` divergem na normalização do pseudônimo (F5).

Os 37 casos da execução anterior não provam a descoberta no comando padrão do CI. A correção exige prova focal pelo pytest padrão e nova revisão antes do aceite.
