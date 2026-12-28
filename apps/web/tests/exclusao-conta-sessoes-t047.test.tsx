/**
 * T-047 (G3): testes de componente para exclusão da própria conta e encerramento
 * de todas as outras sessões (DEP-LGPD-001, DEP-SEN-001; deltas-desenho-r2.md R2-15).
 *
 * Dublê restrito à fronteira de rede (fetch) para validar:
 * - DeleteAccountForm (`DELETE /api/users/me`):
 *   - confirmação explícita (caixa de ciência) + campo `type="password"` + X-CSRF-Token;
 *   - corpo fechado `{ current_password }` sem owner_id nem campos extras;
 *   - HTTP 202 `{ receipt_id, status: "cleanup_pending" }`: limpa sessão/CSRF/storage local,
 *     redireciona para `/entrar` sem sessão/token/senha/recibo na URL e, após desmontar a
 *     origem e montar a página de destino (`LoginForm`), exibe mensagem inequívoca de limpeza
 *     pendente rejeitando alegação de conclusão, sem inventar polling por receipt_id;
 *   - recuperação de CSRF após F5, bloqueio em 503 e redirecionamento em 401 de GET /api/auth/csrf;
 *   - erros recuperáveis (400, 403, 409, 429, 503, rede) e 401 sessão expirada.
 * - SessionsPanel (`POST /api/auth/logout-all`):
 *   - envio de X-CSRF-Token, tratamento de 204 preservando sessão atual e CSRF;
 *   - recuperação de CSRF após F5, bloqueio em 503 e redirecionamento em 401 de GET /api/auth/csrf;
 *   - erros recuperáveis (403, 429, 503, rede) sem derrubar sessão atual + 401.
 *
 * Dados exclusivos de teste; nenhuma chamada externa ou alteração de OpenAPI.
 */

import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const pushMock = vi.fn();
const replaceMock = vi.fn();
let currentSearchParams = new URLSearchParams();
let currentPathname = "/conta/senha";

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock,
    replace: replaceMock,
    refresh: vi.fn(),
  }),
  useSearchParams: () => currentSearchParams,
  usePathname: () => currentPathname,
}));

