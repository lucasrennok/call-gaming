import { useEffect, useMemo, useState } from "react";
import { api, contatoVazio, PLATAFORMAS, type Contato, type Dados } from "../api";
import type { Avisar } from "../App";
import { contatoValido, erroDoCampo } from "../validar";
import { BarraSalvar, Campo, Card, Ponto } from "./ui";

interface Props {
  dados: Dados;
  onDados: (d: Dados) => void;
  avisar: Avisar;
  onSujo: (s: boolean) => void;
}

const EXEMPLOS: Record<string, string> = {
  discord_id: "123456789012345678",
  whatsapp: "55 19 99999-9999",
  instagram_url: "instagram.com/direct/t/…",
  email: "amigo@email.com",
};

const DICAS: Record<string, string> = {
  discord_id: "Botão direito na pessoa → Copiar ID (precisa do Modo desenvolvedor).",
  whatsapp: "Com DDI e DDD.",
  instagram_url: "Abra a conversa no navegador e copie o link.",
  email: "",
};

export function Contatos({ dados, onDados, avisar, onSujo }: Props) {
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
    const nome = lista[i].nome || "este contato";
    if (!window.confirm(`Remover ${nome}? Isso só vale depois de salvar.`)) return;
    setLista((l) => l.filter((_, j) => j !== i));
    setAberto(null);
  };

  const marcarTodos = (ativo: boolean) => setLista((l) => l.map((c) => ({ ...c, ativo })));

  const salvar = async () => {
    const invalido = lista.findIndex((c) => !contatoValido(c));
    if (invalido >= 0) {
      setBusca("");
      setAberto(invalido);
      avisar(`Arrume o contato "${lista[invalido].nome || "sem nome"}" antes de salvar`, true);
      return;
    }
    setSalvando(true);
    try {
      const novo = await api.salvar({ ...cfg, contatos: lista });
      onDados(novo);
      setLista(novo.config.contatos);
      avisar("Contatos salvos");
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
        titulo="Pra quem"
        sub={
          lista.length
            ? `${ativos} de ${lista.length} vão ser chamados. Desmarque alguém pra pular sem apagar.`
            : "Adicione as pessoas e preencha só as plataformas que cada uma usa."
        }
        acao={<button className="btn pri" onClick={adicionar}>+ Adicionar contato</button>}
      >
        {lista.length > 5 && (
          <div className="ferramentas">
            <Campo rotulo="Procurar contato">
              <input type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Nome…" />
            </Campo>
            <div className="ferramentas-botoes">
              <button className="btn" onClick={() => marcarTodos(true)}>Marcar todos</button>
              <button className="btn" onClick={() => marcarTodos(false)}>Desmarcar todos</button>
            </div>
          </div>
        )}

        {lista.length === 0 && <div className="vazio">Nenhum contato ainda. Clique em “Adicionar contato”.</div>}
        {lista.length > 0 && visiveis.length === 0 && <div className="vazio">Ninguém com esse nome.</div>}

        <ul className="contatos" aria-label="Contatos">
          {visiveis.map(({ c, i }) => {
            const expandido = aberto === i;
            const temErro = !contatoValido(c);
            const nome = c.nome || "Sem nome";
            const plats = PLATAFORMAS.filter((p) => String(c[p.campo]).trim());
            return (
              <li key={i} className={`contato ${c.ativo ? "" : "inativo"} ${temErro ? "com-erro" : ""}`}>
                <div className="contato-linha">
                  <input
                    type="checkbox"
                    checked={c.ativo}
                    onChange={(e) => mudar(i, { ativo: e.target.checked })}
                    aria-label={`Chamar ${nome}`}
                  />
                  <button
                    className="contato-nome"
                    onClick={() => setAberto(expandido ? null : i)}
                    aria-expanded={expandido}
                    aria-controls={`form-contato-${i}`}
                  >
                    <b>{nome}</b>
                    {!c.ativo && <span className="etiqueta">não vai ser chamado</span>}
                    {temErro && <span className="etiqueta ruim">tem erro</span>}
                    <span className="contato-plats">
                      {plats.map((p) => (
                        <span key={p.id} className="etiqueta">
                          <Ponto plataforma={p.id} />
                          {p.nome}
                        </span>
                      ))}
                      {plats.length === 0 && <span className="fraco pequeno">nenhuma plataforma</span>}
                    </span>
                  </button>
                  <button
                    className="btn fantasma"
                    onClick={() => setAberto(expandido ? null : i)}
                    aria-label={`${expandido ? "Fechar" : "Editar"} ${nome}`}
                  >
                    {expandido ? "Fechar" : "Editar"}
                  </button>
                </div>

                {expandido && (
                  <div className="contato-form" id={`form-contato-${i}`}>
                    <Campo rotulo="Nome">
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
                      return (
                        <Campo
                          key={p.id}
                          rotulo={`${p.nome}${cfg.plataformas[p.id] ? "" : " (desligado agora)"}`}
                          erro={erroDoCampo(p.campo, valor)}
                          dica={DICAS[p.campo] || undefined}
                          opcional
                        >
                          <input
                            value={valor}
                            placeholder={EXEMPLOS[p.campo]}
                            autoComplete="off"
                            inputMode={p.id === "whatsapp" || p.id === "discord" ? "numeric" : p.id === "email" ? "email" : "url"}
                            onChange={(e) => mudar(i, { [p.campo]: e.target.value })}
                          />
                        </Campo>
                      );
                    })}
                    <div className="contato-acoes">
                      <button className="btn perigo" onClick={() => remover(i)}>Remover {nome}</button>
                      <button className="btn" onClick={() => setAberto(null)}>Pronto</button>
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
