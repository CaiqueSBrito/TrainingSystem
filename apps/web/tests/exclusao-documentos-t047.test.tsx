/**
 * T-047 (G3): testes de componente para exclusão de documento pelo titular
 * (DEP-LGPD-001; deltas-desenho-r2.md R2-05 e R2-15; WEB-TXT-001).
 *
 * Dublê restrito à fronteira de rede (fetch) para validar:
 * - confirmação explícita em diálogo + campo `type="password"` + cabeçalho X-CSRF-Token;
 * - corpo fechado `{ current_password }` sem owner_id, versão ou payload de fila;
 * - HTTP 202 `{ receipt_id, status: "cleanup_pending" }` exigindo mensagem inequívoca
 *   de limpeza pendente e rejeitando alegação de conclusão, sem inventar polling por receipt_id;
 * - documento sem `document_version_id` usando o mesmo fluxo 202 sem erro;
 * - recuperação de CSRF após recarga (F5), bloqueio em 503 e redirecionamento em 401 de GET /api/auth/csrf;
 * - erros recuperáveis (400, 403, 404, 409, 503) e 401 sessão expirada;
 * - nome de arquivo renderizado somente como texto dentro do diálogo de confirmação.
 *
 * Dados exclusivos de teste; nenhuma chamada externa ou alteração de OpenAPI.
 */

import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../src/api/schema";

type DocumentoPedido = components["schemas"]["DocumentoPedido"];
type ListaDocumentos = components["schemas"]["ListaDocumentos"];

const pushMock = vi.fn();
const replaceMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock,
    replace: replaceMock,
    refresh: vi.fn(),
  }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/documentos",
}));

const SENHA_TESTE = "senha-atual-exclusao-doc-t047";
const CSRF_TESTE = "csrf-exclusao-doc-t047";
const RECEIPT_PRONTO = "91111111-1111-4111-8111-111111111111";
const RECEIPT_SEM_VERSAO = "91111111-1111-4111-8111-222222222222";

interface CapturedRequest {
  url: string;
  method: string;
  headers: Headers;
  bodyText: string;
}

function jsonResponse(body: unknown, status = 200, extraHeaders?: Record<string, string>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json",
      ...extraHeaders,
    },
  });
}

function pedidoTeste(overrides: Partial<DocumentoPedido> = {}): DocumentoPedido {
  return {
    pedido_id: "71111111-1111-4111-8111-111111111111",
    nome_arquivo: "apostila-sintetica-t047.md",
    formato: "markdown",
    tamanho_bytes: 1024,
    estado: "pronto",
    motivo: null,
    document_version_id: "81111111-1111-4111-8111-111111111111",
    criado_em: "2026-12-03T12:00:00Z",
    atualizado_em: "2026-12-03T12:05:00Z",
    ...overrides,
  };
}

function getConfirmationDialog(): HTMLElement {
  return screen.queryByRole("alertdialog") ?? screen.getByRole("dialog");
}

function expectPendingCleanupNotice(text: string | null | undefined): void {
  const content = (text ?? "").trim();
  expect(content.length).toBeGreaterThan(0);
  // Exige indicação inequívoca de limpeza/remoção pendente ou em andamento (assíncrona).
  expect(content).toMatch(/limpeza|remo[çc][aã]o|exclus[aã]o/i);
  expect(content).toMatch(/pendente|em andamento|em segundo plano|aguardando/i);
  // Rejeita qualquer alegação de exclusão concluída/finalizada.
  expect(content).not.toMatch(
    /conclu[íi]d[ao]|finalizad[ao]|complet[ao]|definitivamente\s+(?:apagad|exclu[íi]d|removid)|(?:conta|documento)\s+(?:exclu[íi]d|apagad|removid)[ao]\s+com\s+sucesso|totalmente\s+(?:apagad|exclu[íi]d|removid)/i,
  );
}

async function captureRequest(
  input: RequestInfo | URL,
  init?: RequestInit,
): Promise<CapturedRequest> {
  const url =
    typeof input === "string"
      ? input
      : input instanceof URL
        ? input.toString()
        : input.url;

  const method = init?.method
    ? init.method.toUpperCase()
    : typeof Request !== "undefined" && input instanceof Request
      ? input.method.toUpperCase()
      : "GET";

  const headers = new Headers();
  if (typeof Request !== "undefined" && input instanceof Request) {
    input.headers.forEach((value, key) => headers.set(key, value));
  }
  if (init?.headers) {
    new Headers(init.headers).forEach((value, key) => headers.set(key, value));
  }

  let bodyText = "";
  if (typeof init?.body === "string") {
    bodyText = init.body;
  } else if (typeof Request !== "undefined" && input instanceof Request) {
    bodyText = await input.clone().text();
  }

  return { url, method, headers, bodyText };
}

