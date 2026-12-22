import { PLATAFORMAS, type Contato, type Dados, type Plataforma } from "./api";

// Mesmas regras do backend (callgaming/config.py), só pra avisar antes de salvar.
// As funções devolvem códigos; o texto vem do dicionário do idioma (i18n.tsx).

export type CampoPlataforma = "discord_id" | "whatsapp" | "instagram_url" | "email";

export function normalizarWhatsapp(v: string): string {
  return v.replace(/[\s()+.-]/g, "");
}

/** null = ok; senão o próprio nome do campo, que é a chave do erro em t.erroCampo. */
export function erroDoCampo(campo: keyof Contato, valor: string): CampoPlataforma | null {
  const v = valor.trim();
  if (!v) return null;
  switch (campo) {
    case "discord_id":
      return /^\d{15,21}$/.test(v) ? null : campo;
    case "whatsapp":
      return /^\d{10,15}$/.test(normalizarWhatsapp(v)) ? null : campo;
    case "instagram_url":
      return /^(https?:\/\/)?(www\.)?instagram\.com\/direct\/t\/[A-Za-z0-9_-]+\/?(\?.*)?$/.test(v) ? null : campo;
    case "email":
      return /^[^@\s<>"',;]+@[^@\s<>"',;]+\.[^@\s<>"',;]+$/.test(v) ? null : campo;
    default:
      return null;
  }
}

export function contatoValido(c: Contato): boolean {
  return (["discord_id", "whatsapp", "instagram_url", "email"] as const).every(
    (k) => erroDoCampo(k, c[k]) === null,
  );
}

/** Mesmo lançador com argumentos diferentes (ex: Riot) são jogos diferentes. Igual a JogoSalvo.chave(). */
export function chaveJogo(j: { caminho: string; args: string }): string {
  return `${j.caminho.toLowerCase()}|${j.args}`;
}

/** Igual a jogo.nome_amigavel no backend. */
export function nomeDoJogo(caminho: string, apelido = ""): string {
  if (apelido.trim()) return apelido.trim();
  const v = caminho.trim().replace(/^"|"$/g, "");
  if (!v) return "";
  if (/^steam:\/\//i.test(v)) return "Steam";
  if (/^com\.epicgames\.launcher:\/\//i.test(v)) return "Epic Games";
  if (/^uplay:\/\//i.test(v)) return "Ubisoft Connect";
  if (/^battlenet:\/\//i.test(v)) return "Battle.net";
  const partes = v.split(/[\\/]/).filter(Boolean);
  const ultimo = partes[partes.length - 1] ?? v;
  if (/^(riotclientservices\.exe|riot client)$/i.test(ultimo)) return "Riot Client";
  return ultimo.replace(/\.(exe|lnk|url)$/i, "");
}

/** Igual a envios.formatar no backend, pra mostrar a prévia. */
export function formatarMensagem(msg: string, nome: string, jogo: string, semJogo = "o jogo", agora = new Date()): string {
  const hora = `${String(agora.getHours()).padStart(2, "0")}:${String(agora.getMinutes()).padStart(2, "0")}`;
  return msg
    .split("{nome}").join(nome)
    .split("{jogo}").join(jogo || semJogo)
    .split("{hora}").join(hora)
    .replace(/ {2,}/g, " ")
    .replace(/ +([,.!?;:])/g, "$1")
    .replace(/,\s*([!?.])/g, "$1")
    .trim();
}

export type Falta = "token" | "email" | "login" | "contatos";
export type Prontidao = { pronto: boolean; falta?: Falta; onde?: "config" | "contatos" };

/** O que falta pra uma plataforma funcionar (o texto vem de t.falta[código]). */
export function prontidao(dados: Dados, p: Plataforma): Prontidao {
  const cfg = dados.config;
  const campo = PLATAFORMAS.find((x) => x.id === p)!.campo;
  const temContato = cfg.contatos.some((c) => c.ativo && String(c[campo]).trim());
  if (p === "discord" && !dados.segredos.discord_bot_token) return { pronto: false, falta: "token", onde: "config" };
  if (p === "email" && !(cfg.email.usuario && dados.segredos.smtp_senha))
    return { pronto: false, falta: "email", onde: "config" };
  if ((p === "whatsapp" || p === "instagram") && !dados.info.sessao_navegador)
    return { pronto: false, falta: "login", onde: "config" };
  if (!temContato) return { pronto: false, falta: "contatos", onde: "contatos" };
  return { pronto: true };
}
