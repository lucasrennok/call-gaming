import { useCallback, useEffect, useState } from "react";
import { api, type Dados } from "./api";
import { Jogar } from "./componentes/Jogar";
import { Contatos } from "./componentes/Contatos";
import { Configuracoes } from "./componentes/Configuracoes";
import { Toast, type Aviso } from "./componentes/ui";

export type Aba = "jogar" | "contatos" | "config";
export type Avisar = (texto: string, erro?: boolean) => void;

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

  const irPara = (nova: Aba) => {
    if (nova === aba) return;
    if (sujo && !window.confirm("Você tem alterações não salvas. Sair mesmo assim?")) return;
    setSujo(false);
    setAba(nova);
  };

  const desligar = async () => {
    if (sujo && !window.confirm("Você tem alterações não salvas. Fechar mesmo assim?")) return;
    await api.desligar().catch(() => undefined);
    setDesligado(true);
  };

  if (desligado) {
    return <div className="centro">O callGaming foi fechado. Pode fechar esta aba.</div>;
  }
  if (erro) {
    return (
      <div className="centro">
        <p>{erro}</p>
        <button className="btn" onClick={() => window.location.reload()}>Tentar de novo</button>
      </div>
    );
  }
  if (!dados) return <div className="centro fraco">Carregando…</div>;

  const props = { dados, onDados: setDados, avisar, onSujo: setSujo };

  return (
    <>
      <header className="topo">
        <div className="marca">
          <span className="logo">cg</span>
          <b>callGaming</b>
        </div>
        <nav className="abas" role="tablist">
          {ABAS.map((a) => (
            <button
              key={a.id}
              role="tab"
              aria-selected={aba === a.id}
              className={aba === a.id ? "ativa" : ""}
              onClick={() => irPara(a.id)}
            >
              {a.nome}
            </button>
          ))}
        </nav>
        <button className="btn fantasma desligar" onClick={desligar} title="Fechar o callGaming">
          Fechar app
        </button>
      </header>

      <main className="conteudo">
        {aba === "jogar" && <Jogar {...props} irPara={irPara} />}
        {aba === "contatos" && <Contatos {...props} />}
        {aba === "config" && <Configuracoes {...props} />}
      </main>

      <Toast aviso={aviso} />
    </>
  );
}
