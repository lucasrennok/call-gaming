import { useId, useState } from "react";
import { api, type Dados } from "../api";
import type { Avisar } from "../App";
import { useIdioma } from "../i18n";
import { Campo, Card } from "./ui";

interface Props {
  dados: Dados;
  avisar: Avisar;
  /** Depois de apagar: recarrega o painel com os dados zerados. */
  onApagado: (novos: Dados) => void;
  /** Depois de desinstalar: o app fecha e mostra a mensagem final. */
  onEncerrado: (mensagem: string) => void;
}

/** Botão que, antes de agir, pede pra digitar uma palavra (evita clique sem querer). */
function ConfirmarDigitando({ palavra, rotuloAbrir, rotuloConfirmar, rotuloOcupado, acao, desativado }: {
  palavra: string;
  rotuloAbrir: string;
  rotuloConfirmar: string;
  rotuloOcupado: string;
  acao: () => Promise<void>;
  desativado?: boolean;
}) {
  const { t } = useIdioma();
  const [aberto, setAberto] = useState(false);
  const [texto, setTexto] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const confere = texto.trim().toUpperCase() === palavra;

  if (!aberto) {
    return (
      <button className="btn perigo-forte" disabled={desativado} onClick={() => setAberto(true)}>
        {rotuloAbrir}
      </button>
    );
  }
  return (
    <div className="confirmar">
      <Campo rotulo={t.digitePalavra(palavra)}>
        <input
          value={texto}
          autoFocus
          autoComplete="off"
          spellCheck={false}
          onChange={(e) => setTexto(e.target.value)}
          onKeyDown={(e) => e.key === "Escape" && setAberto(false)}
        />
      </Campo>
      <div className="confirmar-botoes">
        <button className="btn" disabled={ocupado} onClick={() => { setAberto(false); setTexto(""); }}>
          {t.cancelar}
        </button>
        <button
          className="btn perigo-forte"
          disabled={!confere || ocupado}
          onClick={async () => {
            setOcupado(true);
            try {
              await acao();
            } finally {
              setOcupado(false);
              setAberto(false);
              setTexto("");
            }
          }}
        >
          {ocupado ? rotuloOcupado : rotuloConfirmar}
        </button>
      </div>
    </div>
  );
}

export function SeusDados({ dados, avisar, onApagado, onEncerrado }: Props) {
  const { t, idioma } = useIdioma();
  const [completa, setCompleta] = useState(false);
  const nomeGrupo = useId();

  const copiar = async () => {
    try {
      await navigator.clipboard.writeText(dados.info.pasta);
      avisar(t.caminhoCopiado);
    } catch {
      /* sem permissão de área de transferência: o caminho continua na tela */
    }
  };

  const apagar = async () => {
    try {
      let novos: Dados = await api.apagarDados();
      // mantém o idioma da tela (o resto volta ao padrão)
      novos = await api.salvar({ ...novos.config, idioma }).catch(() => novos);
      onApagado(novos);
      avisar(t.dadosApagados);
    } catch (e) {
      avisar((e as Error).message, true);
    }
  };

  const desinstalar = async () => {
    try {
      await api.desinstalar(completa);
      onEncerrado(t.desinstalado(completa));
    } catch (e) {
      avisar((e as Error).message, true);
    }
  };

  return (
    <>
      <Card id="secao-dados" titulo={t.seusDados} sub={t.seusDadosSub}>
        <div className="linha-caminho">
          <span className="rotulo">{t.ondeFicam}</span>
          <code className="caminho-dados">{dados.info.pasta}</code>
          <button className="btn fantasma" onClick={copiar}>{t.copiarCaminho}</button>
        </div>
        <ul className="lista-dados">
          {t.oQueFica.map((item, i) => <li key={i}>{item}</li>)}
        </ul>

        <div className="zona-perigo">
          <h3>{t.apagarTitulo}</h3>
          <p className="fraco pequeno">{t.apagarDescricao}</p>
          <ConfirmarDigitando
            palavra={t.palavraApagar}
            rotuloAbrir={t.apagarBotao}
            rotuloConfirmar={t.apagarTudo}
            rotuloOcupado={t.apagando}
            acao={apagar}
          />
        </div>
      </Card>

      <Card id="secao-desinstalar" titulo={t.desinstalarTitulo} sub={t.desinstalarSub}>
        {dados.info.executavel ? (
          <div className="zona-perigo">
            <fieldset className="opcoes">
              <legend className="sr-only">{t.desinstalarTitulo}</legend>
              {[false, true].map((tudo) => (
                <label key={String(tudo)} className={`opcao ${completa === tudo ? "marcada" : ""}`}>
                  <input
                    type="radio"
                    name={nomeGrupo}
                    checked={completa === tudo}
                    onChange={() => setCompleta(tudo)}
                  />
                  <span>
                    <b>{tudo ? t.appEDados : t.soOApp}</b>
                    <span className="fraco pequeno">{tudo ? t.appEDadosDica : t.soOAppDica}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            {dados.info.caminho_exe && <p className="fraco pequeno"><code>{dados.info.caminho_exe}</code></p>}
            <ConfirmarDigitando
              palavra={t.palavraDesinstalar}
              rotuloAbrir={t.desinstalarBotao}
              rotuloConfirmar={t.desinstalarAgora}
              rotuloOcupado={t.desinstalando}
              acao={desinstalar}
            />
          </div>
        ) : (
          <p className="fraco pequeno">{t.desinstalarCodigo}</p>
        )}
      </Card>
    </>
  );
}
