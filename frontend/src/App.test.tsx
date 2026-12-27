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
      jogos_detectados: [
        { nome: "VALORANT", caminho: "C:\\Riot\\RiotClientServices.exe", args: "--launch-product=valorant --launch-patchline=live", origem: "riot", pasta: "" },
        { nome: "League of Legends", caminho: "C:\\Riot\\RiotClientServices.exe", args: "--launch-product=league_of_legends --launch-patchline=live", origem: "riot", pasta: "" },
      ],
      jogos_detectados_em: "2026-12-22T10:00:00+00:00",
      jogos_detectados_origens: ["steam", "riot"],
      iniciar_com_windows: false,
      verificar_atualizacoes: true,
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
    info: { pasta: "C:\\dados", versao: "2.0.0", login_aberto: false, sessao_navegador: false, executavel: false, caminho_exe: "",
      jogos_sumidos: [], suporta_inicio: false, inicio_windows: false, atualizacao: null },
  };
}

const json = (corpo: unknown, status = 200) =>
  new Response(JSON.stringify(corpo), { status, headers: { "Content-Type": "application/json" } });

let chamadas: { url: string; init?: RequestInit }[] = [];
let idiomaSalvo: "" | "pt" | "en" = "pt";
let ehExecutavel = false;
let sumidos: string[] = [];
let problemas: { area: string; codigo: string; detalhe: string }[] = [];
let jaAberto = false;
let atualizacao: Dados["info"]["atualizacao"] = null;

