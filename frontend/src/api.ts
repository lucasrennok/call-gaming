export type Plataforma = "discord" | "whatsapp" | "instagram" | "email";

export interface Contato {
  nome: string;
  ativo: boolean;
  discord_id: string;
  whatsapp: string;
  instagram_url: string;
  email: string;
}

export interface JogoSalvo {
  nome: string;
  caminho: string;
  args: string;
}

export interface Config {
  jogo: string;
  jogo_args: string;
  jogo_nome: string;
  jogos_recentes: JogoSalvo[];
  intervalo_envio: number;
  plataformas: Record<Plataforma, boolean>;
  email: {
    smtp_host: string;
    smtp_port: number;
    usuario: string;
    remetente_nome: string;
    assunto: string;
  };
  contatos: Contato[];
  mensagens: string[];
  mostrar_navegador: boolean;
  perfil_dir: string;
  user_agent: string;
}

export interface Dados {
  config: Config;
  segredos: { discord_bot_token: boolean; smtp_senha: boolean };
  info: { pasta: string; versao: string; login_aberto: boolean; sessao_navegador: boolean };
}

export interface Resultado {
  plataforma: Plataforma;
  contato: string;
  ok: boolean;
  erro: string;
}

export interface RespostaJogar {
  jogo: { ok: boolean; erro: string };
  resultados: Resultado[];
}

/** Segredos: undefined = manter, "" = apagar. */
export interface NovosSegredos {
  discord_bot_token?: string;
  smtp_senha?: string;
}

export interface TesteConexao {
  ok: boolean;
  erro?: string;
  bot?: string;
}

export const PLATAFORMAS: { id: Plataforma; nome: string; campo: keyof Contato; como: string }[] = [
  { id: "discord", nome: "Discord", campo: "discord_id", como: "DM pelo seu bot" },
  { id: "whatsapp", nome: "WhatsApp", campo: "whatsapp", como: "WhatsApp Web em segundo plano" },
  { id: "instagram", nome: "Instagram", campo: "instagram_url", como: "Direct em segundo plano" },
  { id: "email", nome: "Email", campo: "email", como: "pela sua conta de email" },
];

export const contatoVazio = (): Contato => ({
  nome: "", ativo: true, discord_id: "", whatsapp: "", instagram_url: "", email: "",
});

let token: string | null = null;

async function obterToken(): Promise<string> {
  if (!token) {
    const r = await fetch("/api/sessao");
    if (!r.ok) throw new Error("não consegui falar com o callGaming");
    token = ((await r.json()) as { token: string }).token;
  }
  return token;
}

/** Transforma o erro do FastAPI/pydantic numa frase legível. */
export function mensagemDeErro(corpo: unknown, status: number): string {
  const c = corpo as { erro?: string; detail?: unknown };
  if (c?.erro) return c.erro;
  if (typeof c?.detail === "string") return c.detail;
  if (Array.isArray(c?.detail)) {
    return c.detail
      .map((d: { msg?: string; loc?: (string | number)[] }) => {
        const msg = (d.msg ?? "inválido").replace(/^Value error, /, "");
        const loc = (d.loc ?? []).filter((x) => x !== "body");
        if (loc[0] === "contatos" && typeof loc[1] === "number") return `contato ${loc[1] + 1}: ${msg}`;
        return msg;
      })
      .join(" · ");
  }
  return `erro ${status}`;
}

export async function chamar<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const fazer = async () =>
    fetch(caminho, {
      method: metodo,
      headers: { "X-Token": await obterToken(), "Content-Type": "application/json" },
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    });
  let r = await fazer();
  if (r.status === 403) {
    token = null; // o app pode ter sido reiniciado: pega uma sessão nova e tenta de novo
    r = await fazer();
  }
  const json = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(mensagemDeErro(json, r.status));
  return json as T;
}

export const api = {
  carregar: () => chamar<Dados>("GET", "/api/config"),
  salvar: (cfg: Config) => chamar<Dados>("PUT", "/api/config", cfg),
  salvarSegredos: (s: NovosSegredos) => chamar<Dados>("PUT", "/api/segredos", s),
  enviar: () => chamar<{ resultados: Resultado[] }>("POST", "/api/enviar"),
  jogar: (chamarGalera: boolean) => chamar<RespostaJogar>("POST", "/api/jogar", { chamar: chamarGalera }),
  login: () => chamar<{ ok: boolean }>("POST", "/api/login"),
  testarDiscord: () => chamar<TesteConexao>("POST", "/api/testar/discord"),
  testarEmail: () => chamar<TesteConexao>("POST", "/api/testar/email"),
  desligar: () => chamar<{ ok: boolean }>("POST", "/api/desligar"),
};

export function _resetarToken() {
  token = null;
}
