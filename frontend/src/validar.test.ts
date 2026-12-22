import { describe, expect, it } from "vitest";
import { contatoVazio, type Dados } from "./api";
import { contatoValido, erroDoCampo, formatarMensagem, nomeDoJogo, normalizarWhatsapp, prontidao } from "./validar";

describe("validações (iguais às do backend)", () => {
  it("aceita WhatsApp formatado", () => {
    expect(normalizarWhatsapp("+55 (19) 99999-9999")).toBe("5519999999999");
    expect(erroDoCampo("whatsapp", "+55 (19) 99999-9999")).toBeNull();
    expect(erroDoCampo("whatsapp", "123")).toBe("whatsapp"); // código, o texto vem do idioma
  });

  it.each([
    ["whatsapp", "123"],
    ["discord_id", "12abc"],
    ["email", "sem-arroba"],
    ["email", "a@b.com, c@d.com"],
    ["instagram_url", "https://evil.com/direct/t/1"],
    ["instagram_url", "javascript:alert(1)"],
  ] as const)("rejeita %s = %s", (campo, valor) => {
    expect(erroDoCampo(campo, valor)).not.toBeNull();
  });

  it("aceita link do direct com ou sem https", () => {
    expect(erroDoCampo("instagram_url", "instagram.com/direct/t/123/")).toBeNull();
    expect(erroDoCampo("instagram_url", "https://www.instagram.com/direct/t/abc_1/?hl=pt")).toBeNull();
  });

  it("campo vazio é válido", () => {
    expect(contatoValido(contatoVazio())).toBe(true);
  });
});

describe("nomeDoJogo", () => {
  it.each([
    ["", ""],
    ["C:\\Riot Games\\Riot Client", "Riot Client"],
    ["C:\\Games\\Valorant.exe", "Valorant"],
    ['"C:\\Jogos\\Minecraft.lnk"', "Minecraft"],
    ["steam://rungameid/730", "Steam"],
  ])("%s → %s", (caminho, nome) => {
    expect(nomeDoJogo(caminho)).toBe(nome);
  });
});

describe("nomeDoJogo com apelido", () => {
  it("prefere o apelido", () => {
    expect(nomeDoJogo("C:\\Riot Games\\Riot Client", "Valorant")).toBe("Valorant");
  });
});

describe("formatarMensagem (igual ao backend)", () => {
  const agora = new Date(2026, 0, 1, 9, 5);
  it.each([
    ["Bora {nome}! Vou jogar {jogo} às {hora}", "Ana", "Valorant", "Bora Ana! Vou jogar Valorant às 09:05"],
    ["Bora, {nome}!", "", "X", "Bora!"],
    ["E aí {nome}, vamos?", "", "X", "E aí, vamos?"],
    ["vou jogar {jogo}", "", "", "vou jogar o jogo"],
  ])("%s", (msg, nome, jogo, esperado) => {
    expect(formatarMensagem(msg, nome, jogo, "o jogo", agora)).toBe(esperado);
  });
});

describe("prontidao", () => {
  const base = (): Dados => ({
    config: {
      idioma: "pt", jogo: "", jogo_args: "", jogo_nome: "", jogos_recentes: [], jogos_detectados: [], jogos_detectados_em: "", jogos_detectados_origens: [],
      iniciar_com_windows: false, verificar_atualizacoes: true, intervalo_envio: 2,
      plataformas: { discord: true, whatsapp: true, instagram: false, email: true },
      email: { smtp_host: "smtp.gmail.com", smtp_port: 587, usuario: "", remetente_nome: "", assunto: "" },
      contatos: [{ ...contatoVazio(), nome: "A", discord_id: "123456789012345678" }],
      mensagens: [], mostrar_navegador: false, perfil_dir: "", user_agent: "",
    },
    segredos: { discord_bot_token: false, smtp_senha: false },
    info: { pasta: "", versao: "", login_aberto: false, sessao_navegador: false, executavel: false, caminho_exe: "", jogos_sumidos: [], suporta_inicio: false, inicio_windows: false, atualizacao: null },
  });

  it("formata em inglês com o texto de jogo do idioma", () => {
    expect(formatarMensagem("I'll play {jogo}", "", "", "the game")).toBe("I'll play the game");
  });

  it("diz o que falta em cada plataforma", () => {
    const d = base();
    expect(prontidao(d, "discord").falta).toBe("token");
    expect(prontidao(d, "email").falta).toBe("email");
    expect(prontidao(d, "whatsapp").falta).toBe("login");
    d.segredos.discord_bot_token = true;
    expect(prontidao(d, "discord")).toEqual({ pronto: true });
    d.info.sessao_navegador = true;
    expect(prontidao(d, "whatsapp").onde).toBe("contatos");
  });
});