const SENHA_CONTA_TESTE = "senha-atual-exclusao-conta-t047";
const CSRF_CONTA_TESTE = "csrf-exclusao-conta-t047";
const CSRF_SESSOES_TESTE = "csrf-sessoes-ativas-t047";
const RECEIPT_CONTA = "92222222-2222-4222-8222-222222222222";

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
  currentSearchParams = new URLSearchParams();
  currentPathname = "/conta/senha";
  window.localStorage.clear();
  window.sessionStorage.clear();
  const csrf = await import("../src/api/csrf");
  csrf.clearCsrfToken();
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("DEP-LGPD-001 — Exclusão da própria conta (DeleteAccountForm)", () => {
  it("T047-CTA-01: exige confirmação explícita e campo senha (type=password) antes de chamar DELETE /api/users/me", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_CONTA_TESTE);

    const fetchMock = vi.spyOn(globalThis, "fetch");
    const { DeleteAccountForm } = await import("../src/components/auth/DeleteAccountForm");
    const user = userEvent.setup();
    render(<DeleteAccountForm />);

    const campoSenha = screen.getByLabelText(/senha atual/i);
    expect(campoSenha).toHaveAttribute("type", "password");

    // 1) Sem confirmação e sem senha -> não chama a API.
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    // 2) Com senha mas sem marcar a confirmação explícita -> não chama a API.
    await user.type(campoSenha, SENHA_CONTA_TESTE);
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    // 3) Com confirmação marcada mas senha limpa -> não chama a API.
    await user.clear(campoSenha);
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("T047-CTA-02: envia corpo fechado {current_password} com X-CSRF-Token, limpa sessão, redireciona sem sessão/recibo na URL e exibe 202 pendente na página de destino após desmontar origem", async () => {
    vi.useFakeTimers();

    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_CONTA_TESTE);
    window.sessionStorage.setItem("residuo-teste-t047", "valor-sintetico");

    const captured: CapturedRequest[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured.push(req);
      if (req.method === "DELETE" && req.url.includes("/api/users/me")) {
        return jsonResponse(
          { receipt_id: RECEIPT_CONTA, status: "cleanup_pending" },
          202,
          { "cache-control": "no-store" },
        );
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { DeleteAccountForm } = await import("../src/components/auth/DeleteAccountForm");
    const { unmount } = render(<DeleteAccountForm />);

    const campoSenha = screen.getByLabelText(/senha atual/i);
    expect(campoSenha).toHaveAttribute("type", "password");
    fireEvent.change(campoSenha, {
      target: { value: SENHA_CONTA_TESTE },
    });
    fireEvent.click(screen.getByRole("checkbox"));

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
      await Promise.resolve();
    });

    expect(captured).toHaveLength(1);
    const del = captured[0]!;
    expect(del.method).toBe("DELETE");
    expect(del.url).toContain("/api/users/me");
    expect(del.url).not.toContain(SENHA_CONTA_TESTE);
    expect(del.headers.get("X-CSRF-Token")).toBe(CSRF_CONTA_TESTE);

    const parsedBody = JSON.parse(del.bodyText) as Record<string, unknown>;
    expect(Object.keys(parsedBody)).toEqual(["current_password"]);
    expect(parsedBody.current_password).toBe(SENHA_CONTA_TESTE);

    // Sessão local limpa após aceitação 202.
    expect(csrf.getCsrfToken()).toBeNull();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);

    // Redireciona para /entrar sem vazar sessão, token, senha ou recibo na URL.
    expect(replaceMock).toHaveBeenCalledTimes(1);
    const targetUrl = String(replaceMock.mock.calls[0]?.[0] ?? "");
    expect(targetUrl).toMatch(/^\/entrar(\?|$)/);
    expect(targetUrl).not.toContain(SENHA_CONTA_TESTE);
    expect(targetUrl).not.toContain(RECEIPT_CONTA);
    expect(targetUrl).not.toContain(CSRF_CONTA_TESTE);
    expect(targetUrl).not.toMatch(/receipt|recibo|session|sessao|token|csrf|password|senha/i);

    // Desmonta a origem e monta a página de destino (/entrar -> LoginForm) com os query params reais.
    unmount();
    const parsedTarget = new URL(targetUrl, "http://localhost");
    currentPathname = parsedTarget.pathname;
    currentSearchParams = parsedTarget.searchParams;

    const { LoginForm } = await import("../src/components/auth/LoginForm");
    render(<LoginForm />);

    // A página de destino exibe mensagem inequívoca de limpeza pendente e rejeita alegação de conclusão.
    const statusBanner = screen.getByRole("status");
    expectPendingCleanupNotice(statusBanner.textContent);

    // Nenhum polling inventado após aceitar exclusão da conta.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15_000);
    });
    expect(captured).toHaveLength(1);
  });

  it("T047-CTA-03: recupera CSRF via GET /api/auth/csrf após recarga, bloqueia DELETE em 503 e redireciona em 401 do /auth/csrf", async () => {
    const captured: CapturedRequest[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured.push(req);
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-recuperado-conta-t047" });
      }
      if (req.method === "DELETE" && req.url.includes("/api/users/me")) {
        return jsonResponse({ receipt_id: RECEIPT_CONTA, status: "cleanup_pending" }, 202);
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { DeleteAccountForm } = await import("../src/components/auth/DeleteAccountForm");
    const user = userEvent.setup();
    const { unmount } = render(<DeleteAccountForm />);

    await user.type(screen.getByLabelText(/senha atual/i), SENHA_CONTA_TESTE);
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalled();
    });
    const del = captured.find((r) => r.method === "DELETE");
    expect(del?.headers.get("X-CSRF-Token")).toBe("csrf-recuperado-conta-t047");
    unmount();

    // Se GET /api/auth/csrf falhar com 503, não emite DELETE nem redireciona.
    replaceMock.mockReset();
    const csrf = await import("../src/api/csrf");
    csrf.clearCsrfToken();
    const captured503: CapturedRequest[] = [];
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured503.push(req);
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ detail: "Serviço indisponível" }, 503);
      }
      throw new Error(`DELETE não deveria ser enviado sem CSRF: ${req.method} ${req.url}`);
    });

    const { unmount: unmount503 } = render(<DeleteAccountForm />);
    await user.type(screen.getByLabelText(/senha atual/i), SENHA_CONTA_TESTE);
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(captured503.filter((r) => r.method === "DELETE")).toHaveLength(0);
    expect(replaceMock).not.toHaveBeenCalled();
    unmount503();

    // Token ausente em memória e GET /api/auth/csrf retorna 401 -> não emite DELETE,
    // limpa CSRF e redireciona para /entrar?sessao_expirada=1.
    replaceMock.mockReset();
    csrf.clearCsrfToken();
    const captured401: CapturedRequest[] = [];
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured401.push(req);
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ detail: "Unauthorized" }, 401);
      }
      throw new Error(`DELETE não deveria ser enviado após 401 de /auth/csrf: ${req.method} ${req.url}`);
    });

    render(<DeleteAccountForm />);
    await user.type(screen.getByLabelText(/senha atual/i), SENHA_CONTA_TESTE);
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/entrar?sessao_expirada=1");
    });
    expect(captured401.filter((r) => r.method === "DELETE")).toHaveLength(0);
    expect(csrf.getCsrfToken()).toBeNull();
  });

  it("T047-CTA-04: trata erros recuperáveis (400, 409, 403 persistente, 429, 503, rede) mantendo sessão e 401 redirecionando", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_CONTA_TESTE);

    let attempt = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      if (req.method === "DELETE" && req.url.includes("/api/users/me")) {
        attempt += 1;
        if (attempt === 1) {
          return jsonResponse({ detail: "INVALID_CURRENT_PASSWORD" }, 400);
        }
        if (attempt === 2) {
          return jsonResponse({ detail: "DOCUMENT_IN_PROCESSING" }, 409);
        }
        if (attempt === 3) {
          return jsonResponse({ detail: "Too Many Requests" }, 429);
        }
        if (attempt === 4) {
          return jsonResponse({ detail: "Service Unavailable" }, 503);
        }
        if (attempt === 5) {
          throw new TypeError("Failed to fetch");
        }
        return jsonResponse({ receipt_id: RECEIPT_CONTA, status: "cleanup_pending" }, 202);
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { DeleteAccountForm } = await import("../src/components/auth/DeleteAccountForm");
    const user = userEvent.setup();
    const { unmount } = render(<DeleteAccountForm />);

    await user.type(screen.getByLabelText(/senha atual/i), "senha-incorreta-t047");
    await user.click(screen.getByRole("checkbox"));

    // 1) 400 senha incorreta -> erro recuperável, mantém sessão/CSRF.
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect((await screen.findByRole("alert")).textContent).toMatch(/senha/i);
    expect(csrf.getCsrfToken()).toBe(CSRF_CONTA_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();

    // 2) 409 documento em processamento -> erro recuperável, mantém sessão/CSRF.
    const campoSenha = screen.getByLabelText(/senha atual/i);
    await user.clear(campoSenha);
    await user.type(campoSenha, SENHA_CONTA_TESTE);
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect((await screen.findByRole("alert")).textContent).toMatch(
      /processamento|andamento|aguarde|tente novamente/i,
    );
    expect(csrf.getCsrfToken()).toBe(CSRF_CONTA_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();

    // 3) 429 limite de tentativas -> erro recuperável.
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect((await screen.findByRole("alert")).textContent).toMatch(/mais tarde|tentativas/i);
    expect(replaceMock).not.toHaveBeenCalled();

    // 4) 503 indisponível -> erro recuperável.
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();

    // 5) Falha de rede -> erro recuperável.
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(csrf.getCsrfToken()).toBe(CSRF_CONTA_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();

    // 6) Nova tentativa aceita (202) -> limpa sessão e redireciona.
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalled();
    });
    expect(csrf.getCsrfToken()).toBeNull();
    unmount();

    // 403 CSRF persistente -> erro recuperável sem redirecionar.
    replaceMock.mockReset();
    csrf.setCsrfToken("csrf-stale-conta-t047");
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-renovado-conta-t047" });
      }
      if (req.method === "DELETE" && req.url.includes("/api/users/me")) {
        return jsonResponse({ detail: "CSRF inválido" }, 403);
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { unmount: unmount403 } = render(<DeleteAccountForm />);
    await user.type(screen.getByLabelText(/senha atual/i), SENHA_CONTA_TESTE);
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();
    unmount403();

    // 401 sessão expirada -> limpa CSRF e redireciona para /entrar?sessao_expirada=1.
    replaceMock.mockReset();
    csrf.setCsrfToken(CSRF_CONTA_TESTE);
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      jsonResponse({ detail: "Unauthorized" }, 401),
    );

    render(<DeleteAccountForm />);
    await user.type(screen.getByLabelText(/senha atual/i), SENHA_CONTA_TESTE);
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /excluir conta|apagar conta/i }));

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/entrar?sessao_expirada=1");
    });
    expect(csrf.getCsrfToken()).toBeNull();
  });
});

