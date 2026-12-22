import { useEffect, useId, useState } from "react";
import {
  api, PLATAFORMAS, type AreaVerificacao, type Dados, type Plataforma, type RespostaJogar, type Verificacao,
} from "../api";
import type { Avisar, IrPara } from "../App";
import { useIdioma } from "../i18n";
import { chaveJogo, nomeDoJogo, prontidao } from "../validar";
import { Card, Ponto, Resultados } from "./ui";

interface Props {
  dados: Dados;
  onDados: (d: Dados) => void;
  avisar: Avisar;
  irPara: IrPara;
}

export function Jogar({ dados, onDados, avisar, irPara }: Props) {
  const { t } = useIdioma();
  const cfg = dados.config;
  const [ocupado, setOcupado] = useState<"chamar" | "so" | null>(null);
  const [resposta, setResposta] = useState<RespostaJogar | null>(null);
  const idTrocar = useId();
  const nome = nomeDoJogo(cfg.jogo, cfg.jogo_nome);
  const [verificacao, setVerificacao] = useState<Verificacao | null>(null);
  const [verificando, setVerificando] = useState(false);
  const sumidos = new Set(dados.info.jogos_sumidos);

  // verificação automática: o backend só testa os canais ligados e guarda o resultado
  // (roda de novo sozinho quando algo muda), então dá pra pedir sempre que os dados mudarem
  useEffect(() => {
    let vivo = true;
    api.verificacao().then((v) => vivo && setVerificacao(v)).catch(() => {});
    return () => {
      vivo = false;
    };
  }, [dados]);

  const verificarDeNovo = async () => {
    setVerificando(true);
    try {
      const v = await api.verificarAgora();
      setVerificacao(v);
      if (!v.problemas.length) avisar(t.tudoProntoAviso);
    } catch (e) {
      avisar((e as Error).message, true);
    } finally {
      setVerificando(false);
    }
  };

  const ondeResolver = (area: AreaVerificacao, codigo: string) => {
    if (codigo === "sem_contatos") return irPara("contatos");
    const secao = area === "jogo" ? "jogo" : area === "instagram" ? "whatsapp" : area;
    irPara("config", `secao-${secao}`);
  };

  const quantos = (p: Plataforma) => {
    const campo = PLATAFORMAS.find((x) => x.id === p)!.campo;
    return cfg.contatos.filter((c) => c.ativo && String(c[campo]).trim()).length;
  };
  const ligadasProntas = PLATAFORMAS.filter((p) => cfg.plataformas[p.id] && prontidao(dados, p.id).pronto);
  const total = ligadasProntas.reduce((s, p) => s + quantos(p.id), 0);

  const passos = [
    { feito: !!cfg.jogo, texto: t.passoJogo, acao: () => irPara("config", "secao-jogo") },
    { feito: cfg.contatos.length > 0, texto: t.passoContatos, acao: () => irPara("contatos") },
    { feito: ligadasProntas.length > 0, texto: t.passoPlataforma, acao: () => irPara("config", "secao-discord") },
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

  // recentes primeiro; depois os achados no PC que ainda não estão nos recentes
  const chavesRecentes = new Set(cfg.jogos_recentes.map(chaveJogo));
  const novosDoPc = cfg.jogos_detectados.filter((j) => !chavesRecentes.has(chaveJogo(j)));
  const opcoes = [...cfg.jogos_recentes, ...novosDoPc];
  const chaveAtual = chaveJogo({ caminho: cfg.jogo, args: cfg.jogo_args });
  const atualSumiu = !!cfg.jogo && sumidos.has(chaveAtual);

  const tirarJogoAtual = () =>
    salvar({
      jogo: "", jogo_args: "", jogo_nome: "",
      jogos_recentes: cfg.jogos_recentes.filter((j) => chaveJogo(j) !== chaveAtual),
    }, t.jogoRemovido(nome));

  const trocarJogo = (chave: string) => {
    const j = opcoes.find((x) => chaveJogo(x) === chave);
    if (!j) return;
    salvar({ jogo: j.caminho, jogo_args: j.args, jogo_nome: j.nome }, t.jogoTrocado(nomeDoJogo(j.caminho, j.nome)));
  };

  const jogar = async (chamar: boolean) => {
    setOcupado(chamar ? "chamar" : "so");
    setResposta(null);
    try {
      const r = await api.jogar(chamar);
      setResposta(r);
      const falhas = r.resultados.filter((x) => !x.ok).length + (r.jogo.ok ? 0 : 1);
      const ok = r.jogo.ja_aberto ? (chamar ? t.jaAbertoChamou : t.jaAberto) : chamar ? t.galeraChamada : t.bomJogo;
      avisar(falhas ? t.deuErrado(falhas) : ok, falhas > 0);
    } catch (e) {
      avisar((e as Error).message, true);
    } finally {
      setOcupado(null);
    }
  };

  return (
    <>
      <section className="hero" aria-labelledby="titulo-jogo">
        <p className="hero-rotulo">{t.hojeVaiDe}</p>
        <h1 id="titulo-jogo">{nome || t.nenhumJogo}</h1>

        {opcoes.length > (cfg.jogo ? 1 : 0) && (
          <div className="trocar-jogo">
            <label htmlFor={idTrocar}>{cfg.jogo ? t.trocarJogo : t.escolherDaLista}</label>
            <select id={idTrocar} value={cfg.jogo ? chaveAtual : ""} onChange={(e) => trocarJogo(e.target.value)} disabled={!!ocupado}>
              {!cfg.jogo && <option value="" disabled>{t.selecione}</option>}
              {cfg.jogos_recentes.length > 0 && (
                <optgroup label={t.usadosRecentemente}>
                  {cfg.jogos_recentes.map((j) => (
                    <option key={chaveJogo(j)} value={chaveJogo(j)}>
                      {nomeDoJogo(j.caminho, j.nome)}{sumidos.has(chaveJogo(j)) ? ` (${t.naoEstaNoPc})` : ""}
                    </option>
                  ))}
                </optgroup>
              )}
              {novosDoPc.length > 0 && (
                <optgroup label={t.encontradosNoPc}>
                  {novosDoPc.map((j) => (
                    <option key={chaveJogo(j)} value={chaveJogo(j)}>{j.nome}</option>
                  ))}
                </optgroup>
              )}
            </select>
          </div>
        )}
        {atualSumiu && (
          <p className="aviso-sumidos" role="status">
            <span>{t.jogoAtualSumiu}</span>
            <button className="btn" onClick={tirarJogoAtual} disabled={!!ocupado}>{t.tirarDaLista}</button>
          </p>
        )}
        {!cfg.jogo && opcoes.length === 0 && (
          <button className="link" onClick={() => irPara("config", "secao-jogo")}>{t.escolherJogo}</button>
        )}

        <div className="hero-botoes">
          <button className="btn grande pri" disabled={!!ocupado} onClick={() => jogar(true)} aria-describedby="resumo-envio">
            {ocupado === "chamar" ? t.chamando : t.chamarEJogar}
          </button>
          <button className="btn grande" disabled={!!ocupado} onClick={() => jogar(false)}>
            {ocupado === "so" ? t.abrindo : t.soAbrir}
          </button>
        </div>
        <p id="resumo-envio" className="fraco pequeno">
          {t.vaiMandar(total)}{" "}
          <button className="link" onClick={() => irPara("contatos")}>{t.verContatos}</button>
        </p>
      </section>

      {faltam > 0 && (
        <Card titulo={t.primeirosPassos} sub={t.faltamPassos(faltam, passos.length)}>
          <ol className="passos-inicio">
            {passos.map((p, i) => (
              <li key={i} className={p.feito ? "feito" : ""}>
                <span className="marcador" aria-hidden>{p.feito ? "✓" : i + 1}</span>
                <span className="passo-texto">
                  {p.texto}
                  {p.feito && <span className="sr-only"> {t.feito}</span>}
                </span>
                {!p.feito && <button className="btn" onClick={p.acao}>{t.fazerAgora}</button>}
              </li>
            ))}
          </ol>
        </Card>
      )}

      {faltam === 0 && verificacao && (
        <Card
          titulo={t.verificacaoTitulo}
          sub={verificacao.problemas.length ? t.verificacaoProblemas(verificacao.problemas.length) : t.verificacaoOk}
          acao={
            <button className="btn" onClick={verificarDeNovo} disabled={verificando}>
              {verificando ? t.verificando : t.verificarDeNovo}
            </button>
          }
        >
          {verificacao.problemas.length > 0 && (
            <ul className="problemas">
              {verificacao.problemas.map((p, i) => (
                <li key={i}>
                  <span className="res-plat">
                    {p.area !== "jogo" && <Ponto plataforma={p.area} />}
                    {p.area === "jogo" ? t.jogo : PLATAFORMAS.find((x) => x.id === p.area)?.nome}
                  </span>
                  <span>
                    {t.problema[p.codigo] ?? p.codigo}
                    {p.detalhe && <span className="fraco"> · {p.detalhe}</span>}
                  </span>
                  <button className="btn" onClick={() => ondeResolver(p.area, p.codigo)}>{t.resolver}</button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      <Card titulo={t.ondeChamar} sub={t.ondeChamarSub}>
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
                  onClick={() => salvar({ plataformas: { ...cfg.plataformas, [p.id]: !on } }, t.ligadoAviso(p.nome, !on))}
                >
                  <span className="plat-nome">
                    <Ponto plataforma={p.id} />
                    {p.nome}
                  </span>
                  <span className="chave-texto">{on ? t.ligado : t.desligado}</span>
                  <span className="chave" aria-hidden />
                </button>
                <p id={idDesc} className="plat-info">
                  {t.nContatos(n)} · {t.plataformas[p.id]}
                </p>
                {on && !st.pronto && (
                  <button className="plat-aviso" onClick={() => irPara(st.onde!, st.onde === "config" ? `secao-${p.id === "instagram" ? "whatsapp" : p.id}` : undefined)}>
                    <span aria-hidden>!</span> {t.falta[st.falta!]} → {t.resolver}
                  </button>
                )}
                {on && st.pronto && <p className="plat-ok"><span aria-hidden>✓</span> {t.plataformaPronta}</p>}
              </div>
            );
          })}
        </div>
      </Card>

      {resposta && <Resultados titulo={t.ultimoEnvio} jogo={resposta.jogo} itens={resposta.resultados} />}
    </>
  );
}
