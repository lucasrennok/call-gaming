import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { _resetarToken, chamar, definirIdiomaApi, mensagemDeErro } from "./api";

const json = (corpo: unknown, status = 200) =>
  new Response(JSON.stringify(corpo), { status, headers: { "Content-Type": "application/json" } });

describe("cliente da API", () => {
  beforeEach(() => _resetarToken());
  afterEach(() => vi.unstubAllGlobals());

  it("busca a sessão e manda o X-Token", async () => {
    const fetchFalso = vi.fn()
      .mockResolvedValueOnce(json({ token: "abc" }))
      .mockResolvedValueOnce(json({ ok: true }));
    vi.stubGlobal("fetch", fetchFalso);

    definirIdiomaApi("en");
    await chamar("POST", "/api/enviar");
    expect(fetchFalso.mock.calls[0][0]).toBe("/api/sessao");
    expect(fetchFalso.mock.calls[1][1].headers["X-Token"]).toBe("abc");
    expect(fetchFalso.mock.calls[1][1].headers["Accept-Language"]).toBe("en");
    definirIdiomaApi("pt");
  });

  it("renova a sessão se o app foi reiniciado (403)", async () => {
    const fetchFalso = vi.fn()
      .mockResolvedValueOnce(json({ token: "velho" }))
      .mockResolvedValueOnce(json({ erro: "sessão inválida" }, 403))
      .mockResolvedValueOnce(json({ token: "novo" }))
      .mockResolvedValueOnce(json({ ok: true }));
    vi.stubGlobal("fetch", fetchFalso);

    await expect(chamar("GET", "/api/config")).resolves.toEqual({ ok: true });
    expect(fetchFalso.mock.calls[3][1].headers["X-Token"]).toBe("novo");
  });

  it("transforma erro em mensagem", async () => {
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(json({ token: "t" }))
      .mockResolvedValueOnce(json({ detail: "a janela de login já está aberta" }, 409)));
    await expect(chamar("POST", "/api/login")).rejects.toThrow("a janela de login já está aberta");
  });
});

describe("mensagemDeErro", () => {
  it("usa o erro que o backend já mandou traduzido", () => {
    expect(mensagemDeErro({ erro: "contact 2: invalid email" }, 422)).toBe("contact 2: invalid email");
  });

  it("usa o status quando não tem detalhe", () => {
    expect(mensagemDeErro({}, 500)).toBe("HTTP 500");
  });
});
