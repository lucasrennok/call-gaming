import { useEffect, useState, type ReactNode } from "react";
import { api, type Config, type Dados, type NovosSegredos, type Resultado } from "../api";
import type { Avisar } from "../App";
import { BarraSalvar, Campo, Card, Ponto, Resultados } from "./ui";

interface Props {
  dados: Dados;
  onDados: (d: Dados) => void;
  avisar: Avisar;
  onSujo: (s: boolean) => void;
}

/** Campo de senha/token: nunca mostra o valor salvo, só se existe. */
function CampoSegredo({ rotulo, salvo, valor, onValor, dica }: {
  rotulo: string;
  salvo: boolean;
  valor: string | undefined;
  onValor: (v: string | undefined) => void;
  dica: ReactNode;
}) {
  const vaiApagar = valor === "";
  return (
    <Campo rotulo={rotulo} dica={dica}>
      <div className="segredo">
        <input
          type="password"
          autoComplete="off"
          value={valor ?? ""}
          placeholder={vaiApagar ? "será removido ao salvar" : salvo ? "•••••••• salvo" : "não configurado"}
          onChange={(e) => onValor(e.target.value || undefined)}
        />
        {salvo && !vaiApagar && (
          <button type="button" className="btn fantasma" onClick={() => onValor("")}>Remover</button>
        )}
        {vaiApagar && (
          <button type="button" className="btn fantasma" onClick={() => onValor(undefined)}>Desfazer</button>
        )}
      </div>
    </Campo>
  );
}