describe("DEP-SEN-001 — Encerramento de outras sessões (SessionsPanel)", () => {
  it("T047-SEN-01: envia POST /api/auth/logout-all com X-CSRF-Token e preserva a sessão atual após 204", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_SESSOES_TESTE);

    const captured: CapturedRequest[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured.push(req);
      if (req.method === "POST" && req.url.includes("/api/auth/logout-all")) {
        return new Response(null, { status: 204 });
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { SessionsPanel } = await import("../src/components/auth/SessionsPanel");
    const user = userEvent.setup();
    render(<SessionsPanel />);

    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));

    const statusBanner = await screen.findByRole("status");
    expect(statusBanner.textContent).toMatch(/outras sessões|demais sessões/i);
    expect(statusBanner.textContent).toMatch(/atual|permanece|mantida|ativa/i);

    expect(captured).toHaveLength(1);
    const req = captured[0]!;
    expect(req.method).toBe("POST");
    expect(req.url).toContain("/api/auth/logout-all");
    expect(req.headers.get("X-CSRF-Token")).toBe(CSRF_SESSOES_TESTE);

    // Sessão atual preservada: CSRF permanece em memória e não há redirecionamento.
    expect(csrf.getCsrfToken()).toBe(CSRF_SESSOES_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();
    expect(pushMock).not.toHaveBeenCalled();
  });

  it("T047-SEN-02: recupera CSRF via GET /api/auth/csrf após recarga, bloqueia POST em 503 e redireciona em 401 do /auth/csrf", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.clearCsrfToken();

    const captured: CapturedRequest[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured.push(req);
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-recuperado-sessoes-t047" });
      }
      if (req.method === "POST" && req.url.includes("/api/auth/logout-all")) {
        return new Response(null, { status: 204 });
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { SessionsPanel } = await import("../src/components/auth/SessionsPanel");
    const user = userEvent.setup();
    const { unmount } = render(<SessionsPanel />);

    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));

    expect(await screen.findByRole("status")).toBeInTheDocument();
    const post = captured.find((r) => r.method === "POST");
    expect(post?.headers.get("X-CSRF-Token")).toBe("csrf-recuperado-sessoes-t047");
    expect(csrf.getCsrfToken()).toBe("csrf-recuperado-sessoes-t047");
    expect(replaceMock).not.toHaveBeenCalled();
    unmount();

    // Falha 503 em GET /api/auth/csrf impede POST /api/auth/logout-all.
    csrf.clearCsrfToken();
    const captured503: CapturedRequest[] = [];
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured503.push(req);
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ detail: "Serviço indisponível" }, 503);
      }
      throw new Error(`POST não deveria ser enviado sem CSRF: ${req.method} ${req.url}`);
    });

    const { unmount: unmount503 } = render(<SessionsPanel />);
    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(captured503.filter((r) => r.method === "POST")).toHaveLength(0);
    expect(replaceMock).not.toHaveBeenCalled();
    unmount503();

    // Token ausente em memória e GET /api/auth/csrf retorna 401 -> não emite POST,
    // limpa CSRF e redireciona para /entrar?sessao_expirada=1.
    replaceMock.mockReset();
    csrf.clearCsrfToken();
    const captured401: CapturedRequest[] = [];
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      captured401.push(req);
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ detail: "Unauthorized" }, 401);
      }
      throw new Error(`POST não deveria ser enviado após 401 de /auth/csrf: ${req.method} ${req.url}`);
    });

    render(<SessionsPanel />);
    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/entrar?sessao_expirada=1");
    });
    expect(captured401.filter((r) => r.method === "POST")).toHaveLength(0);
    expect(csrf.getCsrfToken()).toBeNull();
  });

  it("T047-SEN-03: trata erros recuperáveis (403 persistente, 429, 503, rede) preservando sessão atual e 401 redirecionando", async () => {
    const csrf = await import("../src/api/csrf");
    csrf.setCsrfToken(CSRF_SESSOES_TESTE);

    let attempt = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      if (req.method === "POST" && req.url.includes("/api/auth/logout-all")) {
        attempt += 1;
        if (attempt === 1) {
          return jsonResponse({ detail: "Too Many Requests" }, 429);
        }
        if (attempt === 2) {
          return jsonResponse({ detail: "Service Unavailable" }, 503);
        }
        if (attempt === 3) {
          throw new TypeError("Failed to fetch");
        }
        return new Response(null, { status: 204 });
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { SessionsPanel } = await import("../src/components/auth/SessionsPanel");
    const user = userEvent.setup();
    const { unmount } = render(<SessionsPanel />);

    // 1) 429 -> alerta recuperável, mantém sessão e CSRF.
    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(csrf.getCsrfToken()).toBe(CSRF_SESSOES_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();

    // 2) 503 -> alerta recuperável, mantém sessão e CSRF.
    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(csrf.getCsrfToken()).toBe(CSRF_SESSOES_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();

    // 3) Erro de rede -> alerta recuperável, mantém sessão e CSRF.
    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(csrf.getCsrfToken()).toBe(CSRF_SESSOES_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();

    // 4) Nova tentativa bem-sucedida (204) -> preserva sessão atual.
    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));
    expect(await screen.findByRole("status")).toBeInTheDocument();
    expect(csrf.getCsrfToken()).toBe(CSRF_SESSOES_TESTE);
    expect(replaceMock).not.toHaveBeenCalled();
    unmount();

    // 403 CSRF persistente -> erro recuperável sem redirecionar.
    csrf.setCsrfToken("csrf-stale-sessoes-t047");
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const req = await captureRequest(input, init);
      if (req.method === "GET" && req.url.includes("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-renovado-sessoes-t047" });
      }
      if (req.method === "POST" && req.url.includes("/api/auth/logout-all")) {
        return jsonResponse({ detail: "CSRF inválido" }, 403);
      }
      throw new Error(`Requisição inesperada: ${req.method} ${req.url}`);
    });

    const { unmount: unmount403 } = render(<SessionsPanel />);
    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();
    unmount403();

    // 401 sessão expirada -> limpa CSRF e redireciona para /entrar?sessao_expirada=1.
    csrf.setCsrfToken(CSRF_SESSOES_TESTE);
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      jsonResponse({ detail: "Unauthorized" }, 401),
    );

    render(<SessionsPanel />);
    await user.click(screen.getByRole("button", { name: /encerrar outras sessões/i }));

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/entrar?sessao_expirada=1");
    });
    expect(csrf.getCsrfToken()).toBeNull();
  });
});
