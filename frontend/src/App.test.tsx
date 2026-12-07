import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { _resetarToken, contatoVazio, type Dados } from "./api";

function dados(idioma: "" | "pt" | "en" = "pt"): Dados {
  return {
    config: {
      idioma,
      jogo: "C:\\Games\\Valorant.exe",
      jogo_args: "",
      jogo_nome: "",
      jogos_recentes: [
        { nome: "", caminho: "C:\\Games\\Valorant.exe", args: "" },
        { nome: "CS", caminho: "steam://rungameid/730", args: "" },
      ],
      intervalo_envio: 2,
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
    info: { pasta: "C:\\dados", versao: "2.0.0", login_aberto: false, sessao_navegador: false },
  };
}

const json = (corpo: unknown, status = 200) =>
  new Response(JSON.stringify(corpo), { status, headers: { "Content-Type": "application/json" } });

let chamadas: { url: string; init?: RequestInit }[] = [];
let idiomaSalvo: "" | "pt" | "en" = "pt";

beforeEach(() => {
  _resetarToken();
  chamadas = [];
  idiomaSalvo = "pt";
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    chamadas.push({ url, init });
    if (url === "/api/sessao") return json({ token: "t" });
    if (url === "/api/config" && (!init?.method || init.method === "GET")) return json(dados(idiomaSalvo));
    if (url === "/api/config" && init?.method === "PUT") {
      const d = dados();
      d.config = JSON.parse(init.body as string);
      return json(d);
    }
    if (url === "/api/testar/discord") return json({ ok: true, bot: "MeuBot" });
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
    // Discord: 1 ativo (Off está desmarcado). Email está ligado mas sem senha: não conta e avisa.
    expect(screen.getByText(/Vai mandar 1 mensagem\./)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Falta seu email e a senha de app/ })).toBeTruthy();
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
    const token = screen.getByLabelText("Token do bot") as HTMLInputElement;
    expect(token.value).toBe("");
    expect(token.type).toBe("password");
    expect(token.placeholder).toMatch(/salvo/);
    expect((screen.getByLabelText("Senha de app") as HTMLInputElement).placeholder).toBe("Não configurado");
  });

  it("lista os jogos recentes e deixa usar um de novo", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    expect(screen.getByText("Usados recentemente")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Usar CS" }));
    expect((screen.getByLabelText("Caminho do jogo") as HTMLInputElement).value).toBe("steam://rungameid/730");
    expect((screen.getByLabelText(/Nome do jogo/) as HTMLInputElement).value).toBe("CS");
    expect(screen.getByText("Você tem alterações não salvas")).toBeTruthy();
  });

  it("mostra a prévia da mensagem com as variáveis trocadas", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    fireEvent.change(screen.getByLabelText("Mensagens (uma por linha)"), { target: { value: "Bora {nome}, {jogo}!" } });
    expect(screen.getByText("Bora Amigo, Valorant!")).toBeTruthy();
  });

  it("testa o token do discord e mostra o nome do bot", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    fireEvent.click(screen.getByRole("button", { name: "Testar token" }));
    expect(await screen.findByText("Conectado como MeuBot")).toBeTruthy();
  });
});

describe("acessibilidade", () => {
  it("abas funcionam com as setas do teclado", async () => {
    render(<App />);
    const jogar = await screen.findByRole("tab", { name: "Jogar" });
    expect(jogar.getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(jogar, { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "Contatos" }).getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(screen.getByRole("tab", { name: "Contatos" }), { key: "End" });
    expect(screen.getByRole("tab", { name: "Configurações" }).getAttribute("aria-selected")).toBe("true");
  });

  it("plataformas são switches com estado anunciado", async () => {
    render(<App />);
    const discord = await screen.findByRole("switch", { name: /Discord/ });
    expect(discord.getAttribute("aria-checked")).toBe("true");
    expect(screen.getByRole("switch", { name: /WhatsApp/ }).getAttribute("aria-checked")).toBe("false");
  });

  it("todo campo de contato tem rótulo e erro ligado ao campo", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Contatos" }));
    fireEvent.click(screen.getByRole("button", { name: "Editar Amigo" }));
    const zap = screen.getByLabelText(/WhatsApp/) as HTMLInputElement;
    fireEvent.change(zap, { target: { value: "123" } });
    expect(zap.getAttribute("aria-invalid")).toBe("true");
    const ajuda = document.getElementById(zap.getAttribute("aria-describedby")!);
    expect(ajuda?.textContent).toMatch(/DDI/);
  });
});

describe("tela Jogar: trocar jogo", () => {
  it("troca pelo seletor de jogos recentes e salva", async () => {
    render(<App />);
    const seletor = (await screen.findByLabelText("Trocar jogo")) as HTMLSelectElement;
    fireEvent.change(seletor, { target: { value: "steam://rungameid/730" } });
    await waitFor(() => expect(screen.getByRole("heading", { name: "CS" })).toBeTruthy());
    const put = chamadas.find((c) => c.url === "/api/config" && c.init?.method === "PUT")!;
    expect(JSON.parse(put.init!.body as string).jogo).toBe("steam://rungameid/730");
  });
});

describe("idioma", () => {
  it("troca pra inglês pelo seletor e salva a escolha", async () => {
    render(<App />);
    await screen.findByRole("heading", { name: "Valorant" });
    fireEvent.change(screen.getByLabelText("Idioma"), { target: { value: "en" } });
    expect(await screen.findByRole("button", { name: "Call the squad and play" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Settings" })).toBeTruthy();
    expect(document.documentElement.lang).toBe("en");
    const put = chamadas.find((c) => c.url === "/api/config" && c.init?.method === "PUT")!;
    expect(JSON.parse(put.init!.body as string).idioma).toBe("en");
    expect((put.init!.headers as Record<string, string>)["Accept-Language"]).toBe("en");
  });

  it("abre em inglês quando o idioma salvo é inglês", async () => {
    idiomaSalvo = "en";
    render(<App />);
    expect(await screen.findByText("Today we're playing")).toBeTruthy();
    expect(screen.getByText(/1 message will be sent/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Your email and app password are missing/ })).toBeTruthy();
  });

  it("na primeira vez usa o idioma do navegador e salva", async () => {
    idiomaSalvo = "";
    vi.spyOn(navigator, "language", "get").mockReturnValue("pt-BR");
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["pt-BR"]);
    render(<App />);
    expect(await screen.findByText("Hoje vai de")).toBeTruthy();
    const put = chamadas.find((c) => c.url === "/api/config" && c.init?.method === "PUT")!;
    expect(JSON.parse(put.init!.body as string).idioma).toBe("pt");
    vi.restoreAllMocks();
  });

  it("erros dos campos aparecem no idioma escolhido", async () => {
    idiomaSalvo = "en";
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Contacts" }));
    fireEvent.click(screen.getByRole("button", { name: "Edit Amigo" }));
    const zap = screen.getByLabelText(/WhatsApp/) as HTMLInputElement;
    fireEvent.change(zap, { target: { value: "123" } });
    expect(document.getElementById(zap.getAttribute("aria-describedby")!)?.textContent).toMatch(/country code/);
  });
});