export function Configuracoes({ dados, onDados, avisar, onSujo }: Props) {
  const [cfg, setCfg] = useState<Config>(dados.config);
  const [mensagens, setMensagens] = useState(dados.config.mensagens.join("\n"));
  const [seg, setSeg] = useState<NovosSegredos>({});
  const [salvando, setSalvando] = useState(false);
  const [testando, setTestando] = useState(false);
  const [teste, setTeste] = useState<Resultado[] | null>(null);

  const listaMensagens = mensagens.split("\n").map((m) => m.trim()).filter(Boolean);
  const sujo =
    JSON.stringify({ ...cfg, mensagens: listaMensagens }) !== JSON.stringify(dados.config) ||
    seg.discord_bot_token !== undefined ||
    seg.smtp_senha !== undefined;
  useEffect(() => onSujo(sujo), [sujo, onSujo]);

  const mudar = (parcial: Partial<Config>) => setCfg((c) => ({ ...c, ...parcial }));
  const mudarEmail = (parcial: Partial<Config["email"]>) =>
    setCfg((c) => ({ ...c, email: { ...c.email, ...parcial } }));

  const descartar = () => {
    setCfg(dados.config);
    setMensagens(dados.config.mensagens.join("\n"));
    setSeg({});
  };

  const salvar = async (): Promise<boolean> => {
    setSalvando(true);
    try {
      let novo = await api.salvar({ ...cfg, mensagens: listaMensagens });
      if (seg.discord_bot_token !== undefined || seg.smtp_senha !== undefined) {
        novo = await api.salvarSegredos(seg);
      }
      onDados(novo);
      setCfg(novo.config);
      setMensagens(novo.config.mensagens.join("\n"));
      setSeg({});
      avisar("Configurações salvas ✓");
      return true;
    } catch (e) {
      avisar((e as Error).message, true);
      return false;
    } finally {
      setSalvando(false);
    }
  };

  const testar = async () => {
    if (sujo && !(await salvar())) return;
    setTestando(true);
    setTeste(null);
    try {
      const { resultados } = await api.enviar();
      setTeste(resultados);
    } catch (e) {
      avisar((e as Error).message, true);
    } finally {
      setTestando(false);
    }
  };

  const login = async () => {
    try {
      await api.login();
      avisar("Abriu o navegador: faça login e feche a janela quando terminar");
    } catch (e) {
      avisar((e as Error).message, true);
    }
  };

  return (
    <>
      <Card titulo="Jogo" sub="O que abre quando você clica em jogar.">
        <div className="grade">
          <Campo rotulo="Caminho do jogo" dica="Um .exe, um atalho, a pasta do Riot Client ou um link steam://">
            <input
              value={cfg.jogo}
              placeholder="C:\Riot Games\Riot Client"
              onChange={(e) => mudar({ jogo: e.target.value })}
            />
          </Campo>
          <Campo rotulo="Argumentos (opcional)" dica="ex: --launch-product=valorant --launch-patchline=live">
            <input value={cfg.jogo_args} onChange={(e) => mudar({ jogo_args: e.target.value })} />
          </Campo>
        </div>
      </Card>

      <Card titulo="Mensagens" sub="Uma por linha. Cada envio sorteia uma.">
        <textarea rows={5} value={mensagens} onChange={(e) => setMensagens(e.target.value)} />
      </Card>

      <Card titulo="Discord" sub={<><Ponto plataforma="discord" /> As DMs saem por um bot seu, sem risco de ban.</>}>
        <CampoSegredo
          rotulo="Token do bot"
          salvo={dados.segredos.discord_bot_token}
          valor={seg.discord_bot_token}
          onValor={(v) => setSeg((s) => ({ ...s, discord_bot_token: v }))}
          dica={
            <>
              Crie em{" "}
              <a href="https://discord.com/developers/applications" target="_blank" rel="noreferrer">
                Developer Portal
              </a>{" "}
              → Bot → Reset Token. Coloque o bot num servidor onde seus amigos estão.
            </>
          }
        />
      </Card>

      <Card titulo="Email" sub={<><Ponto plataforma="email" /> Sai da sua conta de email.</>}>
        <div className="grade">
          <Campo rotulo="Seu email">
            <input type="email" value={cfg.email.usuario} onChange={(e) => mudarEmail({ usuario: e.target.value })} />
          </Campo>
          <CampoSegredo
            rotulo="Senha de app"
            salvo={dados.segredos.smtp_senha}
            valor={seg.smtp_senha}
            onValor={(v) => setSeg((s) => ({ ...s, smtp_senha: v }))}
            dica={
              <>
                No Gmail a senha normal não funciona: gere uma{" "}
                <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer">
                  senha de app
                </a>
                .
              </>
            }
          />
          <Campo rotulo="Seu nome (aparece pra quem recebe)">
            <input value={cfg.email.remetente_nome} maxLength={60}
              onChange={(e) => mudarEmail({ remetente_nome: e.target.value })} />
          </Campo>
          <Campo rotulo="Assunto">
            <input value={cfg.email.assunto} maxLength={120}
              onChange={(e) => mudarEmail({ assunto: e.target.value })} />
          </Campo>
        </div>
        <details className="avancado">
          <summary>Outro provedor (Outlook, Yahoo…)</summary>
          <div className="grade">
            <Campo rotulo="Servidor SMTP" dica="Gmail: smtp.gmail.com · Outlook: smtp-mail.outlook.com">
              <input value={cfg.email.smtp_host} onChange={(e) => mudarEmail({ smtp_host: e.target.value })} />
            </Campo>
            <Campo rotulo="Porta" dica="587 (STARTTLS) ou 465 (SSL)">
              <input
                inputMode="numeric"
                value={cfg.email.smtp_port}
                onChange={(e) => mudarEmail({ smtp_port: Number(e.target.value.replace(/\D/g, "")) || 0 })}
              />
            </Campo>
          </div>
        </details>
      </Card>

      <Card
        titulo="WhatsApp e Instagram"
        sub="Vão por um navegador invisível que usa a sua sessão. Faça login uma vez."
      >
        <ol className="passos">
          <li>Clique em <b>Fazer login</b>: abre uma janela do navegador.</li>
          <li>Leia o QR Code do WhatsApp{cfg.plataformas.instagram ? " e entre no Instagram" : ""}.</li>
          <li>Feche a janela. Pronto, a sessão fica salva.</li>
        </ol>
        <div className="linha">
          <button className="btn" onClick={login}>Fazer login</button>
          <label className="check">
            <input
              type="checkbox"
              checked={cfg.mostrar_navegador}
              onChange={(e) => mudar({ mostrar_navegador: e.target.checked })}
            />
            Mostrar o navegador durante o envio (pra testar)
          </label>
        </div>
      </Card>

      <Card titulo="Testar" sub="Manda agora, de verdade, pra todo mundo marcado. Não abre o jogo.">
        <button className="btn pri" onClick={testar} disabled={testando}>
          {testando ? "Enviando… (pode levar 1 min)" : "Enviar mensagem de teste"}
        </button>
      </Card>
      {teste && <Resultados titulo="Resultado do teste" itens={teste} />}

      <details className="card avancado">
        <summary>Avançado</summary>
        <div className="grade">
          <Campo rotulo="Pasta do perfil do navegador" dica="Vazio = padrão">
            <input value={cfg.perfil_dir} onChange={(e) => mudar({ perfil_dir: e.target.value })} />
          </Campo>
          <Campo rotulo="User agent" dica="Vazio = padrão">
            <input value={cfg.user_agent} onChange={(e) => mudar({ user_agent: e.target.value })} />
          </Campo>
        </div>
        <p className="fraco pequeno">
          Seus dados ficam em <code>{dados.info.pasta}</code> (senhas no <code>.env</code>). Versão {dados.info.versao}.
        </p>
      </details>

      <BarraSalvar visivel={sujo} salvando={salvando} onSalvar={salvar} onDescartar={descartar} />
    </>
  );
}
