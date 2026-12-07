import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { api, type Config, type Dados, type NovosSegredos, type Resultado, type TesteConexao } from "../api";
import type { Avisar } from "../App";
import { formatarMensagem, nomeDoJogo } from "../validar";
import { BarraSalvar, Campo, Card, Estado, Ponto, Resultados } from "./ui";

interface Props {
  dados: Dados;
  onDados: (d: Dados) => void;
  avisar: Avisar;
  onSujo: (s: boolean) => void;
}

const PROVEDORES = [
  { id: "gmail", nome: "Gmail", host: "smtp.gmail.com", porta: 587 },
  { id: "outlook", nome: "Outlook / Hotmail", host: "smtp-mail.outlook.com", porta: 587 },
  { id: "yahoo", nome: "Yahoo", host: "smtp.mail.yahoo.com", porta: 465 },
  { id: "outro", nome: "Outro", host: "", porta: 587 },
];

const VARIAVEIS = [
  { chave: "{nome}", texto: "nome da pessoa" },
  { chave: "{jogo}", texto: "nome do jogo" },
  { chave: "{hora}", texto: "hora atual" },
];

const SECOES = [
  ["secao-jogo", "Jogo"],
  ["secao-mensagens", "Mensagens"],
  ["secao-discord", "Discord"],
  ["secao-email", "Email"],
  ["secao-whatsapp", "WhatsApp e Instagram"],
  ["secao-teste", "Testar"],
] as const;

type Segredo = keyof NovosSegredos;

