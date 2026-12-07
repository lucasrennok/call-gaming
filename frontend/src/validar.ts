import { PLATAFORMAS, type Contato, type Dados, type Plataforma } from "./api";

// Mesmas regras do backend (callgaming/config.py), só pra avisar antes de salvar.

export function normalizarWhatsapp(v: string): string {
  return v.replace(/[\s()+.-]/g, "");
}

export function erroDoCampo(campo: keyof Contato, valor: string): string | null {
  const v = valor.trim();
  if (!v) return null;
  switch (campo) {
    case "discord_id":
      return /^\d{15,21}$/.test(v) ? null : "O ID do Discord tem só números (15 a 21 dígitos).";
    case "whatsapp":
      return /^\d{10,15}$/.test(normalizarWhatsapp(v)) ? null : "Use DDI + DDD + número, ex: 55 19 99999-9999.";
    case "instagram_url":
      return /^(https?:\/\/)?(www\.)?instagram\.com\/direct\/t\/[A-Za-z0-9_-]+\/?(\?.*)?$/.test(v)
        ? null
        : "Cole o link da conversa: instagram.com/direct/t/…";
    case "email":
      return /^[^@\s<>"',;]+@[^@\s<>"',;]+\.[^@\s<>"',;]+$/.test(v) ? null : "Esse email não parece válido.";
    default:
      return null;
  }
}

export function contatoValido(c: Contato): boolean {
  return (["discord_id", "whatsapp", "instagram_url", "email"] as const).every(
    (k) => erroDoCampo(k, c[k]) === null,
  );
}

/** Igual a jogo.nome_amigavel no backend. */
export function nomeDoJogo(caminho: string, apelido = ""): string {
  if (apelido.trim()) return apelido.trim();
  const v = caminho.trim().replace(/^"|"$/g, "");
  if (!v) return "";
  if (/^steam:\/\//i.test(v)) return "Steam";
  if (/^com\.epicgames\.launcher:\/\//i.test(v)) return "Epic Games";
  const partes = v.split(/[\\/]/).filter(Boolean);
  const ultimo = partes[partes.length - 1] ?? v;
  if (/^(riotclientservices\.exe|riot client)$/i.test(ultimo)) return "Riot Client";
  return ultimo.replace(/\.(exe|lnk|url)$/i, "");
}

/** Igual a envios.formatar no backend, pra mostrar a prévia. */
export function formatarMensagem(msg: string, nome: string, jogo: string, agora = new Date()): string {
  const hora = `${String(agora.getHours()).padStart(2, "0")}:${String(agora.getMinutes()).padStart(2, "0")}`;
  return msg
    .split("{nome}").join(nome)
    .split("{jogo}").join(jogo || "o jogo")
    .split("{hora}").join(hora)
    .replace(/ {2,}/g, " ")
    .replace(/ +([,.!?;:])/g, "$1")
    .replace(/,\s*([!?.])/g, "$1")
    .trim();
}

export type Prontidao = { pronto: boolean; falta?: string; onde?: "config" | "contatos" };

/** O que falta pra uma plataforma funcionar, em linguagem simples. */
export function prontidao(dados: Dados, p: Plataforma): Prontidao {
  const cfg = dados.config;
  const campo = PLATAFORMAS.find((x) => x.id === p)!.campo;
  const temContato = cfg.contatos.some((c) => c.ativo && String(c[campo]).trim());
  if (p === "discord" && !dados.segredos.discord_bot_token)
    return { pronto: false, falta: "Falta o token do bot", onde: "config" };
  if (p === "email" && !(cfg.email.usuario && dados.segredos.smtp_senha))
    return { pronto: false, falta: "Falta seu email e a senha de app", onde: "config" };
  if ((p === "whatsapp" || p === "instagram") && !dados.info.sessao_navegador)
    return { pronto: false, falta: "Falta fazer o login", onde: "config" };
  if (!temContato) return { pronto: false, falta: "Nenhum contato com essa plataforma", onde: "contatos" };
  return { pronto: true };
}