beforeEach(async () => {
  pushMock.mockReset();
  replaceMock.mockReset();
  window.localStorage.clear();
  window.sessionStorage.clear();
  const csrf = await import("../src/api/csrf");
  csrf.clearCsrfToken();
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("DEP-LGPD-001 — Exclusão de documento em DocumentsPanel", () => {
  it("T047-DOC-01: exige confirmação explícita em diálogo e campo senha (type=password) antes de chamar DELETE /api/documents/{id}", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_TESTE);

    const doc = pedidoTeste();
    const captured: CapturedRequest[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured.push(req);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [doc] } satisfies ListaDocumentos);
      }
      throw new Error(`Requisição inesperada sem confirmação/senha: ${req.method} ${req.url}`);
    });

    const { DocumentsPanel } = await import("../src/components/documents/DocumentsPanel");
    const user = userEvent.setup();
    render(<DocumentsPanel />);

    expect(await screen.findByText(doc.nome_arquivo)).toBeInTheDocument();

    // Abrir confirmação de exclusão não dispara DELETE imediatamente.
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));
    expect(captured.filter((r) => r.method === "DELETE")).toHaveLength(0);

    const dialog = getConfirmationDialog();
    expect(within(dialog).getByText(doc.nome_arquivo, { exact: false })).toBeInTheDocument();

    const campoSenha = within(dialog).getByLabelText(/senha atual/i);
    expect(campoSenha).toHaveAttribute("type", "password");

    // Tentar confirmar sem preencher a senha atual bloqueia no cliente.
    const confirmBtn = within(dialog).getByRole("button", {
      name: /confirmar exclus|excluir documento/i,
    });
    await user.click(confirmBtn);
    expect(await within(dialog).findByRole("alert")).toBeInTheDocument();
    expect(captured.filter((r) => r.method === "DELETE")).toHaveLength(0);

    // Cancelar fecha o diálogo mantendo o documento intacto na lista.
    await user.click(within(dialog).getByRole("button", { name: /cancelar/i }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(screen.getByText(doc.nome_arquivo)).toBeInTheDocument();
    expect(captured.filter((r) => r.method === "DELETE")).toHaveLength(0);
  });

  it("T047-DOC-02: envia corpo fechado {current_password} com X-CSRF-Token, exige mensagem inequívoca de 202 pendente e não inventa polling", async () => {
    vi.useFakeTimers();

    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_TESTE);

    const docAlvo = pedidoTeste({
      pedido_id: "71111111-1111-4111-8111-111111111111",
      nome_arquivo: "resumo-anatomia-t047.md",
      estado: "pronto",
      document_version_id: "81111111-1111-4111-8111-111111111111",
    });
    const docMantido = pedidoTeste({
      pedido_id: "72222222-2222-4222-8222-222222222222",
      nome_arquivo: "resumo-fisiologia-t047.md",
      estado: "pronto",
      document_version_id: "82222222-2222-4222-8222-222222222222",
    });

    const captured: CapturedRequest[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured.push(req);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [docAlvo, docMantido] } satisfies ListaDocumentos);
      }
      if (req.method === "DELETE" && req.url.includes(`/api/documents/${docAlvo.pedido_id}`)) {
        return jsonResponse(
          { receipt_id: RECEIPT_PRONTO, status: "cleanup_pending" },
          202,
          { "cache-control": "no-store" },
        );
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { DocumentsPanel } = await import("../src/components/documents/DocumentsPanel");
    render(<DocumentsPanel />);

    await act(async () => {
      await Promise.resolve();
    });

    const itemAlvo = screen.getByText(docAlvo.nome_arquivo).closest("li");
    expect(itemAlvo).not.toBeNull();
    fireEvent.click(within(itemAlvo!).getByRole("button", { name: /excluir|apagar/i }));

    const dialog = getConfirmationDialog();
    const campoSenha = within(dialog).getByLabelText(/senha atual/i);
    expect(campoSenha).toHaveAttribute("type", "password");
    fireEvent.change(campoSenha, { target: { value: SENHA_TESTE } });

    const confirmBtn = within(dialog).getByRole("button", {
      name: /confirmar exclus|excluir documento/i,
    });
    await act(async () => {
      fireEvent.click(confirmBtn);
      await Promise.resolve();
    });

    const deleteCalls = captured.filter((r) => r.method === "DELETE");
    expect(deleteCalls).toHaveLength(1);
    const del = deleteCalls[0]!;
    expect(del.url).toContain(`/api/documents/${docAlvo.pedido_id}`);
    expect(del.url).not.toContain(SENHA_TESTE);
    expect(del.headers.get("X-CSRF-Token")).toBe(CSRF_TESTE);

    const parsedBody = JSON.parse(del.bodyText) as Record<string, unknown>;
    expect(Object.keys(parsedBody)).toEqual(["current_password"]);
    expect(parsedBody.current_password).toBe(SENHA_TESTE);

    // Documento removido da lista; documento independente preservado.
    expect(screen.queryByText(docAlvo.nome_arquivo)).not.toBeInTheDocument();
    expect(screen.getByText(docMantido.nome_arquivo)).toBeInTheDocument();

    // HTTP 202 exibido com mensagem inequívoca de limpeza pendente, rejeitando alegação de conclusão.
    const statusBanner = screen.getByRole("status");
    expectPendingCleanupNotice(statusBanner.textContent);

    // Sessão atual e CSRF permanecem ativos; nenhum dado sensível em storage.
    expect(csrf.getCsrfToken()).toBe(CSRF_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();
    expect(pushMock).not.toHaveBeenCalled();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);

    // Não existe polling inventado por receipt_id após 202.
    const totalCallsAfterDelete = captured.length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15_000);
    });
    expect(captured.length).toBe(totalCallsAfterDelete);
    expect(
      captured.some(
        (r) =>
          r.url.includes(RECEIPT_PRONTO) ||
          r.url.includes("receipt") ||
          r.url.includes("erasure") ||
          r.url.includes("cleanup"),
      ),
    ).toBe(false);
  });

  it("T047-DOC-03 (R2-05/R2-15): trata 202 de documento sem document_version_id como limpeza pendente sem erro", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_TESTE);

    const docSemVersao = pedidoTeste({
      pedido_id: "73333333-3333-4333-8333-333333333333",
      nome_arquivo: "rascunho-recusado-t047.md",
      estado: "recusado",
      motivo: "injecao_detectada",
      document_version_id: null,
    });

    const captured: CapturedRequest[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured.push(req);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [docSemVersao] } satisfies ListaDocumentos);
      }
      if (req.method === "DELETE" && req.url.includes(`/api/documents/${docSemVersao.pedido_id}`)) {
        return jsonResponse(
          { receipt_id: RECEIPT_SEM_VERSAO, status: "cleanup_pending" },
          202,
          { "cache-control": "no-store" },
        );
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { DocumentsPanel } = await import("../src/components/documents/DocumentsPanel");
    const user = userEvent.setup();
    render(<DocumentsPanel />);

    expect(await screen.findByText(docSemVersao.nome_arquivo)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));
    const dialog = getConfirmationDialog();
    await user.type(within(dialog).getByLabelText(/senha atual/i), SENHA_TESTE);
    await user.click(
      within(dialog).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );

    await waitFor(() => {
      expect(screen.queryByText(docSemVersao.nome_arquivo)).not.toBeInTheDocument();
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expectPendingCleanupNotice(screen.getByRole("status").textContent);

    const del = captured.find((r) => r.method === "DELETE");
    expect(del).toBeDefined();
    expect(Object.keys(JSON.parse(del!.bodyText) as Record<string, unknown>)).toEqual([
      "current_password",
    ]);
  });

  it("T047-DOC-04: recupera CSRF via GET /api/auth/csrf após recarga, bloqueia DELETE em 503 e redireciona em 401 do /auth/csrf", async () => {
    const doc = pedidoTeste();
    const captured: CapturedRequest[] = [];

    // Caso 1: memória vazia -> recupera CSRF e envia DELETE.
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured.push(req);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [doc] } satisfies ListaDocumentos);
      }
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-recuperado-doc-t047" });
      }
      if (req.method === "DELETE" && req.url.includes(`/api/documents/${doc.pedido_id}`)) {
        return jsonResponse({ receipt_id: RECEIPT_PRONTO, status: "cleanup_pending" }, 202);
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { DocumentsPanel } = await import("../src/components/documents/DocumentsPanel");
    const user = userEvent.setup();
    const { unmount } = render(<DocumentsPanel />);

    expect(await screen.findByText(doc.nome_arquivo)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));
    const dialog1 = getConfirmationDialog();
    await user.type(within(dialog1).getByLabelText(/senha atual/i), SENHA_TESTE);
    await user.click(
      within(dialog1).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );

    await waitFor(() => {
      expect(screen.queryByText(doc.nome_arquivo)).not.toBeInTheDocument();
    });
    const del = captured.find((r) => r.method === "DELETE");
    expect(del?.headers.get("X-CSRF-Token")).toBe("csrf-recuperado-doc-t047");
    unmount();

    // Caso 2: GET /api/auth/csrf falha com 503 -> não emite DELETE e mantém documento.
    const csrf = await import("../src/api/csrf");
    csrf.clearCsrfToken();
    const captured503: CapturedRequest[] = [];
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured503.push(req);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [doc] } satisfies ListaDocumentos);
      }
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ detail: "Serviço indisponível" }, 503);
      }
      throw new Error(`DELETE não deveria ser enviado sem CSRF: ${req.method} ${req.url}`);
    });

    const { unmount: unmount503 } = render(<DocumentsPanel />);
    expect(await screen.findByText(doc.nome_arquivo)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));
    const dialog2 = getConfirmationDialog();
    await user.type(within(dialog2).getByLabelText(/senha atual/i), SENHA_TESTE);
    await user.click(
      within(dialog2).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(captured503.filter((r) => r.method === "DELETE")).toHaveLength(0);
    expect(screen.getByText(doc.nome_arquivo)).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();
    unmount503();

    // Caso 3: token ausente em memória e GET /api/auth/csrf retorna 401 -> não emite DELETE,
    // limpa CSRF e redireciona para /entrar?sessao_expirada=1.
    replaceMock.mockReset();
    csrf.clearCsrfToken();
    const captured401: CapturedRequest[] = [];
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured401.push(req);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [doc] } satisfies ListaDocumentos);
      }
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ detail: "Unauthorized" }, 401);
      }
      throw new Error(`DELETE não deveria ser enviado após 401 de /auth/csrf: ${req.method} ${req.url}`);
    });

    render(<DocumentsPanel />);
    expect(await screen.findByText(doc.nome_arquivo)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));
    const dialog3 = getConfirmationDialog();
    await user.type(within(dialog3).getByLabelText(/senha atual/i), SENHA_TESTE);
    await user.click(
      within(dialog3).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/entrar?sessao_expirada=1");
    });
    expect(captured401.filter((r) => r.method === "DELETE")).toHaveLength(0);
    expect(csrf.getCsrfToken()).toBeNull();
  });

  it("T047-DOC-05: trata erros recuperáveis (400 senha incorreta com nova tentativa, 409 em processamento, 404, 403/503) e 401 sessão expirada", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_TESTE);

    const doc = pedidoTeste();
    let deleteAttempt = 0;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [doc] } satisfies ListaDocumentos);
      }
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-renovado-t047" });
      }
      if (req.method === "DELETE" && req.url.includes(`/api/documents/${doc.pedido_id}`)) {
        deleteAttempt += 1;
        if (deleteAttempt === 1) {
          return jsonResponse({ detail: "INVALID_CURRENT_PASSWORD" }, 400);
        }
        if (deleteAttempt === 2) {
          return jsonResponse({ detail: "DOCUMENT_IN_PROCESSING" }, 409);
        }
        if (deleteAttempt === 3) {
          return jsonResponse({ detail: "Not Found" }, 404);
        }
        if (deleteAttempt === 4) {
          return jsonResponse({ detail: "Service Unavailable" }, 503);
        }
        return jsonResponse({ receipt_id: RECEIPT_PRONTO, status: "cleanup_pending" }, 202);
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { DocumentsPanel } = await import("../src/components/documents/DocumentsPanel");
    const user = userEvent.setup();
    const { unmount } = render(<DocumentsPanel />);

    expect(await screen.findByText(doc.nome_arquivo)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));
    const dialog = getConfirmationDialog();

    // 1) 400 senha incorreta -> erro recuperável, mantém documento e sessão.
    await user.type(within(dialog).getByLabelText(/senha atual/i), "senha-errada-t047");
    await user.click(
      within(dialog).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );
    const alerta400 = await screen.findByRole("alert");
    expect(alerta400.textContent).toMatch(/senha/i);
    expect(screen.getByText(doc.nome_arquivo)).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();

    // 2) 409 em processamento -> erro recuperável, mantém documento e sessão.
    const campoSenha = within(dialog).getByLabelText(/senha atual/i);
    await user.clear(campoSenha);
    await user.type(campoSenha, SENHA_TESTE);
    await user.click(
      within(dialog).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );
    const alerta409 = await screen.findByRole("alert");
    expect(alerta409.textContent).toMatch(/processamento|andamento|aguarde|tente novamente/i);
    expect(screen.getByText(doc.nome_arquivo)).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();

    // 3) 404 -> erro recuperável sem redirecionar nem vazar dados de outro titular.
    await user.click(
      within(dialog).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();

    // 4) 503 indisponível -> erro recuperável, mantém documento e permite nova tentativa.
    await user.click(
      within(dialog).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByText(doc.nome_arquivo)).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();

    // 5) Nova tentativa bem-sucedida (202) conclui apenas a aceitação com limpeza pendente.
    await user.click(
      within(dialog).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );
    await waitFor(() => {
      expect(screen.queryByText(doc.nome_arquivo)).not.toBeInTheDocument();
    });
    expectPendingCleanupNotice(screen.getByRole("status").textContent);
    unmount();

    // 403 CSRF persistente -> erro recuperável sem expulsar para /entrar e mantendo documento.
    csrf.setCsrfToken("csrf-expirado-doc-t047");
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [doc] } satisfies ListaDocumentos);
      }
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-renovado-doc-t047" });
      }
      if (req.method === "DELETE" && req.url.includes(`/api/documents/${doc.pedido_id}`)) {
        return jsonResponse({ detail: "CSRF inválido" }, 403);
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { unmount: unmount403 } = render(<DocumentsPanel />);
    expect(await screen.findByText(doc.nome_arquivo)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));
    const dialog403 = getConfirmationDialog();
    await user.type(within(dialog403).getByLabelText(/senha atual/i), SENHA_TESTE);
    await user.click(
      within(dialog403).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByText(doc.nome_arquivo)).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();
    unmount403();

    // 401 sessão expirada -> limpa CSRF em memória e redireciona para /entrar?sessao_expirada=1.
    csrf.setCsrfToken(CSRF_TESTE);
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      if (req.method === "GET" && req.url.includes("/api/documents")) {
        return jsonResponse({ documentos: [doc] } satisfies ListaDocumentos);
      }
      if (req.method === "DELETE" && req.url.includes(`/api/documents/${doc.pedido_id}`)) {
        return jsonResponse({ detail: "Unauthorized" }, 401);
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    render(<DocumentsPanel />);
    expect(await screen.findByText(doc.nome_arquivo)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));
    const dialog401 = getConfirmationDialog();
    await user.type(within(dialog401).getByLabelText(/senha atual/i), SENHA_TESTE);
    await user.click(
      within(dialog401).getByRole("button", { name: /confirmar exclus|excluir documento/i }),
    );

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/entrar?sessao_expirada=1");
    });
    expect(csrf.getCsrfToken()).toBeNull();
  });

  it("T047-DOC-06 (WEB-TXT-001): renderiza nome de arquivo malicioso somente como texto dentro do diálogo de confirmação", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_TESTE);

    const payloadXss = "<img src=x onerror=alert(1)>-doc-t047.md";
    const docXss = pedidoTeste({ nome_arquivo: payloadXss });

    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      jsonResponse({ documentos: [docXss] } satisfies ListaDocumentos),
    );

    const { DocumentsPanel } = await import("../src/components/documents/DocumentsPanel");
    const user = userEvent.setup();
    render(<DocumentsPanel />);

    expect(await screen.findByText(payloadXss)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /excluir|apagar/i }));

    // Verificação estritamente restrita ao diálogo de confirmação.
    const dialog = getConfirmationDialog();
    expect(within(dialog).getByText(payloadXss, { exact: false })).toBeInTheDocument();
    expect(dialog.querySelector("img")).toBeNull();
  });
});
