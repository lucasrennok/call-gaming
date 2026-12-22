import { useCallback, useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { api, definirIdiomaApi, type Dados } from "./api";
import { IDIOMAS, ProvedorIdioma, TEXTOS, idiomaDoNavegador, type Idioma } from "./i18n";
import { Jogar } from "./componentes/Jogar";
import { Contatos } from "./componentes/Contatos";
import { Configuracoes } from "./componentes/Configuracoes";
import { Toast, type Aviso } from "./componentes/ui";

export type Aba = "jogar" | "contatos" | "config";
export type Avisar = (texto: string, erro?: boolean) => void;
/** Ir pra uma aba e, se quiser, rolar até uma seção dela. */
export type IrPara = (aba: Aba, secao?: string) => void;

const ABAS: Aba[] = ["jogar", "contatos", "config"];

export default function App() {
  const [dados, setDados] = useState<Dados | null>(null);
  const [idioma, setIdioma] = useState<Idioma>(idiomaDoNavegador);
  const [erro, setErro] = useState("");
  const [aba, setAba] = useState<Aba>("jogar");
  const [sujo, setSujo] = useState(false);
  const [aviso, setAviso] = useState<Aviso | null>(null);
  const [desligado, setDesligado] = useState(false);
  const [mensagemFinal, setMensagemFinal] = useState("");
  const [versao, setVersao] = useState(0); // muda pra remontar a aba (ex: depois de apagar os dados)
  const secaoPendente = useRef<string | null>(null);
  const botoesAba = useRef<Record<Aba, HTMLButtonElement | null>>({ jogar: null, contatos: null, config: null });
  const idSeletor = useId();
  const t = TEXTOS[idioma];

  const avisar: Avisar = useCallback((texto, ehErro = false) => {
    setAviso({ texto, erro: ehErro, id: Date.now() });
  }, []);

  // idioma: o pedido de erro sai traduzido e o <html lang> acompanha (leitores de tela)
  useEffect(() => {
    definirIdiomaApi(idioma);
    document.documentElement.lang = IDIOMAS.find((i) => i.id === idioma)!.html;
  }, [idioma]);

  useEffect(() => {
    definirIdiomaApi(idioma);
    api
      .carregar()
      .then(async (d) => {
        if (d.config.idioma) {
          setIdioma(d.config.idioma);
          setDados(d);
          return;
        }
        // primeira vez: guarda o idioma do navegador (o backend troca as mensagens padrão)
        const escolhido = idiomaDoNavegador();
        setIdioma(escolhido);
        setDados(await api.salvar({ ...d.config, idioma: escolhido }).catch(() => d));
      })
      .catch((e: Error) => setErro(e.message));
    // só na primeira carga
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ao abrir, o backend procura os jogos do PC em segundo plano: busca a lista quando ficar pronta
  const procurouJogos = !!dados?.config.jogos_detectados_em;
  useEffect(() => {
    if (!dados || procurouJogos) return;
    let tentativas = 0;
    const timer = setInterval(async () => {
      tentativas += 1;
      try {
        const d = await api.carregar();
        if (d.config.jogos_detectados_em || tentativas >= 10) {
          clearInterval(timer);
          setDados((atual) => atual && {
            ...atual,
            config: {
              ...atual.config,
              jogos_detectados: d.config.jogos_detectados,
              jogos_detectados_em: d.config.jogos_detectados_em || "-",
            },
          });
        }
      } catch {
        if (tentativas >= 10) clearInterval(timer);
      }
    }, 1500);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [!!dados, procurouJogos]);

  useEffect(() => {
    const antes = (e: BeforeUnloadEvent) => {
      if (sujo) e.preventDefault();
    };
    window.addEventListener("beforeunload", antes);
    return () => window.removeEventListener("beforeunload", antes);
  }, [sujo]);

  // depois de trocar de aba, rola e foca a seção pedida (ex: "Falta o token" → card do Discord)
  useEffect(() => {
    const id = secaoPendente.current;
    if (!id) return;
    secaoPendente.current = null;
    const alvo = document.getElementById(id);
    if (alvo) {
      alvo.scrollIntoView({ behavior: "smooth", block: "start" });
      alvo.querySelector<HTMLElement>("input, textarea, select, button")?.focus({ preventScroll: true });
    }
  }, [aba]);

  const irPara: IrPara = (nova, secao) => {
    if (nova !== aba && sujo && !window.confirm(t.confirmarSairSujo)) return;
    if (nova !== aba) setSujo(false);
    secaoPendente.current = secao ?? null;
    if (nova === aba && secao) {
      document.getElementById(secao)?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    setAba(nova);
  };

  const trocarIdioma = async (novo: Idioma) => {
    if (sujo && !window.confirm(t.confirmarSairSujo)) return;
    setSujo(false);
    definirIdiomaApi(novo);
    if (!dados) return setIdioma(novo);
    try {
      // salva primeiro: o backend troca as mensagens padrão pro idioma novo, e a aba
      // remonta (key) já com os dados e os textos novos juntos
      const novos = await api.salvar({ ...dados.config, idioma: novo });
      setDados(novos);
      setIdioma(novo);
    } catch (e) {
      setIdioma(novo);
      avisar((e as Error).message, true);
    }
  };

  // setas ←/→, Home e End entre as abas (padrão de acessibilidade pra tabs)
  const teclaNasAbas = (e: KeyboardEvent) => {
    const i = ABAS.indexOf(aba);
    const destino =
      e.key === "ArrowRight" ? ABAS[(i + 1) % ABAS.length]
      : e.key === "ArrowLeft" ? ABAS[(i - 1 + ABAS.length) % ABAS.length]
      : e.key === "Home" ? ABAS[0]
      : e.key === "End" ? ABAS[ABAS.length - 1]
      : null;
    if (!destino) return;
    e.preventDefault();
    irPara(destino);
    botoesAba.current[destino]?.focus();
  };

  const desligar = async () => {
    if (sujo && !window.confirm(t.confirmarFecharSujo)) return;
    if (!window.confirm(t.confirmarFechar)) return;
    await api.desligar().catch(() => undefined);
    setDesligado(true);
  };

  if (desligado || mensagemFinal) {
    return <main className="centro" role="status">{mensagemFinal || t.fechado}</main>;
  }
  if (erro) {
    return (
      <main className="centro">
        <p role="alert">{erro}</p>
        <p className="fraco">{t.semConexao}</p>
        <button className="btn" onClick={() => window.location.reload()}>{t.tentarDeNovo}</button>
      </main>
    );
  }
  if (!dados) return <main className="centro fraco" aria-busy="true">{t.carregando}</main>;

  const props = { dados, onDados: setDados, avisar, onSujo: setSujo, irPara };
  const reiniciar = () => {
    setSujo(false);
    setVersao((v) => v + 1);
  };

  return (
    <ProvedorIdioma idioma={idioma}>
      <a className="pular" href="#conteudo">{t.pularConteudo}</a>
      <header className="topo">
        <div className="marca">
          <span className="logo" aria-hidden>cg</span>
          <span className="marca-nome">callGaming</span>
        </div>
        <nav aria-label={t.secoesApp}>
          <div className="abas" role="tablist" aria-label={t.secoesApp} onKeyDown={teclaNasAbas}>
            {ABAS.map((a) => (
              <button
                key={a}
                ref={(el) => { botoesAba.current[a] = el; }}
                id={`aba-${a}`}
                role="tab"
                aria-selected={aba === a}
                aria-controls="conteudo"
                tabIndex={aba === a ? 0 : -1}
                className={aba === a ? "ativa" : ""}
                onClick={() => irPara(a)}
              >
                {t.abas[a]}
              </button>
            ))}
          </div>
        </nav>
        <div className="topo-direita">
          <label htmlFor={idSeletor} className="sr-only">{t.idioma}</label>
          <span className="globo" aria-hidden>🌐</span>
          <select
            id={idSeletor}
            className="seletor-idioma"
            value={idioma}
            onChange={(e) => trocarIdioma(e.target.value as Idioma)}
          >
            {IDIOMAS.map((i) => (
              <option key={i.id} value={i.id} lang={i.html}>{i.nome}</option>
            ))}
          </select>
          <button className="btn fantasma" onClick={desligar}>{t.fecharApp}</button>
        </div>
      </header>

      <main id="conteudo" tabIndex={-1}>
        {/* key: ao trocar de idioma a aba remonta com os textos/padrões novos */}
        <div className="conteudo" role="tabpanel" aria-labelledby={`aba-${aba}`} key={`${aba}-${idioma}-${versao}`}>
          {aba === "jogar" && <Jogar {...props} />}
          {aba === "contatos" && (
            <>
              <h1 className="titulo-pagina">{t.abas.contatos}</h1>
              <Contatos {...props} />
            </>
          )}
          {aba === "config" && (
            <>
              <h1 className="titulo-pagina">{t.abas.config}</h1>
              <Configuracoes {...props} onReiniciar={reiniciar} onEncerrado={setMensagemFinal} />
            </>
          )}
        </div>
      </main>

      <Toast aviso={aviso} />
    </ProvedorIdioma>
  );
}
