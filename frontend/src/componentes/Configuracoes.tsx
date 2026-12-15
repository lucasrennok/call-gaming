import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { api, type Config, type Dados, type NovosSegredos, type Resultado, type TesteConexao } from "../api";
import type { Avisar } from "../App";
import { useIdioma } from "../i18n";
import { formatarMensagem, nomeDoJogo } from "../validar";
import { BarraSalvar, Campo, Card, Estado, Ponto, Resultados } from "./ui";
import { SeusDados } from "./SeusDados";

interface Props {
  dados: Dados;
  onDados: (d: Dados) => void;
  avisar: Avisar;
  onSujo: (s: boolean) => void;
  onReiniciar: () => void;
  onEncerrado: (mensagem: string) => void;
}

const PROVEDORES = [
  { id: "gmail", nome: "Gmail", host: "smtp.gmail.com", porta: 587 },
  { id: "outlook", nome: "Outlook / Hotmail", host: "smtp-mail.outlook.com", porta: 587 },
  { id: "yahoo", nome: "Yahoo", host: "smtp.mail.yahoo.com", porta: 465 },
  { id: "outro", nome: "", host: "", porta: 587 }, // nome vem do idioma
];

const VARIAVEIS = ["{nome}", "{jogo}", "{hora}"];

const SECOES = ["jogo", "mensagens", "discord", "email", "whatsapp", "teste", "dados"] as const;

type Segredo = keyof NovosSegredos;

