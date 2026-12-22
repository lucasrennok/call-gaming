import {
  cloneElement,
  isValidElement,
  useEffect,
  useId,
  useState,
  type ReactElement,
  type ReactNode,
} from "react";
import { PLATAFORMAS, type Resultado } from "../api";
import { useIdioma } from "../i18n";

export interface Aviso {
  texto: string;
  erro: boolean;
  id: number;
}

/** Aviso rápido. Leitores de tela anunciam (erro com prioridade). */
export function Toast({ aviso }: { aviso: Aviso | null }) {
  const [visivel, setVisivel] = useState(false);
  useEffect(() => {
    if (!aviso) return;
    setVisivel(true);
    const t = setTimeout(() => setVisivel(false), aviso.erro ? 6000 : 3500);
    return () => clearTimeout(t);
  }, [aviso]);
  return (
    <div
      role={aviso?.erro ? "alert" : "status"}
      aria-live={aviso?.erro ? "assertive" : "polite"}
      className={`toast ${visivel ? "on" : ""} ${aviso?.erro ? "erro" : ""}`}
    >
      {visivel && aviso ? aviso.texto : ""}
    </div>
  );
}

export function BarraSalvar({ visivel, salvando, onSalvar, onDescartar }: {
  visivel: boolean;
  salvando: boolean;
  onSalvar: () => void;
  onDescartar: () => void;
}) {
  const { t } = useIdioma();
  if (!visivel) return null;
  return (
    <div className="barra-salvar" role="region" aria-label={t.naoSalvas}>
      <span>{t.naoSalvas}</span>
      <button className="btn" onClick={onDescartar} disabled={salvando}>{t.descartar}</button>
      <button className="btn pri" onClick={onSalvar} disabled={salvando}>
        {salvando ? t.salvando : t.salvar}
      </button>
    </div>
  );
}

export function Ponto({ plataforma }: { plataforma: string }) {
  return <span className={`ponto p-${plataforma}`} aria-hidden />;
}

export function Card({ titulo, sub, children, acao, id, nivel = 2 }: {
  titulo: string;
  sub?: ReactNode;
  children: ReactNode;
  acao?: ReactNode;
  id?: string;
  nivel?: 2 | 3;
}) {
  const H = nivel === 2 ? "h2" : "h3";
  const idTitulo = useId();
  return (
    <section className="card" id={id} aria-labelledby={idTitulo}>
      <div className="card-topo">
        <div>
          <H id={idTitulo}>{titulo}</H>
          {sub && <p className="sub">{sub}</p>}
        </div>
        {acao}
      </div>
      {children}
    </section>
  );
}

/**
 * Rótulo + campo + dica/erro, já ligados pra leitores de tela
 * (htmlFor, aria-describedby e aria-invalid).
 */
export function Campo({ rotulo, erro, dica, children, opcional, extra }: {
  rotulo: string;
  erro?: string | null;
  dica?: ReactNode;
  children: ReactElement<Record<string, unknown>>;
  opcional?: boolean;
  /** Botões ao lado do campo (ex: "Remover"). */
  extra?: ReactNode;
}) {
  const { t } = useIdioma();
  const id = useId();
  const idAjuda = `${id}-ajuda`;
  const temAjuda = !!(erro || dica);
  const filho = isValidElement(children)
    ? cloneElement(children, {
        id,
        "aria-invalid": erro ? true : undefined,
        "aria-describedby": temAjuda ? idAjuda : undefined,
      })
    : children;
  return (
    <div className={`campo ${erro ? "com-erro" : ""}`}>
      <label className="rotulo" htmlFor={id}>
        {rotulo}
        {opcional && <span className="opcional"> {t.opcional}</span>}
      </label>
      {extra ? <div className="campo-linha">{filho}{extra}</div> : filho}
      {erro ? (
        <span id={idAjuda} className="erro-campo">{erro}</span>
      ) : (
        dica && <span id={idAjuda} className="dica">{dica}</span>
      )}
    </div>
  );
}

/** Resultado de um teste de conexão, anunciado pra leitores de tela. */
export function Estado({ ok, children }: { ok: boolean | null; children: ReactNode }) {
  if (ok === null) return null;
  return (
    <p className={`estado ${ok ? "bom" : "ruim"}`} role="status">
      <span aria-hidden>{ok ? "✓" : "!"}</span> {children}
    </p>
  );
}

export function Resultados({ titulo, jogo, itens }: {
  titulo: string;
  jogo?: { ok: boolean; erro: string; ja_aberto?: boolean };
  itens: Resultado[];
}) {
  const { t } = useIdioma();
  const falhas = itens.filter((r) => !r.ok).length + (jogo && !jogo.ok ? 1 : 0);
  return (
    <Card
      titulo={titulo}
      acao={
        <span className={`selo ${falhas ? "ruim" : "bom"}`}>
          {falhas ? t.comProblema(falhas) : t.tudoCerto}
        </span>
      }
    >
      <ul className="resultados" aria-label={titulo}>
        {jogo && (
          <li>
            <span className="res-plat">{t.jogo}</span>
            <span>{jogo.ok ? (jogo.ja_aberto ? t.jaEstavaAberto : t.aberto) : jogo.erro}</span>
            <span className={jogo.ok ? "ok" : "falha"}>{jogo.ok ? t.abriu : t.falhou}</span>
          </li>
        )}
        {itens.length === 0 && (
          <li className="fraco">{t.ninguemChamado}</li>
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
            <span className={r.ok ? "ok" : "falha"}>{r.ok ? t.enviado : t.falhou}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
