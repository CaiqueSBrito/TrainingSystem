# Oito preflights T-045 — diagnóstico separado da T-049

Status histórico: **Falhou** nos oito casos da execução anterior, preservada em `../implementacao/pytest.xml`. Esta rodada não edita `chat.py`, os testes T-045, contratos, nem a evidência anterior.

Retificação explícita do relatório anterior: `RequestAdmission` está em **`packages/generation/src/training_generation/chat.py:658`**, não em `packages/llm/src/training_llm/__init__.py`. O método chamado pelos dois últimos casos é `acquire()`, não `take()`. A referência incorreta e o resultado **Falhou** permanecem no artefato histórico; este documento corrige a localização e o nome para orientar o dono da T-045.

| Casos congelados | Quantidade | Causa observada no código atual |
| --- | ---: | --- |
| `test_r5_exact_capacity_reserves_initial_judge_and_one_repair[13-True]` e `[12-False]` | 2 | A classe não implementa `preflight`; ambos param em `AttributeError`, antes de avaliar a capacidade. |
| `test_r5_spacing_boundary_uses_existing_absolute_deadline[136.0-False]`, `[136.001-True]`, `[100.0-False]` | 3 | Mesmo método ausente; não há cálculo do último início nem recusa no limite do deadline. |
| `test_r5_preflight_includes_wait_until_next_available_slot` | 1 | Mesmo método ausente; não há preflight que inclua a espera até `next`. |
| `test_r5_future_slot_beyond_turn_deadline_is_not_admitted_or_slept` | 1 | `acquire` só confere orçamento, calcula `max(now,next)`, incrementa `calls`/`next` e dorme; não consulta o deadline do turno antes de consumir a admissão/esperar. O teste detecta `sleep` indevido. |
| `test_r5_oversleep_rechecks_deadline_before_returning_admission` | 1 | Depois de `sleep`, `acquire` retorna sem reler o relógio/deadline; o oversleep controlado atravessa o prazo e não gera a exceção exigida. |

São seis falhas por ausência de método e duas por admissão sem guarda de prazo. Inspeção da composição atual também não encontra chamada a `admission.preflight` na pipeline: os pontos presentes são `acquire` e `select_mode`. Isso diagnostica a lacuna atual; não atribui uma causa histórica a outro worker nem aprova sua correção nesta tarefa.

A implementação esperada já está especificada pelos casos congelados: preflight sem consumir estado, reserva conservadora de slots incluindo reparo e juízes, cálculo do último início com espera e igualdade recusada, guarda de prazo antes de admitir/dormir e após dormir. O dono da T-045 deve implementar esses comportamentos e verificar sua integração sob a autorização correspondente. Nenhum caso deve ser ajustado para aceitar o comportamento atual.

O hash de `chat.py` e de cada caso T-045 consta em `entrada.sha256.json`; a verificação final desta rodada documenta a preservação. A nova focal executa esses oito casos separadamente identificados no JUnit, sem converter uma eventual T-049 verde em aprovação do preflight.
