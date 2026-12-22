from callgaming import verificacao
from callgaming.config import Config


def cfg_com(**kw):
    base = {"jogos_detectados_origens": ["steam", "epic", "riot", "gog", "ubisoft", "battlenet", "ea"]}
    base.update(kw)
    return Config.model_validate(base)


def test_steam_desinstalado_some(tmp_path):
    cfg = cfg_com(jogo="steam://rungameid/730", jogos_recentes=[{"caminho": "steam://rungameid/570"}],
                  jogos_detectados=[{"nome": "CS2", "caminho": "steam://rungameid/730", "origem": "steam"}])
    assert verificacao.jogos_sumidos(cfg) == ["steam://rungameid/570|"]


def test_steam_link_run_tambem_e_reconhecido():
    cfg = cfg_com(jogo="steam://run/730",
                  jogos_detectados=[{"nome": "CS2", "caminho": "steam://rungameid/730", "origem": "steam"}])
    assert verificacao.jogos_sumidos(cfg) == []


def test_lancador_que_nao_deu_pra_ler_nao_acusa():
    cfg = cfg_com(jogo="steam://rungameid/570", jogos_detectados_origens=["epic"])
    assert verificacao.jogos_sumidos(cfg) == []


def test_atalho_de_jogo_fora_da_steam_nao_acusa():
    cfg = cfg_com(jogo="steam://rungameid/12345678901234567890")
    assert verificacao.jogos_sumidos(cfg) == []


def test_epic_pelo_app_name():
    detectado = "com.epicgames.launcher://apps/fn%3A1%3AFortnite?action=launch&silent=true"
    cfg = cfg_com(jogo="com.epicgames.launcher://apps/fn%3A1%3AFortnite?action=launch",
                  jogos_recentes=[
                      {"caminho": "com.epicgames.launcher://apps/x%3A2%3ARocketLeague?action=launch"}],
                  jogos_detectados=[{"nome": "Fortnite", "caminho": detectado, "origem": "epic"}])
    assert verificacao.jogos_sumidos(cfg) == [
        "com.epicgames.launcher://apps/x%3a2%3arocketleague?action=launch|"]


def test_exe_apagado_some(tmp_path):
    existe = tmp_path / "a.exe"
    existe.write_text("")
    cfg = cfg_com(jogo=str(existe), jogos_recentes=[{"caminho": str(tmp_path / "apagado.exe")}])
    assert verificacao.jogos_sumidos(cfg) == [f"{tmp_path / 'apagado.exe'}".lower() + "|"]


def test_riot_jogo_desinstalado_com_cliente_ainda_no_pc(tmp_path):
    exe = tmp_path / "RiotClientServices.exe"
    exe.write_text("")
    val = "--launch-product=valorant --launch-patchline=live"
    lol = "--launch-product=league_of_legends --launch-patchline=live"
    cfg = cfg_com(jogo=str(exe), jogo_args=val, jogos_recentes=[{"caminho": str(exe), "args": lol}],
                  jogos_detectados=[{"nome": "VALORANT", "caminho": str(exe), "args": val, "origem": "riot"}])
    assert verificacao.jogos_sumidos(cfg) == [f"{str(exe).lower()}|{lol}"]


def test_pasta_do_jogo_vem_da_busca():
    cfg = cfg_com(jogo="steam://rungameid/730", jogos_detectados=[
        {"nome": "CS2", "caminho": "steam://rungameid/730", "origem": "steam",
         "pasta": "D:/Steam/common/CS2"}])
    assert verificacao.pasta_do_jogo(cfg) == "D:/Steam/common/CS2"


# --------------------------------------------------------------- verificar

class FakeTestes:
    def __init__(self, bot=True, smtp=True, sessao=False):
        self.chamadas = []
        self.bot, self.smtp, self.sessao = bot, smtp, sessao

    def como(self):
        def testar_bot(token):
            self.chamadas.append("discord")
            if not self.bot:
                raise RuntimeError("token inválido")

        def testar_smtp(cfg, senha):
            self.chamadas.append("email")
            if not self.smtp:
                raise RuntimeError("senha recusada")

        return verificacao.Testes(testar_bot, testar_smtp, lambda cfg: self.sessao)


def codigos(resultado):
    return {(p["area"], p["codigo"]) for p in resultado["problemas"]}


def test_canal_desligado_nao_e_verificado():
    t = FakeTestes(bot=False)
    cfg = cfg_com(jogo="steam://rungameid/730", plataformas={"discord": False, "whatsapp": False},
                  jogos_detectados_origens=[])
    r = verificacao.verificar(cfg, {"DISCORD_BOT_TOKEN": "x"}, t.como())
    assert t.chamadas == []
    assert codigos(r) == set()


def test_token_recusado_e_contato_faltando():
    t = FakeTestes(bot=False)
    cfg = cfg_com(jogo="steam://rungameid/730", plataformas={"discord": True, "whatsapp": False},
                  jogos_detectados_origens=[])
    r = verificacao.verificar(cfg, {"DISCORD_BOT_TOKEN": "x"}, t.como())
    assert codigos(r) == {("discord", "token_recusado"), ("discord", "sem_contatos")}
    assert any("inválido" in p["detalhe"] for p in r["problemas"])


def test_email_e_whatsapp():
    t = FakeTestes(smtp=False, sessao=False)
    cfg = cfg_com(plataformas={"discord": False, "whatsapp": True, "email": True},
                  email={"usuario": "eu@x.com"},
                  contatos=[{"nome": "A", "whatsapp": "5511999999999", "email": "a@x.com"}])
    r = verificacao.verificar(cfg, {"SMTP_SENHA": "s"}, t.como())
    assert codigos(r) == {("jogo", "jogo_vazio"), ("email", "email_recusado"), ("whatsapp", "sem_login")}


def test_assinatura_muda_com_o_token():
    cfg = cfg_com()
    a = verificacao.assinatura(cfg, {"DISCORD_BOT_TOKEN": "a"}, False)
    b = verificacao.assinatura(cfg, {"DISCORD_BOT_TOKEN": "b"}, False)
    assert a != b