beforeEach(() => {
  _resetarToken();
  chamadas = [];
  idiomaSalvo = "pt";
  ehExecutavel = false;
  sumidos = [];
  problemas = [];
  jaAberto = false;
  atualizacao = null;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    chamadas.push({ url, init });
    if (url === "/api/sessao") return json({ token: "t" });
    if (url === "/api/config" && (!init?.method || init.method === "GET")) {
      const d = dados(idiomaSalvo);
      d.info.executavel = ehExecutavel;
      d.info.caminho_exe = ehExecutavel ? "C:\\Jogos\\callGaming.exe" : "";
      d.info.suporta_inicio = ehExecutavel;
      d.info.jogos_sumidos = sumidos;
      d.info.atualizacao = atualizacao;
      return json(d);
    }
    if (url === "/api/config" && init?.method === "PUT") {
      const d = dados();
      d.config = JSON.parse(init.body as string);
      return json(d);
    }
    if (url === "/api/testar/discord") return json({ ok: true, bot: "MeuBot" });
    if (url === "/api/jogos/detectar") {
      const d = dados();
      d.config.jogos_detectados = [{ nome: "Fortnite", caminho: "com.epicgames.launcher://apps/fn%3A1%3AFortnite?action=launch&silent=true", args: "", origem: "epic", pasta: "" }];
      return json(d);
    }
    if (url === "/api/dados/apagar") {
      const d = dados(idiomaSalvo);
      d.config.contatos = [];
      d.segredos = { discord_bot_token: false, smtp_senha: false };
      return json({ ...d, apagados: [".env", "config.json"] });
    }
    if (url === "/api/desinstalar") return json({ ok: true });
    if (url === "/api/verificacao") return json({ em: 1, problemas });
    if (url === "/api/atalho") return json({ ok: true, caminho: "C:\\Desktop\\callGaming.lnk" });
    if (url === "/api/jogar") {
      return json({
        jogo: { ok: true, erro: "", ja_aberto: jaAberto },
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

describe("envio em silêncio", () => {
  it("vem ligado e, desligado, manda mostrar o navegador", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    const caixa = (await screen.findByLabelText("Enviar em silêncio")) as HTMLInputElement;
    expect(caixa.checked).toBe(true);
    fireEvent.click(caixa);
    fireEvent.click(screen.getByRole("button", { name: /^Salvar/ }));
    await waitFor(() => expect(chamadas.some((c) => c.init?.method === "PUT")).toBe(true));
    const salvo = chamadas.find((c) => c.init?.method === "PUT")!;
    expect(JSON.parse(salvo.init!.body as string).mostrar_navegador).toBe(true);
  });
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
    fireEvent.change(seletor, { target: { value: "steam://rungameid/730|" } });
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

describe("seus dados", () => {
  const abrirConfig = async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
  };

  it("mostra onde ficam os dados e o que é guardado", async () => {
    await abrirConfig();
    expect(screen.getByText("C:\\dados")).toBeTruthy();
    expect(screen.getByText(/token do bot e senha do email/)).toBeTruthy();
  });

  it("só apaga depois de digitar APAGAR", async () => {
    await abrirConfig();
    fireEvent.click(screen.getByRole("button", { name: "Apagar todos os dados…" }));
    const confirmar = screen.getByRole("button", { name: "Apagar tudo" }) as HTMLButtonElement;
    expect(confirmar.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Pra confirmar, digite APAGAR"), { target: { value: "apaga" } });
    expect(confirmar.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Pra confirmar, digite APAGAR"), { target: { value: "apagar" } });
    expect(confirmar.disabled).toBe(false);
    expect(chamadas.some((c) => c.url === "/api/dados/apagar")).toBe(false);

    fireEvent.click(confirmar);
    expect(await screen.findByText("Todos os dados foram apagados")).toBeTruthy();
    const pedido = chamadas.find((c) => c.url === "/api/dados/apagar")!;
    expect(JSON.parse(pedido.init!.body as string)).toEqual({ confirmar: true });
    // mantém o idioma da tela depois de apagar
    const puts = chamadas.filter((c) => c.url === "/api/config" && c.init?.method === "PUT");
    expect(JSON.parse(puts[puts.length - 1].init!.body as string).idioma).toBe("pt");
  });

  it("pelo código-fonte explica como remover em vez de desinstalar", async () => {
    await abrirConfig();
    expect(screen.queryByRole("button", { name: "Desinstalar…" })).toBeNull();
    expect(screen.getByText(/rodando pelo código-fonte/)).toBeTruthy();
  });

  it("no .exe deixa escolher desinstalação simples ou completa", async () => {
    ehExecutavel = true;
    await abrirConfig();
    expect((screen.getByRole("radio", { name: /Só o app/ }) as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: /App e todos os dados/ }));
    fireEvent.click(screen.getByRole("button", { name: "Desinstalar…" }));
    fireEvent.change(screen.getByLabelText("Pra confirmar, digite DESINSTALAR"), { target: { value: "DESINSTALAR" } });
    fireEvent.click(screen.getByRole("button", { name: "Desinstalar agora" }));
    expect(await screen.findByText(/foi desinstalado e todos os dados foram apagados/)).toBeTruthy();
    const pedido = chamadas.find((c) => c.url === "/api/desinstalar")!;
    expect(JSON.parse(pedido.init!.body as string)).toEqual({ confirmar: true, apagar_dados: true });
  });

  it("em inglês a palavra de confirmação é DELETE", async () => {
    idiomaSalvo = "en";
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Settings" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete all data…" }));
    expect(screen.getByLabelText("To confirm, type DELETE")).toBeTruthy();
  });
});

describe("jogos encontrados no PC", () => {
  it("lista os jogos achados e usa um com os argumentos certos", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    expect(screen.getByText("Encontrados no seu PC")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Usar League of Legends" }));
    expect((screen.getByLabelText("Caminho do jogo") as HTMLInputElement).value).toBe("C:\\Riot\\RiotClientServices.exe");
    expect((screen.getByLabelText(/Argumentos/) as HTMLInputElement).value).toBe(
      "--launch-product=league_of_legends --launch-patchline=live",
    );
    // VALORANT usa o mesmo .exe, mas continua sendo outro jogo
    expect(screen.getByRole("button", { name: "Usar VALORANT" })).toBeTruthy();
  });

  it("procurar de novo atualiza a lista sem marcar alterações", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    fireEvent.click(screen.getByRole("button", { name: "Procurar de novo" }));
    expect(await screen.findByRole("button", { name: "Usar Fortnite" })).toBeTruthy();
    expect(screen.getByText("Epic Games")).toBeTruthy();
    expect(await screen.findByText("1 jogo encontrado")).toBeTruthy();
    expect(screen.queryByText("Você tem alterações não salvas")).toBeNull();
  });

  it("a tela Jogar oferece os jogos do PC no seletor", async () => {
    render(<App />);
    const seletor = (await screen.findByLabelText("Trocar jogo")) as HTMLSelectElement;
    const chave = "c:\\riot\\riotclientservices.exe|--launch-product=valorant --launch-patchline=live";
    fireEvent.change(seletor, { target: { value: chave } });
    await waitFor(() => expect(screen.getByRole("heading", { name: "VALORANT" })).toBeTruthy());
    const put = chamadas.find((c) => c.url === "/api/config" && c.init?.method === "PUT")!;
    expect(JSON.parse(put.init!.body as string).jogo_args).toBe("--launch-product=valorant --launch-patchline=live");
  });
});

describe("automações", () => {
  it("avisa dos jogos que sumiram e remove da lista", async () => {
    sumidos = ["steam://rungameid/730|"];
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    expect(screen.getByText(/1 jogo da lista não está mais no PC/)).toBeTruthy();
    expect(screen.getByText("não está mais no PC")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Remover da lista" }));
    expect(screen.queryByText(/não está mais no PC/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Usar CS" })).toBeNull();
    expect(screen.getByText("Você tem alterações não salvas")).toBeTruthy();
  });

  it("jogo atual sumiu: tira da lista pela tela Jogar", async () => {
    sumidos = ["c:\\games\\valorant.exe|"];
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Tirar da lista" }));
    await waitFor(() => {
      const put = chamadas.find((c) => c.url === "/api/config" && c.init?.method === "PUT")!;
      const corpo = JSON.parse(put.init!.body as string);
      expect(corpo.jogo).toBe("");
      expect(corpo.jogos_recentes.map((j: { caminho: string }) => j.caminho)).toEqual(["steam://rungameid/730"]);
    });
  });

  it("jogo já aberto: avisa que só chamou a galera", async () => {
    jaAberto = true;
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Chamar a galera e jogar" }));
    expect(await screen.findByText("Já estava aberto")).toBeTruthy();
  });

  it("mostra o que a verificação automática achou e leva pra resolver", async () => {
    problemas = [{ area: "discord", codigo: "token_recusado", detalhe: "chave inválida" }];
    render(<App />);
    expect(await screen.findByText("O Discord recusou o token do bot")).toBeTruthy();
    expect(screen.getByText(/chave inválida/)).toBeTruthy();
  });

  it("opções do app: iniciar com o Windows só no .exe", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    const inicio = screen.getByLabelText("Iniciar com o Windows") as HTMLInputElement;
    expect(inicio.disabled).toBe(true);
    expect(screen.getByText("Só no app instalado (.exe) no Windows.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Criar atalho na área de trabalho" })).toBeNull();
  });

  it("no .exe liga o iniciar com o Windows e cria o atalho", async () => {
    ehExecutavel = true;
    render(<App />);
    fireEvent.click(await screen.findByRole("tab", { name: "Configurações" }));
    fireEvent.click(screen.getByLabelText("Iniciar com o Windows"));
    expect(screen.getByText("Você tem alterações não salvas")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Criar atalho na área de trabalho" }));
    expect(await screen.findByText("Atalho criado na área de trabalho")).toBeTruthy();
  });

  it("avisa quando tem versão nova, com link pro Release", async () => {
    atualizacao = { disponivel: true, versao: "2.1.0", url: "https://github.com/lucasrennok/call-gaming/releases/tag/v2.1.0" };
    render(<App />);
    expect(await screen.findByText("Saiu a versão 2.1.0 do callGaming.")).toBeTruthy();
    const link = screen.getByRole("link", { name: "Ver e baixar" }) as HTMLAnchorElement;
    expect(link.href).toBe("https://github.com/lucasrennok/call-gaming/releases/tag/v2.1.0");
    expect(link.rel).toBe("noreferrer");
    fireEvent.click(screen.getByRole("button", { name: "Depois" }));
    expect(screen.queryByText(/Saiu a versão/)).toBeNull();
  });
});
