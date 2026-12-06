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

const DICAS: Record<string, string> = {
  discord_id: "123456789012345678",
  whatsapp: "5519999999999",
  instagram_url: "instagram.com/direct/t/…",
  email: "amigo@email.com",
};

export function Contatos({ dados, onDados, avisar, onSujo }: Props) {
  const cfg = dados.config;
  const [lista, setLista] = useState<Contato[]>(cfg.contatos);
  const [aberto, setAberto] = useState<number | null>(cfg.contatos.length ? null : -1);
  const [salvando, setSalvando] = useState(false);

  const sujo = useMemo(() => JSON.stringify(lista) !== JSON.stringify(cfg.contatos), [lista, cfg.contatos]);
  useEffect(() => onSujo(sujo), [sujo, onSujo]);

  const mudar = (i: number, parcial: Partial<Contato>) =>
    setLista((l) => l.map((c, j) => (j === i ? { ...c, ...parcial } : c)));

  const adicionar = () => {
    setLista((l) => [...l, contatoVazio()]);
    setAberto(lista.length);
  };

  const remover = (i: number) => {
    const nome = lista[i].nome || "este contato";
    if (!window.confirm(`Remover ${nome}?`)) return;
    setLista((l) => l.filter((_, j) => j !== i));
    setAberto(null);
  };

  const salvar = async () => {
    const invalido = lista.findIndex((c) => !contatoValido(c));
    if (invalido >= 0) {
      setAberto(invalido);
      avisar("Arrume os campos em vermelho antes de salvar", true);
      return;
    }
    setSalvando(true);
    try {
      const novo = await api.salvar({ ...cfg, contatos: lista });
      onDados(novo);
      setLista(novo.config.contatos);
      avisar("Contatos salvos ✓");
    } catch (e) {
      avisar((e as Error).message, true);
    } finally {
      setSalvando(false);
    }
  };

  return (
    <>
      <Card
        titulo="Pra quem"
        sub="Preencha só as plataformas que cada pessoa usa. Desmarque pra pular alguém sem apagar."
        acao={<button className="btn pri" onClick={adicionar}>+ Adicionar</button>}
      >
        {lista.length === 0 && <div className="vazio">Nenhum contato ainda. Adicione o primeiro!</div>}
        <ul className="contatos">
          {lista.map((c, i) => {
            const expandido = aberto === i;
            const temErro = !contatoValido(c);
            return (
              <li key={i} className={`contato ${c.ativo ? "" : "inativo"} ${temErro ? "com-erro" : ""}`}>
                <div className="contato-linha">
                  <input
                    type="checkbox"
                    checked={c.ativo}
                    onChange={(e) => mudar(i, { ativo: e.target.checked })}
                    aria-label={`Chamar ${c.nome || "contato"}`}
                  />
                  <button className="contato-nome" onClick={() => setAberto(expandido ? null : i)}>
                    <b>{c.nome || "Sem nome"}</b>
                    <span className="contato-plats">
                      {PLATAFORMAS.filter((p) => String(c[p.campo]).trim()).map((p) => (
                        <span key={p.id} className="etiqueta">
                          <Ponto plataforma={p.id} />
                          {p.nome}
                        </span>
                      ))}
                      {PLATAFORMAS.every((p) => !String(c[p.campo]).trim()) && (
                        <span className="fraco pequeno">nenhuma plataforma</span>
                      )}
                    </span>
                  </button>
                  <button className="btn fantasma" onClick={() => setAberto(expandido ? null : i)}>
                    {expandido ? "Fechar" : "Editar"}
                  </button>
                </div>

                {expandido && (
                  <div className="contato-form">
                    <Campo rotulo="Nome">
                      <input
                        value={c.nome}
                        maxLength={60}
                        autoFocus
                        onChange={(e) => mudar(i, { nome: e.target.value })}
                      />
                    </Campo>
                    {PLATAFORMAS.map((p) => {
                      const valor = String(c[p.campo]);
                      return (
                        <Campo
                          key={p.id}
                          rotulo={`${p.nome}${cfg.plataformas[p.id] ? "" : " (desligado)"}`}
                          erro={erroDoCampo(p.campo, valor)}
                        >
                          <input
                            value={valor}
                            placeholder={DICAS[p.campo]}
                            onChange={(e) => mudar(i, { [p.campo]: e.target.value })}
                          />
                        </Campo>
                      );
                    })}
                    <div className="contato-acoes">
                      <button className="btn perigo" onClick={() => remover(i)}>Remover contato</button>
                    </div>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </Card>

      <Card titulo="Como achar cada coisa">
        <ul className="ajuda">
          <li><Ponto plataforma="discord" /><b>Discord:</b> Configurações → Avançado → Modo desenvolvedor. Depois botão direito na pessoa → Copiar ID.</li>
          <li><Ponto plataforma="whatsapp" /><b>WhatsApp:</b> número com DDI e DDD, ex: 55 19 99999-9999.</li>
          <li><Ponto plataforma="instagram" /><b>Instagram:</b> abra a conversa no navegador e copie o link (instagram.com/direct/t/…).</li>
          <li><Ponto plataforma="email" /><b>Email:</b> o email da pessoa.</li>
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
