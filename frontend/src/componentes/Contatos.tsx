import { useEffect, useMemo, useState } from "react";
import { api, contatoVazio, PLATAFORMAS, type Contato, type Dados } from "../api";
import type { Avisar } from "../App";
import { useIdioma } from "../i18n";
import { contatoValido, erroDoCampo } from "../validar";
import { BarraSalvar, Campo, Card, Ponto } from "./ui";

interface Props {
  dados: Dados;
  onDados: (d: Dados) => void;
  avisar: Avisar;
  onSujo: (s: boolean) => void;
}

export function Contatos({ dados, onDados, avisar, onSujo }: Props) {
  const { t } = useIdioma();
  const cfg = dados.config;
  const [lista, setLista] = useState<Contato[]>(cfg.contatos);
  const [aberto, setAberto] = useState<number | null>(cfg.contatos.length ? null : -1);
  const [busca, setBusca] = useState("");
  const [salvando, setSalvando] = useState(false);

  const sujo = useMemo(() => JSON.stringify(lista) !== JSON.stringify(cfg.contatos), [lista, cfg.contatos]);
  useEffect(() => onSujo(sujo), [sujo, onSujo]);

  const mudar = (i: number, parcial: Partial<Contato>) =>
    setLista((l) => l.map((c, j) => (j === i ? { ...c, ...parcial } : c)));

  const adicionar = () => {
    setBusca("");
    setLista((l) => [...l, contatoVazio()]);
    setAberto(lista.length);
  };

  const remover = (i: number) => {
    const nome = lista[i].nome || t.esteContato;
    if (!window.confirm(t.confirmarRemover(nome))) return;
    setLista((l) => l.filter((_, j) => j !== i));
    setAberto(null);
  };

  const marcarTodos = (ativo: boolean) => setLista((l) => l.map((c) => ({ ...c, ativo })));

  const salvar = async () => {
    const invalido = lista.findIndex((c) => !contatoValido(c));
    if (invalido >= 0) {
      setBusca("");
      setAberto(invalido);
      avisar(t.arrumeContato(lista[invalido].nome || t.semNome), true);
      return;
    }
    setSalvando(true);
    try {
      const novo = await api.salvar({ ...cfg, contatos: lista });
      onDados(novo);
      setLista(novo.config.contatos);
      avisar(t.contatosSalvos);
    } catch (e) {
      avisar((e as Error).message, true);
    } finally {
      setSalvando(false);
    }
  };

  const ativos = lista.filter((c) => c.ativo).length;
  const termo = busca.trim().toLowerCase();
  const visiveis = lista
    .map((c, i) => ({ c, i }))
    .filter(({ c }) => !termo || c.nome.toLowerCase().includes(termo));

  return (
    <>
      <Card
        titulo={t.praQuem}
        sub={lista.length ? t.quantosChamados(ativos, lista.length) : t.contatosVazioSub}
        acao={<button className="btn pri" onClick={adicionar}>{t.adicionarContato}</button>}
      >
        {lista.length > 5 && (
          <div className="ferramentas">
            <Campo rotulo={t.procurarContato}>
              <input type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder={t.procurarPlaceholder} />
            </Campo>
            <div className="ferramentas-botoes">
              <button className="btn" onClick={() => marcarTodos(true)}>{t.marcarTodos}</button>
              <button className="btn" onClick={() => marcarTodos(false)}>{t.desmarcarTodos}</button>
            </div>
          </div>
        )}

        {lista.length === 0 && <div className="vazio">{t.nenhumContato}</div>}
        {lista.length > 0 && visiveis.length === 0 && <div className="vazio">{t.ninguemComNome}</div>}

        <ul className="contatos" aria-label={t.listaContatos}>
          {visiveis.map(({ c, i }) => {
            const expandido = aberto === i;
            const temErro = !contatoValido(c);
            const nome = c.nome || t.semNome;
            const plats = PLATAFORMAS.filter((p) => String(c[p.campo]).trim());
            return (
              <li key={i} className={`contato ${c.ativo ? "" : "inativo"} ${temErro ? "com-erro" : ""}`}>
                <div className="contato-linha">
                  <input
                    type="checkbox"
                    checked={c.ativo}
                    onChange={(e) => mudar(i, { ativo: e.target.checked })}
                    aria-label={t.chamarPessoa(nome)}
                  />
                  <button
                    className="contato-nome"
                    onClick={() => setAberto(expandido ? null : i)}
                    aria-expanded={expandido}
                    aria-controls={`form-contato-${i}`}
                  >
                    <b>{nome}</b>
                    {!c.ativo && <span className="etiqueta">{t.naoVaiSerChamado}</span>}
                    {temErro && <span className="etiqueta ruim">{t.temErro}</span>}
                    <span className="contato-plats">
                      {plats.map((p) => (
                        <span key={p.id} className="etiqueta">
                          <Ponto plataforma={p.id} />
                          {p.nome}
                        </span>
                      ))}
                      {plats.length === 0 && <span className="fraco pequeno">{t.nenhumaPlataforma}</span>}
                    </span>
                  </button>
                  <button
                    className="btn fantasma"
                    onClick={() => setAberto(expandido ? null : i)}
                    aria-label={t.editarPessoa(expandido ? t.fechar : t.editar, nome)}
                  >
                    {expandido ? t.fechar : t.editar}
                  </button>
                </div>

                {expandido && (
                  <div className="contato-form" id={`form-contato-${i}`}>
                    <Campo rotulo={t.nome}>
                      <input
                        value={c.nome}
                        maxLength={60}
                        autoFocus
                        autoComplete="off"
                        onChange={(e) => mudar(i, { nome: e.target.value })}
                      />
                    </Campo>
                    {PLATAFORMAS.map((p) => {
                      const valor = String(c[p.campo]);
                      const codigoErro = erroDoCampo(p.campo, valor);
                      return (
                        <Campo
                          key={p.id}
                          rotulo={`${p.nome}${cfg.plataformas[p.id] ? "" : t.desligadoAgora}`}
                          erro={codigoErro && t.erroCampo[codigoErro]}
                          dica={t.dicas[p.campo] || undefined}
                          opcional
                        >
                          <input
                            value={valor}
                            placeholder={t.exemplos[p.campo]}
                            autoComplete="off"
                            inputMode={p.id === "whatsapp" || p.id === "discord" ? "numeric" : p.id === "email" ? "email" : "url"}
                            onChange={(e) => mudar(i, { [p.campo]: e.target.value })}
                          />
                        </Campo>
                      );
                    })}
                    <div className="contato-acoes">
                      <button className="btn perigo" onClick={() => remover(i)}>{t.removerPessoa(nome)}</button>
                      <button className="btn" onClick={() => setAberto(null)}>{t.pronto}</button>
                    </div>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </Card>

      <BarraSalvar
        visivel={sujo}
        salvando={salvando}
        onSalvar={salvar}
        onDescartar={() => setLista(cfg.contatos)}
      />
    </>
  );
}
