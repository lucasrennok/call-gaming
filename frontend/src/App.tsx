import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { api, type Dados } from "./api";
import { Jogar } from "./componentes/Jogar";
import { Contatos } from "./componentes/Contatos";
import { Configuracoes } from "./componentes/Configuracoes";
import { Toast, type Aviso } from "./componentes/ui";

export type Aba = "jogar" | "contatos" | "config";
export type Avisar = (texto: string, erro?: boolean) => void;
/** Ir pra uma aba e, se quiser, rolar até uma seção dela. */
export type IrPara = (aba: Aba, secao?: string) => void;

const ABAS: { id: Aba; nome: string }[] = [
  { id: "jogar", nome: "Jogar" },
  { id: "contatos", nome: "Contatos" },
  { id: "config", nome: "Configurações" },
];

export default function App() {
  const [dados, setDados] = useState<Dados | null>(null);
  const [erro, setErro] = useState("");
  const [aba, setAba] = useState<Aba>("jogar");
  const [sujo, setSujo] = useState(false);
  const [aviso, setAviso] = useState<Aviso | null>(null);
  const [desligado, setDesligado] = useState(false);
  const secaoPendente = useRef<string | null>(null);
  const botoesAba = useRef<Record<Aba, HTMLButtonElement | null>>({ jogar: null, contatos: null, config: null });

  const avisar: Avisar = useCallback((texto, ehErro = false) => {
    setAviso({ texto, erro: ehErro, id: Date.now() });
  }, []);

  useEffect(() => {
    api.carregar().then(setDados).catch((e: Error) => setErro(e.message));
  }, []);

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
    if (nova !== aba && sujo && !window.confirm("Você tem alterações não salvas. Sair mesmo assim?")) return;
    if (nova !== aba) setSujo(false);
    secaoPendente.current = secao ?? null;
    if (nova === aba && secao) {
      document.getElementById(secao)?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    setAba(nova);
  };

  // setas ←/→, Home e End entre as abas (padrão de acessibilidade pra tabs)
  const teclaNasAbas = (e: KeyboardEvent) => {
    const i = ABAS.findIndex((a) => a.id === aba);
    const destino =
      e.key === "ArrowRight" ? ABAS[(i + 1) % ABAS.length]
      : e.key === "ArrowLeft" ? ABAS[(i - 1 + ABAS.length) % ABAS.length]
      : e.key === "Home" ? ABAS[0]
      : e.key === "End" ? ABAS[ABAS.length - 1]
      : null;
    if (!destino) return;
    e.preventDefault();
    irPara(destino.id);
    botoesAba.current[destino.id]?.focus();
  };

  const desligar = async () => {
    if (sujo && !window.confirm("Você tem alterações não salvas. Fechar mesmo assim?")) return;
    if (!window.confirm("Fechar o callGaming? Pra abrir de novo, rode o app outra vez.")) return;
    await api.desligar().catch(() => undefined);
    setDesligado(true);
  };

  if (desligado) {
    return <main className="centro">O callGaming foi fechado. Pode fechar esta aba.</main>;
  }
  if (erro) {
    return (
      <main className="centro">
        <p role="alert">{erro}</p>
        <p className="fraco">Confira se o callGaming está aberto e tente de novo.</p>
        <button className="btn" onClick={() => window.location.reload()}>Tentar de novo</button>
      </main>
    );
  }
  if (!dados) return <main className="centro fraco" aria-busy="true">Carregando…</main>;

  const props = { dados, onDados: setDados, avisar, onSujo: setSujo, irPara };

  return (
    <>
      <a className="pular" href="#conteudo">Pular para o conteúdo</a>
      <header className="topo">
        <div className="marca">
          <span className="logo" aria-hidden>cg</span>
          <span className="marca-nome">callGaming</span>
        </div>
        <nav aria-label="Seções">
          <div className="abas" role="tablist" aria-label="Seções do app" onKeyDown={teclaNasAbas}>
            {ABAS.map((a) => (
              <button
                key={a.id}
                ref={(el) => { botoesAba.current[a.id] = el; }}
                id={`aba-${a.id}`}
                role="tab"
                aria-selected={aba === a.id}
                aria-controls="conteudo"
                tabIndex={aba === a.id ? 0 : -1}
                className={aba === a.id ? "ativa" : ""}
                onClick={() => irPara(a.id)}
              >
                {a.nome}
              </button>
            ))}
          </div>
        </nav>
        <button className="btn fantasma desligar" onClick={desligar}>
          Fechar app
        </button>
      </header>

      <main id="conteudo" tabIndex={-1}>
        <div className="conteudo" role="tabpanel" aria-labelledby={`aba-${aba}`}>
          {aba === "jogar" && <Jogar {...props} />}
          {aba === "contatos" && (
            <>
              <h1 className="titulo-pagina">Contatos</h1>
              <Contatos {...props} />
            </>
          )}
          {aba === "config" && (
            <>
              <h1 className="titulo-pagina">Configurações</h1>
              <Configuracoes {...props} />
            </>
          )}
        </div>
      </main>

      <Toast aviso={aviso} />
    </>
  );
}
