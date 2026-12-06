import { useEffect, useState, type ReactNode } from "react";
import { PLATAFORMAS, type Resultado } from "../api";

export interface Aviso {
  texto: string;
  erro: boolean;
  id: number;
}

export function Toast({ aviso }: { aviso: Aviso | null }) {
  const [visivel, setVisivel] = useState(false);
  useEffect(() => {
    if (!aviso) return;
    setVisivel(true);
    const t = setTimeout(() => setVisivel(false), 3000);
    return () => clearTimeout(t);
  }, [aviso]);
  if (!aviso) return null;
  return (
    <div role="status" className={`toast ${visivel ? "on" : ""} ${aviso.erro ? "erro" : ""}`}>
      {aviso.texto}
    </div>
  );
}

export function BarraSalvar({ visivel, salvando, onSalvar, onDescartar }: {
  visivel: boolean;
  salvando: boolean;
  onSalvar: () => void;
  onDescartar: () => void;
}) {
  if (!visivel) return null;
  return (
    <div className="barra-salvar">
      <span>Alterações não salvas</span>
      <button className="btn" onClick={onDescartar} disabled={salvando}>Descartar</button>
      <button className="btn pri" onClick={onSalvar} disabled={salvando}>
        {salvando ? "Salvando…" : "Salvar"}
      </button>
    </div>
  );
}

export function Ponto({ plataforma }: { plataforma: string }) {
  return <span className={`ponto p-${plataforma}`} aria-hidden />;
}

export function Card({ titulo, sub, children, acao }: {
  titulo: string;
  sub?: ReactNode;
  children: ReactNode;
  acao?: ReactNode;
}) {
  return (
    <section className="card">
      <div className="card-topo">
        <div>
          <h2>{titulo}</h2>
          {sub && <p className="sub">{sub}</p>}
        </div>
        {acao}
      </div>
      {children}
    </section>
  );
}

export function Campo({ rotulo, erro, dica, children }: {
  rotulo: string;
  erro?: string | null;
  dica?: ReactNode;
  children: ReactNode;
}) {
  return (
    <label className={`campo ${erro ? "com-erro" : ""}`}>
      <span className="rotulo">{rotulo}</span>
      {children}
      {erro ? <span className="erro-campo">{erro}</span> : dica && <span className="dica">{dica}</span>}
    </label>
  );
}

export function Resultados({ titulo, jogo, itens }: {
  titulo: string;
  jogo?: { ok: boolean; erro: string };
  itens: Resultado[];
}) {
  const falhas = itens.filter((r) => !r.ok).length + (jogo && !jogo.ok ? 1 : 0);
  return (
    <section className="card">
      <div className="card-topo">
        <h2>{titulo}</h2>
        <span className={`selo ${falhas ? "ruim" : "bom"}`}>
          {falhas ? `${falhas} com problema` : "tudo certo"}
        </span>
      </div>
      <ul className="resultados">
        {jogo && (
          <li>
            <span className="res-plat">Jogo</span>
            <span>{jogo.ok ? "aberto" : jogo.erro}</span>
            <span className={jogo.ok ? "ok" : "falha"}>{jogo.ok ? "✓" : "✕"}</span>
          </li>
        )}
        {itens.length === 0 && (
          <li className="fraco">Ninguém pra chamar: ligue uma plataforma e preencha os contatos.</li>
        )}
        {itens.map((r, i) => (
          <li key={i}>
            <span className="res-plat">
              <Ponto plataforma={r.plataforma} />
              {PLATAFORMAS.find((p) => p.id === r.plataforma)?.nome ?? r.plataforma}
            </span>
            <span>
              <b>{r.contato}</b>
              {r.erro && <span className="fraco"> · {r.erro}</span>}
            </span>
            <span className={r.ok ? "ok" : "falha"}>{r.ok ? "✓" : "✕"}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
