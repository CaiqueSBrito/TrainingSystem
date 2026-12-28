# T-054 — preparação pré-correção

2026-12-12. G1/G2: humano «autorizo a correção da CLI e a preparação dos casos, pode continuar». G3 dos novos casos pendente. T-053 concluída, preservada. Não há aprovação do pacote numérico operacional nem permissão de API paga nesta tarefa.

## Snapshot antes do despacho

Worktree criada sem setup/worker e preenchida antes do despacho: `/home/caique-brito/orca/workspaces/Training System/T-054-casos-cli`. Cópia seletiva de fontes Python/configurações públicas, casos e documentos necessários; nenhuma cópia global do diretório de trabalho, `.env`, credencial, cache ou venv. Busca por `.env`, `.env.local`, `*.pem`, `*.key` na filha retornou vazio. Não se alega auditoria de todo conteúdo por scanner de segredos.

- `snapshot.sha256`: `16aaf77a8aca0b613524a78df4bebb8ddef967591b1ab2041fb6d8cc565a2862`; 239 arquivos conferidos na filha com `sha256sum -c`, todos OK, saída em `snapshot-verificacao.txt`. É snapshot de entrada, não manifesto de entrega; tarefa pode receber metadados posteriores.
- Lançador: `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec`.
- Casos T-053: `672590d8aa882a8cf7d9fc5efc85dc030ab1fe3686c23356bb23eae371246b12`; suporte T-053: `71a207285e97b1220bf118562afcceef226b4e3f8567c4c1e20686b090486e29`.
- Google/Orca: `ctx_a7f9d505ffd0`, tarefa `task_9103c47ab591`, run `run_348c26508c8d`; entrada `spec-worker-google-casos.md`, recibo `ready`.

## Coleta e execução seguras

Coleta focal autorizada ao worker somente após inspeção dos imports e garantia de ausência de carregamento de `.env`, bootstrap faturável ou rede externa. Comando planejado: `uv run --no-sync pytest --collect-only -q evals/tests/test_t054_cli_calibracao.py`. Se ambiente/dependências faltarem, registrar Bloqueado sem instalar. Dublês são exclusivos dos testes, nas fronteiras externas; não substituir runner/guard para alegar integração pública.

Execução positiva pré-correção: **Não executado**, porque a recusa temporária e `reconcile_only=True` já são falhas conhecidas da CLI, documentadas na proposta; não repetir para confirmar. Implementação e prova positiva ficam após G3 humano. Não usar import manual como contorno operacional, nem recursos compartilhados para prova descartável. Nenhuma API paga.

Oráculo de embeddings: observar `task_type` efetivo no payload do transporte. Separação 22/6 é hipótese, não fato consolidado; discrepância deve bloquear pacote numérico e preservar evidência, sem ajustar contagem até passar. Os 3 juízos devem ser relacionados à triagem real, não substituídos por número arbitrário.

## Estado das evidências

| Critério | Status | Referência |
| --- | --- | --- |
| Preparação seletiva do snapshot | Passou | snapshot-verificacao.txt (239 OK) |
| CLI-01–08 preparação/coleta | Não executado | aguardando resultado do worker Google |
| Prova positiva pré-correção | Não executado | recusa conhecida; não rerodada |
| Implementação CLI | Não executado | gate G3 pendente |
| Revisão independente | Não executado | após pacote entregue |
| Execução paga | Não executado | proibida nesta tarefa |
