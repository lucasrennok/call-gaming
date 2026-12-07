import { useId, useState } from "react";
import { api, PLATAFORMAS, type Dados, type Plataforma, type RespostaJogar } from "../api";
import type { Avisar, IrPara } from "../App";
import { nomeDoJogo, prontidao } from "../validar";
import { Card, Ponto, Resultados } from "./ui";

interface Props {
  dados: Dados;
  onDados: (d: Dados) => void;
  avisar: Avisar;
  irPara: IrPara;
}

export function Jogar({ dados, onDados, avisar, irPara }: Props) {
  const cfg = dados.config;
  const [ocupado, setOcupado] = useState<"chamar" | "so" | null>(null);
  const [resposta, setResposta] = useState<RespostaJogar | null>(null);
  const idTrocar = useId();
  const nome = nomeDoJogo(cfg.jogo, cfg.jogo_nome);

  const quantos = (p: Plataforma) => {
    const campo = PLATAFORMAS.find((x) => x.id === p)!.campo;
    return cfg.contatos.filter((c) => c.ativo && String(c[campo]).trim()).length;
  };
  const ligadasProntas = PLATAFORMAS.filter((p) => cfg.plataformas[p.id] && prontidao(dados, p.id).pronto);
  const total = ligadasProntas.reduce((s, p) => s + quantos(p.id), 0);

  const passos = [
    { feito: !!cfg.jogo, texto: "Escolha o jogo", acao: () => irPara("config", "secao-jogo") },
    { feito: cfg.contatos.length > 0, texto: "Adicione quem você quer chamar", acao: () => irPara("contatos") },
    { feito: ligadasProntas.length > 0, texto: "Configure pelo menos uma plataforma", acao: () => irPara("config", "secao-discord") },
  ];
  const faltam = passos.filter((p) => !p.feito).length;

  const salvar = async (parcial: Partial<Dados["config"]>, ok?: string) => {
    try {
      onDados(await api.salvar({ ...cfg, ...parcial }));
      if (ok) avisar(ok);
    } catch (e) {
      avisar((e as Error).message, true);
    }
  };

  const trocarJogo = (caminho: string) => {
    const j = cfg.jogos_recentes.find((x) => x.caminho === caminho);
    if (!j) return;
    salvar({ jogo: j.caminho, jogo_args: j.args, jogo_nome: j.nome }, `Jogo trocado para ${nomeDoJogo(j.caminho, j.nome)}`);
  };

  const jogar = async (chamar: boolean) => {
    setOcupado(chamar ? "chamar" : "so");
    setResposta(null);
    try {
      const r = await api.jogar(chamar);
      setResposta(r);
      const falhas = r.resultados.filter((x) => !x.ok).length + (r.jogo.ok ? 0 : 1);
      avisar(
        falhas ? `${falhas} coisa(s) deram errado, veja o resultado abaixo` : chamar ? "Galera chamada. Bom jogo!" : "Bom jogo!",
        falhas > 0,
      );
    } catch (e) {
      avisar((e as Error).message, true);
    } finally {
      setOcupado(null);
    }
  };

  return (
    <>
      <section className="hero" aria-labelledby="titulo-jogo">
        <p className="hero-rotulo">Hoje vai de</p>
        <h1 id="titulo-jogo">{nome || "Nenhum jogo escolhido"}</h1>

        {cfg.jogos_recentes.length > 1 && (
          <div className="trocar-jogo">
            <label htmlFor={idTrocar}>Trocar jogo</label>
            <select id={idTrocar} value={cfg.jogo} onChange={(e) => trocarJogo(e.target.value)} disabled={!!ocupado}>
              {cfg.jogos_recentes.map((j) => (
                <option key={j.caminho} value={j.caminho}>{nomeDoJogo(j.caminho, j.nome)}</option>
              ))}
            </select>
          </div>
        )}
        {!cfg.jogo && (
          <button className="link" onClick={() => irPara("config", "secao-jogo")}>Escolher o jogo →</button>
        )}

        <div className="hero-botoes">
          <button className="btn grande pri" disabled={!!ocupado} onClick={() => jogar(true)} aria-describedby="resumo-envio">
            {ocupado === "chamar" ? "Chamando… (pode levar 1 min)" : "Chamar a galera e jogar"}
          </button>
          <button className="btn grande" disabled={!!ocupado} onClick={() => jogar(false)}>
            {ocupado === "so" ? "Abrindo…" : "Só abrir o jogo"}
          </button>
        </div>
        <p id="resumo-envio" className="fraco pequeno">
          {total
            ? `Vai mandar ${total} mensage${total === 1 ? "m" : "ns"}.`
            : "Ninguém vai ser chamado ainda."}{" "}
          <button className="link" onClick={() => irPara("contatos")}>Ver contatos</button>
        </p>
      </section>

      {faltam > 0 && (
        <Card titulo="Primeiros passos" sub={`Falta${faltam === 1 ? "" : "m"} ${faltam} de ${passos.length} pra tudo funcionar.`}>
          <ol className="passos-inicio">
            {passos.map((p, i) => (
              <li key={i} className={p.feito ? "feito" : ""}>
                <span className="marcador" aria-hidden>{p.feito ? "✓" : i + 1}</span>
                <span className="passo-texto">
                  {p.texto}
                  {p.feito && <span className="sr-only"> (feito)</span>}
                </span>
                {!p.feito && <button className="btn" onClick={p.acao}>Fazer agora</button>}
              </li>
            ))}
          </ol>
        </Card>
      )}

      <Card titulo="Onde chamar" sub="Ligue ou desligue cada plataforma. Salva na hora.">
        <div className="plats">
          {PLATAFORMAS.map((p) => {
            const on = cfg.plataformas[p.id];
            const n = quantos(p.id);
            const st = prontidao(dados, p.id);
            const idDesc = `desc-${p.id}`;
            return (
              <div key={p.id} className={`plat p-${p.id} ${on ? "on" : ""}`}>
                <button
                  className="plat-chave"
                  role="switch"
                  aria-checked={on}
                  aria-describedby={idDesc}
                  onClick={() => salvar({ plataformas: { ...cfg.plataformas, [p.id]: !on } },
                    `${p.nome} ${on ? "desligado" : "ligado"}`)}
                >
                  <span className="plat-nome">
                    <Ponto plataforma={p.id} />
                    {p.nome}
                  </span>
                  <span className="chave-texto">{on ? "Ligado" : "Desligado"}</span>
                  <span className="chave" aria-hidden />
                </button>
                <p id={idDesc} className="plat-info">
                  {n} contato{n === 1 ? "" : "s"} · {p.como}
                </p>
                {on && !st.pronto && (
                  <button className="plat-aviso" onClick={() => irPara(st.onde!, st.onde === "config" ? `secao-${p.id === "instagram" ? "whatsapp" : p.id}` : undefined)}>
                    <span aria-hidden>!</span> {st.falta} → resolver
                  </button>
                )}
                {on && st.pronto && <p className="plat-ok"><span aria-hidden>✓</span> Pronto</p>}
              </div>
            );
          })}
        </div>
      </Card>

      {resposta && <Resultados titulo="Último envio" jogo={resposta.jogo} itens={resposta.resultados} />}
    </>
  );
}
