import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { _resetarToken, contatoVazio, type Dados } from "./api";

function dados(): Dados {
  return {
    config: {
      jogo: "C:\\Games\\Valorant.exe",
      jogo_args: "",
      plataformas: { discord: true, whatsapp: false, instagram: false, email: true },
      email: { smtp_host: "smtp.gmail.com", smtp_port: 587, usuario: "", remetente_nome: "", assunto: "Bora?" },
      contatos: [
        { ...contatoVazio(), nome: "Amigo", discord_id: "123456789012345678", email: "t@x.com" },
        { ...contatoVazio(), nome: "Off", ativo: false, discord_id: "223456789012345678" },
      ],
      mensagens: ["bora"],
      mostrar_navegador: false,
      perfil_dir: "",
      user_agent: "",
    },
    segredos: { discord_bot_token: true, smtp_senha: false },
    info: { pasta: "C:\\dados", versao: "2.0.0", login_aberto: false },
  };
}

const json = (corpo: unknown, status = 200) =>
  new Response(JSON.stringify(corpo), { status, headers: { "Content-Type": "application/json" } });

let chamadas: { url: string; init?: RequestInit }[] = [];

beforeEach(() => {
  _resetarToken();
  chamadas = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    chamadas.push({ url, init });
    if (url === "/api/sessao") return json({ token: "t" });
    if (url === "/api/config" && (!init?.method || init.method === "GET")) return json(dados());
    if (url === "/api/jogar") {
      return json({
        jogo: { ok: true, erro: "" },
        resultados: [
          { plataforma: "discord", contato: "Amigo", ok: true, erro: "" },
          { plataforma: "email", contato: "Amigo", ok: false, erro: "email/senha SMTP não configurados" },
        ],
      });
    }
    return json({ erro: "inesperado" }, 500);
  }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("tela Jogar", () => {
  it("mostra o jogo e quantas mensagens vão sair", async () => {
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Valorant" })).toBeTruthy();
    // Discord: 1 ativo (Off está desmarcado) + Email: 1
    expect(screen.getByText(/Vai mandar 2 mensagens/)).toBeTruthy();
  });

  it("chama a galera e mostra o resultado de cada um", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Chamar a galera e jogar" }));
    await waitFor(() => expect(screen.getByText("Último envio")).toBeTruthy());

    const jogar = chamadas.find((c) => c.url === "/api/jogar")!;
    expect(JSON.parse(jogar.init!.body as string)).toEqual({ chamar: true });
    expect((jogar.init!.headers as Record<string, string>)["X-Token"]).toBe("t");
    expect(screen.getByText(/email\/senha SMTP não configurados/)).toBeTruthy();
    expect(screen.getByText("1 com problema")).toBeTruthy();
  });
});

describe("tela Configurações", () => {
  it("nunca mostra o valor do token, só que está salvo", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    const token = screen.getByPlaceholderText("•••••••• salvo") as HTMLInputElement;
    expect(token.value).toBe("");
    expect(token.type).toBe("password");
    expect(screen.getByPlaceholderText("não configurado")).toBeTruthy();
  });
});