export function Configuracoes({ dados, onDados, avisar, onSujo }: Props) {
  const [cfg, setCfg] = useState<Config>(dados.config);
  const [mensagens, setMensagens] = useState(dados.config.mensagens.join("\n"));
  const [seg, setSeg] = useState<NovosSegredos>({});
  const [salvando, setSalvando] = useState(false);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const [teste, setTeste] = useState<Resultado[] | null>(null);
  const [testeDiscord, setTesteDiscord] = useState<TesteConexao | null>(null);
  const [testeEmail, setTesteEmail] = useState<TesteConexao | null>(null);
  const textoRef = useRef<HTMLTextAreaElement>(null);
  const idLista = useId();

  const listaMensagens = mensagens.split("\n").map((m) => m.trim()).filter(Boolean);
  const sujo =
    JSON.stringify({ ...cfg, mensagens: listaMensagens }) !== JSON.stringify(dados.config) ||
    seg.discord_bot_token !== undefined ||
    seg.smtp_senha !== undefined;
  useEffect(() => onSujo(sujo), [sujo, onSujo]);

  const mudar = (parcial: Partial<Config>) => setCfg((c) => ({ ...c, ...parcial }));
  const mudarEmail = (parcial: Partial<Config["email"]>) =>
    setCfg((c) => ({ ...c, email: { ...c.email, ...parcial } }));
  const mudarSegredo = (k: Segredo, v: string | undefined) => setSeg((s) => ({ ...s, [k]: v }));

  const provedor = PROVEDORES.find((p) => p.host && p.host === cfg.email.smtp_host)?.id ?? "outro";
  const nomeJogo = nomeDoJogo(cfg.jogo, cfg.jogo_nome);
  const exemploNome = cfg.contatos.find((c) => c.ativo && c.nome)?.nome || "Amigo";

  const descartar = () => {
    setCfg(dados.config);
    setMensagens(dados.config.mensagens.join("\n"));
    setSeg({});
  };

  const salvar = async (silencioso = false): Promise<boolean> => {
    setSalvando(true);
    try {
      let novo = await api.salvar({ ...cfg, mensagens: listaMensagens });
      if (seg.discord_bot_token !== undefined || seg.smtp_senha !== undefined) {
        novo = await api.salvarSegredos(seg);
      }
      onDados(novo);
      setCfg(novo.config);
      setMensagens(novo.config.mensagens.join("\n"));
      setSeg({});
      if (!silencioso) avisar("Configurações salvas");
      return true;
    } catch (e) {
      avisar((e as Error).message, true);
      return false;
    } finally {
      setSalvando(false);
    }
  };

  /** Salva o que tiver pendente e roda a ação (testes usam o que está salvo). */
  const comSalvar = async (nome: string, fn: () => Promise<void>) => {
    if (sujo && !(await salvar(true))) return;
    setOcupado(nome);
    try {
      await fn();
    } catch (e) {
      avisar((e as Error).message, true);
    } finally {
      setOcupado(null);
    }
  };

  const usarJogo = (caminho: string) => {
    const j = cfg.jogos_recentes.find((x) => x.caminho === caminho);
    if (j) mudar({ jogo: j.caminho, jogo_args: j.args, jogo_nome: j.nome });
  };

  const esquecerJogo = (caminho: string) =>
    mudar({ jogos_recentes: cfg.jogos_recentes.filter((j) => j.caminho !== caminho) });

  const inserirVariavel = (chave: string) => {
    const t = textoRef.current;
    const ini = t?.selectionStart ?? mensagens.length;
    const fim = t?.selectionEnd ?? mensagens.length;
    setMensagens(mensagens.slice(0, ini) + chave + mensagens.slice(fim));
    requestAnimationFrame(() => {
      t?.focus();
      t?.setSelectionRange(ini + chave.length, ini + chave.length);
    });
  };

  const campoSegredo = (k: Segredo, salvo: boolean, rotulo: string, dica: ReactNode) => {
    const valor = seg[k];
    const vaiApagar = valor === "";
    return (
      <Campo
        rotulo={rotulo}
        dica={dica}
        extra={
          <>
            {salvo && !vaiApagar && (
              <button type="button" className="btn fantasma" onClick={() => mudarSegredo(k, "")}>Remover</button>
            )}
            {vaiApagar && (
              <button type="button" className="btn fantasma" onClick={() => mudarSegredo(k, undefined)}>Desfazer</button>
            )}
          </>
        }
      >
        <input
          type="password"
          autoComplete="off"
          spellCheck={false}
          value={valor ?? ""}
          placeholder={vaiApagar ? "Vai ser removido ao salvar" : salvo ? "•••••••• (salvo — digite pra trocar)" : "Não configurado"}
          onChange={(e) => mudarSegredo(k, e.target.value || undefined)}
        />
      </Campo>
    );
  };

  const recentes = cfg.jogos_recentes.filter((j) => j.caminho);

  return (
    <>
      <nav className="indice" aria-label="Ir para">
        {SECOES.map(([id, nome]) => (
          <a key={id} href={`#${id}`}>{nome}</a>
        ))}
      </nav>

      <Card id="secao-jogo" titulo="Jogo" sub="O que abre quando você clica em jogar.">
        <div className="grade">
          <Campo rotulo="Nome do jogo" opcional dica="Aparece na tela e na mensagem ({jogo}). Ex: Valorant.">
            <input value={cfg.jogo_nome} maxLength={60} onChange={(e) => mudar({ jogo_nome: e.target.value })} />
          </Campo>
          <Campo rotulo="Argumentos" opcional dica="Ex: --launch-product=valorant --launch-patchline=live">
            <input value={cfg.jogo_args} spellCheck={false} onChange={(e) => mudar({ jogo_args: e.target.value })} />
          </Campo>
          <div className="largo">
            <Campo
              rotulo="Caminho do jogo"
              dica="Um .exe, um atalho (.lnk), a pasta do Riot Client ou um link steam://. Os que você já usou aparecem como sugestão."
            >
              <input
                value={cfg.jogo}
                list={idLista}
                spellCheck={false}
                placeholder="C:\Riot Games\Riot Client"
                onChange={(e) => {
                  const igual = cfg.jogos_recentes.find((j) => j.caminho === e.target.value);
                  if (igual) usarJogo(igual.caminho);
                  else mudar({ jogo: e.target.value });
                }}
              />
            </Campo>
            <datalist id={idLista}>
              {recentes.map((j) => (
                <option key={j.caminho} value={j.caminho}>{nomeDoJogo(j.caminho, j.nome)}</option>
              ))}
            </datalist>
          </div>
        </div>

        {recentes.length > 0 && (
          <div className="recentes">
            <h3 className="subtitulo">Usados recentemente</h3>
            <ul>
              {recentes.map((j) => {
                const atual = j.caminho.toLowerCase() === cfg.jogo.toLowerCase();
                const nome = nomeDoJogo(j.caminho, j.nome);
                return (
                  <li key={j.caminho} className={atual ? "atual" : ""}>
                    <div className="recente-info">
                      <b>{nome}</b>
                      {atual && <span className="etiqueta">em uso</span>}
                      <span className="caminho" title={j.caminho}>{j.caminho}</span>
                    </div>
                    {!atual && (
                      <div className="recente-acoes">
                        <button className="btn" onClick={() => usarJogo(j.caminho)} aria-label={`Usar ${nome}`}>Usar</button>
                        <button className="btn fantasma" onClick={() => esquecerJogo(j.caminho)} aria-label={`Esquecer ${nome}`}>
                          Esquecer
                        </button>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
            <p className="dica">Ficam salvos os últimos 10 jogos, mesmo se você fechar o app ou trocar de navegador.</p>
          </div>
        )}
      </Card>

      <Card id="secao-mensagens" titulo="Mensagens" sub="Uma por linha. Cada pessoa recebe uma sorteada.">
        <Campo rotulo="Mensagens (uma por linha)">
          <textarea ref={textoRef} rows={5} value={mensagens} onChange={(e) => setMensagens(e.target.value)} />
        </Campo>
        <div className="variaveis" role="group" aria-label="Inserir variável na mensagem">
          <span className="fraco pequeno">Inserir:</span>
          {VARIAVEIS.map((v) => (
            <button key={v.chave} className="chip" onClick={() => inserirVariavel(v.chave)} title={v.texto}>
              {v.chave} <span className="fraco">{v.texto}</span>
            </button>
          ))}
        </div>
        {listaMensagens.length > 0 && (
          <div className="previa">
            <h3 className="subtitulo">Prévia (pra {exemploNome})</h3>
            <ul>
              {listaMensagens.slice(0, 4).map((m, i) => (
                <li key={i}>{formatarMensagem(m, exemploNome, nomeJogo)}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="grade">
          <Campo
            rotulo="Intervalo entre mensagens (segundos)"
            dica="Uma pausa entre uma pessoa e outra deixa o envio mais natural no WhatsApp e no Instagram."
          >
            <input
              type="number"
              min={0}
              max={30}
              inputMode="numeric"
              value={cfg.intervalo_envio}
              onChange={(e) => mudar({ intervalo_envio: Math.max(0, Math.min(30, Number(e.target.value) || 0)) })}
            />
          </Campo>
        </div>
      </Card>

      <Card
        id="secao-discord"
        titulo="Discord"
        sub={<><Ponto plataforma="discord" /> As DMs saem por um bot seu: é o jeito oficial, sem risco de ban.</>}
      >
        <ol className="passos">
          <li>Crie um app no <a href="https://discord.com/developers/applications" target="_blank" rel="noreferrer">Developer Portal</a> → aba <b>Bot</b> → <b>Reset Token</b>.</li>
          <li>Em <b>OAuth2 → URL Generator</b>, marque <b>bot</b> e use o link pra pôr o bot num servidor onde seus amigos estão.</li>
          <li>Cole o token abaixo e clique em <b>Testar</b>.</li>
        </ol>
        {campoSegredo("discord_bot_token", dados.segredos.discord_bot_token, "Token do bot", undefined)}
        <div className="linha">
          <button
            className="btn"
            disabled={!!ocupado}
            onClick={() => comSalvar("discord", async () => setTesteDiscord(await api.testarDiscord()))}
          >
            {ocupado === "discord" ? "Testando…" : "Testar token"}
          </button>
          <Estado ok={testeDiscord ? testeDiscord.ok : null}>
            {testeDiscord?.ok ? `Conectado como ${testeDiscord.bot}` : testeDiscord?.erro}
          </Estado>
        </div>
      </Card>

      <Card id="secao-email" titulo="Email" sub={<><Ponto plataforma="email" /> Sai da sua conta de email.</>}>
        <div className="grade">
          <Campo rotulo="Provedor">
            <select
              value={provedor}
              onChange={(e) => {
                const p = PROVEDORES.find((x) => x.id === e.target.value)!;
                if (p.host) mudarEmail({ smtp_host: p.host, smtp_port: p.porta });
                else mudarEmail({ smtp_host: "" });
              }}
            >
              {PROVEDORES.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
            </select>
          </Campo>
          <Campo rotulo="Seu email">
            <input type="email" autoComplete="email" value={cfg.email.usuario}
              onChange={(e) => mudarEmail({ usuario: e.target.value })} />
          </Campo>
          <div className="largo">
            {campoSegredo(
              "smtp_senha",
              dados.segredos.smtp_senha,
              "Senha de app",
              <>
                A senha normal não funciona. No Gmail: ative a verificação em 2 etapas e gere uma{" "}
                <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer">senha de app</a>.
              </>,
            )}
          </div>
          <Campo rotulo="Seu nome" opcional dica="Aparece como remetente.">
            <input value={cfg.email.remetente_nome} maxLength={60}
              onChange={(e) => mudarEmail({ remetente_nome: e.target.value })} />
          </Campo>
          <Campo rotulo="Assunto">
            <input value={cfg.email.assunto} maxLength={120} onChange={(e) => mudarEmail({ assunto: e.target.value })} />
          </Campo>
          {provedor === "outro" && (
            <>
              <Campo rotulo="Servidor SMTP">
                <input value={cfg.email.smtp_host} spellCheck={false} placeholder="smtp.seuprovedor.com"
                  onChange={(e) => mudarEmail({ smtp_host: e.target.value })} />
              </Campo>
              <Campo rotulo="Porta" dica="587 (STARTTLS) ou 465 (SSL).">
                <input inputMode="numeric" value={cfg.email.smtp_port}
                  onChange={(e) => mudarEmail({ smtp_port: Number(e.target.value.replace(/\D/g, "")) || 0 })} />
              </Campo>
            </>
          )}
        </div>
        <div className="linha">
          <button
            className="btn"
            disabled={!!ocupado}
            onClick={() => comSalvar("email", async () => setTesteEmail(await api.testarEmail()))}
          >
            {ocupado === "email" ? "Testando…" : "Testar conexão"}
          </button>
          <Estado ok={testeEmail ? testeEmail.ok : null}>
            {testeEmail?.ok ? "Login no email funcionou" : testeEmail?.erro}
          </Estado>
        </div>
      </Card>

      <Card
        id="secao-whatsapp"
        titulo="WhatsApp e Instagram"
        sub="Vão por um navegador invisível que usa a sua sessão. Faça login uma vez."
      >
        <Estado ok={dados.info.sessao_navegador}>
          {dados.info.sessao_navegador ? "Sessão salva. Se der erro de login, é só entrar de novo." : "Você ainda não fez login."}
        </Estado>
        <ol className="passos">
          <li>Clique em <b>Fazer login</b>: abre uma janela do navegador (na primeira vez ele baixa o navegador, demora um pouco).</li>
          <li>Leia o QR Code do WhatsApp{cfg.plataformas.instagram ? " e entre no Instagram" : ""}.</li>
          <li>Feche a janela. A sessão fica salva.</li>
        </ol>
        <div className="linha">
          <button
            className="btn"
            disabled={!!ocupado}
            onClick={() =>
              comSalvar("login", async () => {
                await api.login();
                avisar("Navegador aberto: faça login e feche a janela quando terminar");
              })
            }
          >
            Fazer login
          </button>
          <label className="check">
            <input
              type="checkbox"
              checked={cfg.mostrar_navegador}
              onChange={(e) => mudar({ mostrar_navegador: e.target.checked })}
            />
            Mostrar o navegador durante o envio (bom pra testar)
          </label>
        </div>
      </Card>

      <Card id="secao-teste" titulo="Testar envio" sub="Manda agora, de verdade, pra todo mundo marcado. Não abre o jogo.">
        <button
          className="btn pri"
          disabled={!!ocupado}
          onClick={() => comSalvar("teste", async () => setTeste((await api.enviar()).resultados))}
        >
          {ocupado === "teste" ? "Enviando… (pode levar 1 min)" : "Enviar mensagem de teste"}
        </button>
      </Card>
      {teste && <Resultados titulo="Resultado do teste" itens={teste} />}

      <details className="card avancado">
        <summary>Avançado</summary>
        <div className="grade">
          <Campo rotulo="Pasta do perfil do navegador" opcional dica="Vazio = padrão.">
            <input value={cfg.perfil_dir} spellCheck={false} onChange={(e) => mudar({ perfil_dir: e.target.value })} />
          </Campo>
          <Campo rotulo="User agent" opcional dica="Vazio = padrão.">
            <input value={cfg.user_agent} spellCheck={false} onChange={(e) => mudar({ user_agent: e.target.value })} />
          </Campo>
        </div>
        <p className="fraco pequeno">
          Seus dados ficam em <code>{dados.info.pasta}</code> (senhas no <code>.env</code>). Versão {dados.info.versao}.
        </p>
      </details>

      <BarraSalvar visivel={sujo} salvando={salvando} onSalvar={() => salvar()} onDescartar={descartar} />
    </>
  );
}
