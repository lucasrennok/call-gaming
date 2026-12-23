"""Textos do backend em português e inglês.

O idioma de cada pedido vem do cabeçalho ``Accept-Language`` que o painel manda
(ver ``api.py``) e fica num ContextVar, então qualquer erro gerado durante o
pedido sai no idioma de quem está usando. Fora de um pedido, vale português.
"""

from __future__ import annotations

from contextvars import ContextVar

IDIOMAS = ("pt", "en")
PADRAO = "pt"

idioma_atual: ContextVar[str] = ContextVar("idioma_atual", default=PADRAO)

MENSAGENS_PADRAO = {
    "pt": (
        "Vou jogar agora, bora?",
        "Entrando no jogo, me chama se quiser entrar também",
        "Hora de jogar! Aparece lá",
        "Vou começar uma partida, vem junto",
    ),
    "en": (
        "I'm about to play, you in?",
        "Hopping into the game, join me if you want",
        "Game time! Come play",
        "Starting a match, come along",
    ),
}

ASSUNTO_PADRAO = {"pt": "Bora jogar?", "en": "Wanna play?"}

TEXTOS: dict[str, dict[str, str]] = {
    "pt": {
        # API
        "host_nao_permitido": "host não permitido",
        "origem_nao_permitida": "origem não permitida",
        "sessao_invalida": "sessão inválida, recarregue a página",
        "segredo_invalido": "segredo inválido",
        "jogo_nao_abriu": "não abriu o jogo: {erro}",
        "login_ja_aberto": "a janela de login já está aberta",
        "busca_jogos_falhou": "não deu pra procurar os jogos agora; tente de novo em instantes",
        "atalho_falhou": "não consegui criar o atalho: {erro}",
        "dados_em_uso": "feche a janela de login e espere o envio terminar antes de apagar",
        "falta_confirmar": "confirme antes de apagar",
        "so_no_exe": "a desinstalação só funciona no .exe; rodando pelo código, apague a pasta do projeto",
        # envios
        "sem_nome": "sem nome",
        "o_jogo": "o jogo",
        "discord_chave_invalida": "token do bot inválido",
        "discord_sem_permissao": (
            "sem permissão: a pessoa precisa estar num servidor com o bot e aceitar DMs de membros"
        ),
        "discord_limite": "Discord limitou os envios, tente de novo em instantes",
        "discord_http": "Discord respondeu HTTP {codigo}",
        "discord_sem_chave": "token do bot não configurado",
        "teste_falhou": "não consegui testar agora; veja o log do app",
        "email_nao_configurado": "email/senha SMTP não configurados",
        "email_login_recusado": "login no email recusado (no Gmail use uma senha de app)",
        "email_sem_conexao": "não conectou no servidor de email: {erro}",
        "email_preencha": "preencha seu email e a senha de app",
        "whatsapp_deslogado": "WhatsApp deslogado: faça o login de novo",
        "whatsapp_nao_enviou": "o WhatsApp não confirmou o envio (a mensagem pode não ter saído)",
        "instagram_nao_enviou": "o Instagram não confirmou o envio (a mensagem pode não ter saído)",
        "instagram_login": "Instagram pediu login/verificação: faça o login de novo",
        "feche_login": "feche a janela de login antes de enviar",
        "envio_rodando": "outro envio ainda está rodando",
        "navegador_falhou": "não abriu o navegador: {erro}",
        # jogo
        "jogo_configure": "configure o jogo nas Configurações",
        "jogo_esquema": "só aceito caminho de programa, steam:// ou com.epicgames.launcher://",
        "jogo_sem_lancador": "não achei um lançador conhecido na pasta {pasta}",
        "jogo_nao_achei": "não achei o arquivo {arquivo}",
        "jogo_extensao": "o jogo precisa ser um .exe, um atalho (.lnk/.url) ou um link steam://",
        # validação
        "v_quebra_linha": "não pode ter quebra de linha",
        "v_discord_id": "o ID do Discord tem só números (15 a 21 dígitos)",
        "v_whatsapp": "WhatsApp: use DDI + DDD + número, só dígitos (ex: 5519999999999)",
        "v_instagram": "Instagram: cole o link da conversa (instagram.com/direct/t/...)",
        "v_email": "email inválido",
        "v_smtp": "servidor SMTP inválido",
        "v_seu_email": "seu email está inválido",
        "v_mensagem_longa": "cada mensagem pode ter no máximo 500 caracteres",
        "v_idioma": "idioma não suportado",
        "v_texto_longo": "pode ter no máximo {max} caracteres",
        "v_lista_longa": "pode ter no máximo {max} itens",
        "v_minimo": "precisa ser no mínimo {min}",
        "v_maximo": "precisa ser no máximo {max}",
        "v_numero": "precisa ser um número",
        "v_invalido": "valor inválido",
        "v_contato": "contato {n}: {msg}",
    },
    "en": {
        "host_nao_permitido": "host not allowed",
        "origem_nao_permitida": "origin not allowed",
        "sessao_invalida": "invalid session, please reload the page",
        "segredo_invalido": "invalid secret",
        "jogo_nao_abriu": "couldn't open the game: {erro}",
        "login_ja_aberto": "the login window is already open",
        "busca_jogos_falhou": "couldn't look for games right now; try again in a moment",
        "atalho_falhou": "couldn't create the shortcut: {erro}",
        "dados_em_uso": "close the login window and wait for sending to finish before deleting",
        "falta_confirmar": "confirm before deleting",
        "so_no_exe": "uninstalling only works in the .exe; from source, delete the project folder",
        "sem_nome": "no name",
        "o_jogo": "the game",
        "discord_chave_invalida": "invalid bot token",
        "discord_sem_permissao": (
            "no permission: the person must share a server with the bot and allow DMs from members"
        ),
        "discord_limite": "Discord rate-limited the messages, try again in a moment",
        "discord_http": "Discord answered HTTP {codigo}",
        "discord_sem_chave": "bot token not set",
        "teste_falhou": "couldn't run the test now; check the app log",
        "email_nao_configurado": "SMTP email/password not set",
        "email_login_recusado": "email login refused (on Gmail use an app password)",
        "email_sem_conexao": "couldn't connect to the email server: {erro}",
        "email_preencha": "fill in your email and app password",
        "whatsapp_deslogado": "WhatsApp logged out: log in again",
        "whatsapp_nao_enviou": "WhatsApp didn't confirm the message was sent (it may not have gone out)",
        "instagram_nao_enviou": "Instagram didn't confirm the message was sent (it may not have gone out)",
        "instagram_login": "Instagram asked for login/verification: log in again",
        "feche_login": "close the login window before sending",
        "envio_rodando": "another send is still running",
        "navegador_falhou": "couldn't open the browser: {erro}",
        "jogo_configure": "set up the game in Settings",
        "jogo_esquema": "only a program path, steam:// or com.epicgames.launcher:// is accepted",
        "jogo_sem_lancador": "couldn't find a known launcher in the folder {pasta}",
        "jogo_nao_achei": "couldn't find the file {arquivo}",
        "jogo_extensao": "the game must be an .exe, a shortcut (.lnk/.url) or a steam:// link",
        "v_quebra_linha": "can't contain line breaks",
        "v_discord_id": "a Discord ID is digits only (15 to 21 digits)",
        "v_whatsapp": "WhatsApp: use country code + area code + number, digits only (e.g. 15551234567)",
        "v_instagram": "Instagram: paste the chat link (instagram.com/direct/t/...)",
        "v_email": "invalid email",
        "v_smtp": "invalid SMTP server",
        "v_seu_email": "your email is invalid",
        "v_mensagem_longa": "each message can have at most 500 characters",
        "v_idioma": "unsupported language",
        "v_texto_longo": "can have at most {max} characters",
        "v_lista_longa": "can have at most {max} items",
        "v_minimo": "must be at least {min}",
        "v_maximo": "must be at most {max}",
        "v_numero": "must be a number",
        "v_invalido": "invalid value",
        "v_contato": "contact {n}: {msg}",
    },
}


def normalizar(idioma: str | None) -> str:
    """'en-US,en;q=0.9' -> 'en'. Qualquer coisa que não seja inglês vira português."""
    primeiro = (idioma or "").split(",")[0].strip().lower()
    return "en" if primeiro.startswith("en") else PADRAO


def t(chave: str, idioma: str | None = None, **valores: object) -> str:
    """Texto traduzido. Os valores entram depois, então não viram código de formatação."""
    lingua = idioma if idioma in IDIOMAS else idioma_atual.get()
    texto = TEXTOS[lingua].get(chave) or TEXTOS[PADRAO][chave]
    return texto.format(**valores) if valores else texto
