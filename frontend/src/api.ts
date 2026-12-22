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

export type OrigemJogo = "steam" | "epic" | "riot" | "gog" | "ubisoft" | "battlenet" | "ea";

/** Jogo achado no PC pela busca automática do backend. */
export interface JogoDetectado extends JogoSalvo {
  origem: OrigemJogo;
  pasta: string;
}

export interface Config {
  /** "" = ainda não escolhido (usa o idioma do navegador). */
  idioma: "" | "pt" | "en";
  jogo: string;
  jogo_args: string;
  jogo_nome: string;
  jogos_recentes: JogoSalvo[];
  /** Só o backend preenche (busca automática); o que o painel manda é ignorado. */
  jogos_detectados: JogoDetectado[];
  /** Quando foi a última busca ("" = ainda não procurou). */
  jogos_detectados_em: string;
  jogos_detectados_origens: string[];
  iniciar_com_windows: boolean;
  verificar_atualizacoes: boolean;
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
  info: {
    pasta: string;
    versao: string;
    login_aberto: boolean;
    sessao_navegador: boolean;
    executavel: boolean;
    caminho_exe: string;
    /** chaveJogo() dos jogos (atual e recentes) que não estão mais no PC */
    jogos_sumidos: string[];
    /** dá pra iniciar com o Windows / criar atalho (só no .exe, no Windows) */
    suporta_inicio: boolean;
    inicio_windows: boolean;
    atualizacao: { disponivel: boolean; versao: string; url: string } | null;
  };
}

export type AreaVerificacao = "jogo" | Plataforma;

export interface ProblemaVerificacao {
  area: AreaVerificacao;
  codigo: string;
  detalhe: string;
}

export interface Verificacao {
  em: number;
  problemas: ProblemaVerificacao[];
}

export interface Resultado {
  plataforma: Plataforma;
  contato: string;
  ok: boolean;
  erro: string;
}

export interface RespostaJogar {
  jogo: { ok: boolean; erro: string; ja_aberto?: boolean };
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

export const PLATAFORMAS: { id: Plataforma; nome: string; campo: keyof Contato }[] = [
  { id: "discord", nome: "Discord", campo: "discord_id" },
  { id: "whatsapp", nome: "WhatsApp", campo: "whatsapp" },
  { id: "instagram", nome: "Instagram", campo: "instagram_url" },
  { id: "email", nome: "Email", campo: "email" },
];

export const contatoVazio = (): Contato => ({
  nome: "", ativo: true, discord_id: "", whatsapp: "", instagram_url: "", email: "",
});

let token: string | null = null;
let idiomaPedidos = "pt";

/** Idioma das mensagens de erro que o backend devolve. */
export function definirIdiomaApi(idioma: string) {
  idiomaPedidos = idioma;
}

async function obterToken(): Promise<string> {
  if (!token) {
    const r = await fetch("/api/sessao", { headers: { "Accept-Language": idiomaPedidos } });
    if (!r.ok) throw new Error("não consegui falar com o callGaming");
    token = ((await r.json()) as { token: string }).token;
  }
  return token;
}

/** O backend já devolve { erro } traduzido; o resto é só garantia. */
export function mensagemDeErro(corpo: unknown, status: number): string {
  const c = corpo as { erro?: string; detail?: unknown };
  if (c?.erro) return c.erro;
  if (typeof c?.detail === "string") return c.detail;
  return `HTTP ${status}`;
}

export async function chamar<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const fazer = async () =>
    fetch(caminho, {
      method: metodo,
      headers: {
        "X-Token": await obterToken(),
        "Content-Type": "application/json",
        "Accept-Language": idiomaPedidos,
      },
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
  detectarJogos: () => chamar<Dados>("POST", "/api/jogos/detectar"),
  verificacao: () => chamar<Verificacao>("GET", "/api/verificacao"),
  verificarAgora: () => chamar<Verificacao>("POST", "/api/verificacao", { forcar: true }),
  criarAtalho: () => chamar<{ ok: boolean; caminho: string }>("POST", "/api/atalho"),
  testarDiscord: () => chamar<TesteConexao>("POST", "/api/testar/discord"),
  testarEmail: () => chamar<TesteConexao>("POST", "/api/testar/email"),
  apagarDados: () => chamar<Dados & { apagados: string[] }>("POST", "/api/dados/apagar", { confirmar: true }),
  desinstalar: (apagarDados: boolean) =>
    chamar<{ ok: boolean }>("POST", "/api/desinstalar", { confirmar: true, apagar_dados: apagarDados }),
  desligar: () => chamar<{ ok: boolean }>("POST", "/api/desligar"),
};

export function _resetarToken() {
  token = null;
}
