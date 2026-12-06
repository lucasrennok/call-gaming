import type { Contato } from "./api";

// Mesmas regras do backend (callgaming/config.py), só pra avisar antes de salvar.

export function normalizarWhatsapp(v: string): string {
  return v.replace(/[\s()+.-]/g, "");
}

export function erroDoCampo(campo: keyof Contato, valor: string): string | null {
  const v = valor.trim();
  if (!v) return null;
  switch (campo) {
    case "discord_id":
      return /^\d{15,21}$/.test(v) ? null : "só números (15 a 21 dígitos)";
    case "whatsapp":
      return /^\d{10,15}$/.test(normalizarWhatsapp(v)) ? null : "DDI + DDD + número";
    case "instagram_url":
      return /^(https?:\/\/)?(www\.)?instagram\.com\/direct\/t\/[A-Za-z0-9_-]+\/?(\?.*)?$/.test(v)
        ? null
        : "link da conversa (instagram.com/direct/t/...)";
    case "email":
      return /^[^@\s<>"',;]+@[^@\s<>"',;]+\.[^@\s<>"',;]+$/.test(v) ? null : "email inválido";
    default:
      return null;
  }
}

export function contatoValido(c: Contato): boolean {
  return (["discord_id", "whatsapp", "instagram_url", "email"] as const).every(
    (k) => erroDoCampo(k, c[k]) === null,
  );
}

export function nomeDoJogo(caminho: string): string {
  const v = caminho.trim().replace(/^"|"$/g, "");
  if (!v) return "";
  if (v.startsWith("steam://")) return "Steam";
  if (v.startsWith("com.epicgames.launcher://")) return "Epic Games";
  const partes = v.split(/[\\/]/).filter(Boolean);
  const ultimo = partes[partes.length - 1] ?? v;
  if (/riotclientservices\.exe$/i.test(ultimo) || /riot client$/i.test(v)) return "Riot Client";
  return ultimo.replace(/\.(exe|lnk|url)$/i, "");
}
