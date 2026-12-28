# T-055 R2 — C5/C6 histórico, execução direta isolada

**Status: Passou.** Uma execução direta do nó histórico `infra/tests/test_dep_aud_sup_borda_ci.py::test_c5_c6_ci_grafo_scanner_oci_candidata_e_promocao_sem_rebuild` sobre a worktree R2 `T-055-r2-falha-fechada`; resultado `1 passed in 0.22s`, exit `0`. O arquivo do caso histórico conferiu byte a byte com o checkout principal. A focal R2 de 56 casos não foi repetida. A lacuna escrita no relatório original do executor descrevia sua execução e foi preservada.

A execução usou Python 3.13.18 e pytest 9.2.0 já instalados, sem instalação/download. `bubblewrap --unshare-all` isolou a rede e os namespaces; worktree, runtime Python e venv foram montados somente leitura, com ambiente vazio salvo PATH, HOME/TMP e controles do pytest. `/run` privado sem socket do Docker, sem checkout principal, home, `.env` ou credenciais montados. Só o diretório novo de provas foi gravável além do `/tmp` privado. O primeiro pré-voo do sandbox parou antes de importar pytest por faltar o alias absoluto do runtime Python; a inclusão somente leitura do alias resolveu a pré-condição, sem repetir caso executado.

Processo no sandbox: `/venv/bin/python -m pytest -q -p no:cacheprovider --junitxml=/evidence/c5-c6-historico.xml <nó acima>`. [Saída](c5-c6-historico.txt) · [JUnit](c5-c6-historico.xml) · [exit](c5-c6-historico.exit).

O teste histórico cobre grafo e assertivas de promoção isolada com `docker` dublado, sem daemon/registry/scan/promoção reais. `actionlint` não estava instalado no PATH da prova. O resultado não comprova o caminho de consumo de evidência no runner, não resolve os achados R1 por si só, não autoriza integrar o CI antes da revisão nem libera publicação/G4.