export function Configuracoes({ dados, onDados, avisar, onSujo, onReiniciar, onEncerrado }: Props) {
  const { t } = useIdioma();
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
  const exemploNome = cfg.contatos.find((c) => c.ativo && c.nome)?.nome || t.exemploNome;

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
      if (!silencioso) avisar(t.configSalvas);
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
              <button type="button" className="btn fantasma" onClick={() => mudarSegredo(k, "")}>{t.segredoRemover}</button>
            )}
            {vaiApagar && (
              <button type="button" className="btn fantasma" onClick={() => mudarSegredo(k, undefined)}>{t.segredoDesfazer}</button>
            )}
          </>
        }
      >
        <input
          type="password"
          autoComplete="off"
          spellCheck={false}
          value={valor ?? ""}
          placeholder={vaiApagar ? t.segredoVaiApagar : salvo ? t.segredoSalvo : t.naoConfigurado}
          onChange={(e) => mudarSegredo(k, e.target.value || undefined)}
        />
      </Campo>
    );
  };

  const recentes = cfg.jogos_recentes.filter((j) => j.caminho);

  return (
    <>
      <nav className="indice" aria-label={t.irPara}>
        {SECOES.map((id) => (
          <a key={id} href={`#secao-${id}`}>{t.secoes[id]}</a>
        ))}
      </nav>

      <Card id="secao-jogo" titulo={t.secoes.jogo} sub={t.jogoSub}>
        <div className="grade">
          <Campo rotulo={t.nomeDoJogo} opcional dica={t.nomeDoJogoDica}>
            <input value={cfg.jogo_nome} maxLength={60} onChange={(e) => mudar({ jogo_nome: e.target.value })} />
          </Campo>
          <Campo rotulo={t.argumentos} opcional dica={t.argumentosDica}>
            <input value={cfg.jogo_args} spellCheck={false} onChange={(e) => mudar({ jogo_args: e.target.value })} />
          </Campo>
          <div className="largo">
            <Campo rotulo={t.caminhoJogo} dica={t.caminhoJogoDica}>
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
            <h3 className="subtitulo">{t.usadosRecentemente}</h3>
            <ul>
              {recentes.map((j) => {
                const atual = j.caminho.toLowerCase() === cfg.jogo.toLowerCase();
                const nome = nomeDoJogo(j.caminho, j.nome);
                return (
                  <li key={j.caminho} className={atual ? "atual" : ""}>
                    <div className="recente-info">
                      <b>{nome}</b>
                      {atual && <span className="etiqueta">{t.emUso}</span>}
                      <span className="caminho" title={j.caminho}>{j.caminho}</span>
                    </div>
                    {!atual && (
                      <div className="recente-acoes">
                        <button className="btn" onClick={() => usarJogo(j.caminho)} aria-label={t.usarJogo(nome)}>{t.usar}</button>
                        <button className="btn fantasma" onClick={() => esquecerJogo(j.caminho)} aria-label={t.esquecerJogo(nome)}>
                          {t.esquecer}
                        </button>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
            <p className="dica">{t.recentesDica}</p>
          </div>
        )}
      </Card>

      <Card id="secao-mensagens" titulo={t.secoes.mensagens} sub={t.mensagensSub}>
        <Campo rotulo={t.mensagensCampo}>
          <textarea ref={textoRef} rows={5} value={mensagens} onChange={(e) => setMensagens(e.target.value)} />
        </Campo>
        <div className="variaveis" role="group" aria-label={t.inserirVariavel}>
          <span className="fraco pequeno">{t.inserir}</span>
          {VARIAVEIS.map((v) => (
            <button key={v} className="chip" onClick={() => inserirVariavel(v)} title={t.variaveis[v]}>
              {v} <span className="fraco">{t.variaveis[v]}</span>
            </button>
          ))}
        </div>
        {listaMensagens.length > 0 && (
          <div className="previa">
            <h3 className="subtitulo">{t.previa(exemploNome)}</h3>
            <ul>
              {listaMensagens.slice(0, 4).map((m, i) => (
                <li key={i}>{formatarMensagem(m, exemploNome, nomeJogo, t.oJogo)}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="grade">
          <Campo rotulo={t.intervalo} dica={t.intervaloDica}>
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
        titulo={t.secoes.discord}
        sub={<><Ponto plataforma="discord" /> {t.discordSub}</>}
      >
        <ol className="passos">
          {t.discordPassos.map((passo, i) => <li key={i}>{passo}</li>)}
        </ol>
        {campoSegredo("discord_bot_token", dados.segredos.discord_bot_token, t.tokenBot, undefined)}
        <div className="linha">
          <button
            className="btn"
            disabled={!!ocupado}
            onClick={() => comSalvar("discord", async () => setTesteDiscord(await api.testarDiscord()))}
          >
            {ocupado === "discord" ? t.testando : t.testarToken}
          </button>
          <Estado ok={testeDiscord ? testeDiscord.ok : null}>
            {testeDiscord?.ok ? t.conectadoComo(testeDiscord.bot ?? "") : testeDiscord?.erro}
          </Estado>
        </div>
      </Card>

      <Card id="secao-email" titulo={t.secoes.email} sub={<><Ponto plataforma="email" /> {t.emailSub}</>}>
        <div className="grade">
          <Campo rotulo={t.provedor}>
            <select
              value={provedor}
              onChange={(e) => {
                const p = PROVEDORES.find((x) => x.id === e.target.value)!;
                if (p.host) mudarEmail({ smtp_host: p.host, smtp_port: p.porta });
                else mudarEmail({ smtp_host: "" });
              }}
            >
              {PROVEDORES.map((p) => <option key={p.id} value={p.id}>{p.nome || t.outro}</option>)}
            </select>
          </Campo>
          <Campo rotulo={t.seuEmail}>
            <input type="email" autoComplete="email" value={cfg.email.usuario}
              onChange={(e) => mudarEmail({ usuario: e.target.value })} />
          </Campo>
          <div className="largo">
            {campoSegredo(
              "smtp_senha",
              dados.segredos.smtp_senha,
              t.senhaApp,
              t.senhaAppDica,
            )}
          </div>
          <Campo rotulo={t.seuNome} opcional dica={t.seuNomeDica}>
            <input value={cfg.email.remetente_nome} maxLength={60}
              onChange={(e) => mudarEmail({ remetente_nome: e.target.value })} />
          </Campo>
          <Campo rotulo={t.assunto}>
            <input value={cfg.email.assunto} maxLength={120} onChange={(e) => mudarEmail({ assunto: e.target.value })} />
          </Campo>
          {provedor === "outro" && (
            <>
              <Campo rotulo={t.servidorSmtp}>
                <input value={cfg.email.smtp_host} spellCheck={false} placeholder="smtp.example.com"
                  onChange={(e) => mudarEmail({ smtp_host: e.target.value })} />
              </Campo>
              <Campo rotulo={t.porta} dica={t.portaDica}>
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
            {ocupado === "email" ? t.testando : t.testarConexao}
          </button>
          <Estado ok={testeEmail ? testeEmail.ok : null}>
            {testeEmail?.ok ? t.emailFuncionou : testeEmail?.erro}
          </Estado>
        </div>
      </Card>

      <Card
        id="secao-whatsapp"
        titulo={t.secoes.whatsapp}
        sub={t.whatsSub}
      >
        <Estado ok={dados.info.sessao_navegador}>
          {dados.info.sessao_navegador ? t.sessaoSalva : t.semLogin}
        </Estado>
        <ol className="passos">
          {t.whatsPassos(cfg.plataformas.instagram).map((passo, i) => <li key={i}>{passo}</li>)}
        </ol>
        <div className="linha">
          <button
            className="btn"
            disabled={!!ocupado}
            onClick={() =>
              comSalvar("login", async () => {
                await api.login();
                avisar(t.loginAberto);
              })
            }
          >
            {t.fazerLogin}
          </button>
          <label className="check">
            <input
              type="checkbox"
              checked={cfg.mostrar_navegador}
              onChange={(e) => mudar({ mostrar_navegador: e.target.checked })}
            />
            {t.mostrarNavegador}
          </label>
        </div>
      </Card>

      <Card id="secao-teste" titulo={t.testarEnvio} sub={t.testarEnvioSub}>
        <button
          className="btn pri"
          disabled={!!ocupado}
          onClick={() => comSalvar("teste", async () => setTeste((await api.enviar()).resultados))}
        >
          {ocupado === "teste" ? t.enviando : t.enviarTeste}
        </button>
      </Card>
      {teste && <Resultados titulo={t.resultadoTeste} itens={teste} />}

      <SeusDados
        dados={dados}
        avisar={avisar}
        onApagado={(novos) => {
          onDados(novos);
          onReiniciar();
        }}
        onEncerrado={onEncerrado}
      />

      <details className="card avancado">
        <summary>{t.avancado}</summary>
        <div className="grade">
          <Campo rotulo={t.pastaPerfil} opcional dica={t.vazioPadrao}>
            <input value={cfg.perfil_dir} spellCheck={false} onChange={(e) => mudar({ perfil_dir: e.target.value })} />
          </Campo>
          <Campo rotulo={t.userAgent} opcional dica={t.vazioPadrao}>
            <input value={cfg.user_agent} spellCheck={false} onChange={(e) => mudar({ user_agent: e.target.value })} />
          </Campo>
        </div>
        <p className="fraco pequeno">
          {t.versao(dados.info.versao)}
        </p>
      </details>

      <BarraSalvar visivel={sujo} salvando={salvando} onSalvar={() => salvar()} onDescartar={descartar} />
    </>
  );
}
