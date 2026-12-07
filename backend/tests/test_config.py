import json

import pytest
from pydantic import ValidationError

from callgaming.config import (
    SEGREDO_DISCORD,
    SEGREDO_SMTP,
    Armazem,
    Config,
    Contato,
    EmailCfg,
    escrever_env,
    ler_env,
)


def test_padrao_quando_nao_existe(armazem):
    cfg = armazem.carregar()
    assert cfg == Config()
    assert cfg.plataformas.discord and not cfg.plataformas.email


def test_salvar_e_carregar(armazem):
    cfg = Config(jogo="C:/x.exe", contatos=[Contato(nome="Amigo", whatsapp="5519999999999")],
                 mensagens=["  oi  ", "", "bora"])
    armazem.salvar(cfg)
    lido = armazem.carregar()
    assert lido.jogo == "C:/x.exe"
    assert lido.contatos[0].nome == "Amigo"
    assert lido.mensagens == ["oi", "bora"]


def test_config_corrompida_volta_ao_padrao(armazem):
    armazem.pasta.mkdir(parents=True)
    armazem.arq_config.write_text("{ isso não é json", encoding="utf-8")
    assert armazem.carregar() == Config()


def test_config_invalida_guarda_backup(armazem):
    armazem.pasta.mkdir(parents=True)
    armazem.arq_config.write_text(json.dumps({"contatos": [{"discord_id": "abc"}]}), encoding="utf-8")
    assert armazem.carregar() == Config()
    assert armazem.arq_config.with_suffix(".json.bak").exists()


def test_migra_segredos_da_versao_antiga(armazem):
    armazem.pasta.mkdir(parents=True)
    antigo = {"jogo": "x", "discord": {"bot_token": "TOKEN1"},
              "email": {"usuario": "a@b.com", "senha": "SENHA1"}}
    armazem.arq_config.write_text(json.dumps(antigo), encoding="utf-8")

    cfg = armazem.carregar()
    assert cfg.email.usuario == "a@b.com"
    assert armazem.segredos() == {SEGREDO_DISCORD: "TOKEN1", SEGREDO_SMTP: "SENHA1"}
    texto = armazem.arq_config.read_text(encoding="utf-8")
    assert "TOKEN1" not in texto and "SENHA1" not in texto


def test_importa_versao_antiga_com_campos_extras(armazem):
    armazem.pasta.mkdir(parents=True)
    antigo = {"jogo": "x", "contatos": [{"nome": "A", "ativo": True, "discord_id": "",
                                         "whatsapp": "5519999999999", "instagram_url": "",
                                         "email": ""}], "campo_velho": 1}
    armazem.arq_config.write_text(json.dumps(antigo), encoding="utf-8")
    assert armazem.carregar().contatos[0].whatsapp == "5519999999999"


@pytest.mark.parametrize("valor", ['simples', 'com "aspas"', "com \\ barra", "com = igual", "çãé 🙂"])
def test_env_ida_e_volta(tmp_path, valor):
    arq = tmp_path / ".env"
    escrever_env(arq, {"CHAVE": valor})
    assert ler_env(arq) == {"CHAVE": valor}


def test_definir_e_apagar_segredo(armazem):
    armazem.definir_segredo(SEGREDO_DISCORD, "abc")
    assert armazem.segredos()[SEGREDO_DISCORD] == "abc"
    armazem.definir_segredo(SEGREDO_DISCORD, None)
    assert armazem.segredos()[SEGREDO_DISCORD] == ""
    with pytest.raises(KeyError):
        armazem.definir_segredo("OUTRA", "x")


def test_pasta_dados_por_variavel(pasta_isolada):
    assert Armazem().pasta == pasta_isolada


# ------------------------------------------------------------ validações

def test_whatsapp_aceita_formatado():
    assert Contato(whatsapp="+55 (19) 99999-9999").whatsapp == "5519999999999"


@pytest.mark.parametrize("campo,valor", [
    ("whatsapp", "123"),
    ("whatsapp", "55abc"),
    ("discord_id", "123abc"),
    ("discord_id", "1" * 30),
    ("email", "sem-arroba"),
    ("email", "a@b.com, c@d.com"),
    ("instagram_url", "https://evil.com/direct/t/1"),
    ("instagram_url", "https://www.instagram.com/accounts/login"),
    ("instagram_url", "javascript:alert(1)"),
    ("nome", "linha\nquebrada"),
])
def test_contato_rejeita_invalido(campo, valor):
    with pytest.raises(ValidationError):
        Contato(**{campo: valor})


def test_instagram_normaliza():
    c = Contato(instagram_url="instagram.com/direct/t/123456/?hl=pt")
    assert c.instagram_url == "https://www.instagram.com/direct/t/123456/"


@pytest.mark.parametrize("campo,valor", [
    ("assunto", "Oi\r\nBcc: todo@mundo.com"),
    ("remetente_nome", "Jogador\nX-Header: 1"),
    ("smtp_host", "smtp.gmail.com/../x"),
    ("smtp_port", 0),
])
def test_email_rejeita_injecao(campo, valor):
    with pytest.raises(ValidationError):
        EmailCfg(**{campo: valor})


def test_limites():
    with pytest.raises(ValidationError):
        Config(mensagens=["x" * 501])
    with pytest.raises(ValidationError):
        Config(contatos=[Contato()] * 201)


# ------------------------------------------------------- jogos recentes

def test_lembrar_jogo_poe_no_topo_sem_repetir():
    cfg = Config(jogo="C:/b.exe", jogo_nome="B", jogos_recentes=[
        {"caminho": "C:/a.exe"}, {"caminho": "c:/B.EXE", "nome": "velho"}])
    rec = cfg.lembrar_jogo().jogos_recentes
    assert [j.caminho for j in rec] == ["C:/b.exe", "C:/a.exe"]
    assert rec[0].nome == "B"


def test_lembrar_jogo_limita_quantidade():
    cfg = Config(jogo="C:/novo.exe", jogos_recentes=[{"caminho": f"C:/{i}.exe"} for i in range(30)])
    rec = cfg.lembrar_jogo().jogos_recentes
    assert len(rec) == 10 and rec[0].caminho == "C:/novo.exe"


def test_lembrar_jogo_sem_jogo_atual_so_limpa():
    cfg = Config(jogos_recentes=[{"caminho": "C:/a.exe"}, {"caminho": ""}, {"caminho": "c:/A.exe"}])
    assert [j.caminho for j in cfg.lembrar_jogo().jogos_recentes] == ["C:/a.exe"]


def test_jogo_recente_rejeita_quebra_de_linha():
    with pytest.raises(ValidationError):
        Config(jogos_recentes=[{"caminho": "C:/a.exe\nX"}])


@pytest.mark.parametrize("valor", [-1, 31])
def test_intervalo_limites(valor):
    with pytest.raises(ValidationError):
        Config(intervalo_envio=valor)
