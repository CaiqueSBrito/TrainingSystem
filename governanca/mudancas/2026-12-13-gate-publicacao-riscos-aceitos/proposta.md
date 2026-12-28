---
id: 2026-12-13-gate-publicacao-riscos-aceitos
titulo: Tratar riscos aceitos sem ocultar o resultado do OSV
trilha: padrao
estado: em-andamento
aprovacao: { por: humano, em: 2026-12-13, palavras: "Aprovo" }
---

## Por quê

A [ADR-0022](../../../docs/adr/0022-riscos-aceitos-dependencias-avaliacao.md) aceita cinco avisos de duas dependências da avaliação, mas mantém a varredura em Falhou. O CI depende do resultado bruto para publicar e promover; o aceite documentado não libera o release. O humano respondeu «Sim» ao pedido para **preparar** esta mudança, sem autorização para editar ou operar o CI.

## O que muda

- Preservar a varredura bruta dos dois lockfiles, os cinco avisos visíveis e seu status real. Separar o veredito de elegibilidade de release do resultado bruto.
- A elegibilidade exige relatório válido e completo do scanner. Aceitar varredura limpa ou, se houver achados, somente o conjunto exato dos cinco avisos identificados na ADR-0022, vinculado às versões `orjson` 3.13.0 e `diskcache` 5.6.3 em `uv.lock`. Falhar fechado para avisos novos, dados ambíguos, erro de ferramenta, relatório ausente/incompleto ou associação divergente.
- Exigir evidência verificável de ausência dos dois pacotes nas quatro imagens de produção (`api`, `worker`, `web`, `backup`), vinculada aos mesmos digests candidatos. Preservar a varredura das imagens e bloquear promoção sem evidência íntegra para todos os digests. Não reutilizar prova de outra revisão ou imagem.

## Fora do escopo

Suprimir avisos, tirar lockfile da varredura, alterar versões/dependências, liberar avisos adicionais, mudar a política de vulnerabilidades das imagens ou executar push, publicação, promoção ou deploy.

## Riscos

Sucesso do gate não equivale a varredura limpa. Distinguir falha operacional de achados reportados, vincular os artefatos à mesma execução e impedir que conteúdo do relatório seja interpretado como instrução ou código. Qualquer ampliação da exceção volta ao humano.
