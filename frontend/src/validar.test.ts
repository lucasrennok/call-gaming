import { describe, expect, it } from "vitest";
import { contatoVazio } from "./api";
import { contatoValido, erroDoCampo, nomeDoJogo, normalizarWhatsapp } from "./validar";

describe("validações (iguais às do backend)", () => {
  it("aceita WhatsApp formatado", () => {
    expect(normalizarWhatsapp("+55 (19) 99999-9999")).toBe("5519999999999");
    expect(erroDoCampo("whatsapp", "+55 (19) 99999-9999")).toBeNull();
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
