import { useState } from "react";
import { api, PLATAFORMAS, type Dados, type Plataforma, type RespostaJogar } from "../api";
import type { Aba, Avisar } from "../App";
import { nomeDoJogo } from "../validar";
import { Card, Ponto, Resultados } from "./ui";

interface Props {
  dados: Dados;
  onDados: (d: Dados) => void;
  avisar: Avisar;
  irPara: (a: Aba) => void;
}

export function Jogar({ dados, onDados, avisar, irPara }: Props) {
  const cfg = dados.config;
  const [ocupado, setOcupado] = useState<"chamar" | "so" | null>(null);
  const [resposta, setResposta] = useState<RespostaJogar | null>(null);
  const nome = nomeDoJogo(cfg.jogo);

  const quantos = (p: Plataforma) => {
    const campo = PLATAFORMAS.find((x) => x.id === p)!.campo;
    return cfg.contatos.filter((c) => c.ativo && String(c[campo]).trim()).length;
  };
  const totalChamados = PLATAFORMAS.filter((p) => cfg.plataformas[p.id]).reduce(
    (s, p) => s + quantos(p.id),
    0,
  );

  const alternar = async (p: Plataforma) => {
    try {
      onDados(await api.salvar({ ...cfg, plataformas: { ...cfg.plataformas, [p]: !cfg.plataformas[p] } }));
    } catch (e) {
      avisar((e as Error).message, true);
    }
  };

  const jogar = async (chamar: boolean) => {
    setOcupado(chamar ? "chamar" : "so");
    setResposta(null);
    try {
      const r = await api.jogar(chamar);
      setResposta(r);
      const falhas = r.resultados.filter((x) => !x.ok).length + (r.jogo.ok ? 0 : 1);
      avisar(falhas ? "Teve problema, veja abaixo" : chamar ? "Galera chamada, bom jogo!" : "Bom jogo!", falhas > 0);
    } catch (e) {
      avisar((e as Error).message, true);
    } finally {
      setOcupado(null);
    }
  };

  return (
    <>
      <section className="hero">
        <p className="hero-rotulo">Hoje vai de</p>
        <h1>{nome || "Nenhum jogo configurado"}</h1>
        {!nome && (
          <button className="link" onClick={() => irPara("config")}>Configurar o jogo →</button>
        )}
        <div className="hero-botoes">
          <button className="btn grande pri" disabled={!!ocupado} onClick={() => jogar(true)}>
            {ocupado === "chamar" ? "Chamando… (pode levar 1 min)" : "Chamar a galera e jogar"}
          </button>
          <button className="btn grande" disabled={!!ocupado} onClick={() => jogar(false)}>
            {ocupado === "so" ? "Abrindo…" : "Só abrir o jogo"}
          </button>
        </div>
        <p className="fraco pequeno">
          {totalChamados
            ? `Vai mandar ${totalChamados} mensage${totalChamados === 1 ? "m" : "ns"}.`
            : "Ninguém vai ser chamado ainda."}{" "}
          <button className="link" onClick={() => irPara("contatos")}>Editar contatos</button>
        </p>
      </section>

      <Card titulo="Onde chamar" sub="Toque pra ligar ou desligar. Salva na hora.">
        <div className="plats">
          {PLATAFORMAS.map((p) => {
            const on = cfg.plataformas[p.id];
            const n = quantos(p.id);
            return (
              <button
                key={p.id}
                className={`plat p-${p.id} ${on ? "on" : ""}`}
                aria-pressed={on}
                onClick={() => alternar(p.id)}
              >
                <span className="plat-nome">
                  <Ponto plataforma={p.id} />
                  {p.nome}
                </span>
                <span className="chave" aria-hidden />
                <span className="plat-info">
                  {n} contato{n === 1 ? "" : "s"} · {p.como}
                </span>
              </button>
            );
          })}
        </div>
      </Card>

      {resposta && (
        <Resultados titulo="Último envio" jogo={resposta.jogo} itens={resposta.resultados} />
      )}
    </>
  );
}
