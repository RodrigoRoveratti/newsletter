import feedparser
import smtplib
import datetime
import re
import os
import json
import urllib.request
import urllib.parse
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# --- Configurações ---
EMAIL_REMETENTE = "rrovnews@gmail.com"
EMAIL_SENHA = os.environ.get("GMAIL_SENHA", "gnob zaev kbwx pcko")
EMAIL_DESTINATARIOS = ["rodrigo.guerrero@sap.com", "rrovguerrero@gmail.com"]

# Token da brapi.dev (cotações da B3). Configurado como secret no GitHub.
BRAPI_TOKEN = os.environ.get("BRAPI_TOKEN", "")
BRAPI_BASE = "https://brapi.dev/api"

# --- Ativos dos painéis (tickers que você possui) ---
ETFS = ["BIVB39", "BEWJ39", "BEWG39", "SILK11"]
TESOURO_AMERICANO = ["BTLT39", "BSGO39", "TBIL39", "BSHV39", "BSHY39", "BGOV39", "USDB11", "BIYT39"]

# --- Paleta (tema escuro, validada p/ fundo #0d0d0d / cards #16161a) ---
C_PAGE = "#0d0d0d"
C_CARD = "#16161a"
C_LINE = "#26262a"
C_INK = "#f0efec"
C_INK2 = "#9a9a94"
C_MUTED = "#6f6f69"
C_ACCENT = "#c0a265"
C_UP = "#2fb344"
C_DOWN = "#e05858"
C_ZERO = "#898781"

# --- Fontes RSS de notícias (segmentadas) ---
FEEDS = {
    "Economia": [
        "https://news.google.com/rss/search?q=economia+Brasil+PIB+inflação+Selic+juros+Copom+câmbio&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://www.infomoney.com.br/feed/",
        "https://feeds.folha.uol.com.br/mercado/rss091.xml",
    ],
    "Tecnologia": [
        "https://news.google.com/rss/search?q=tecnologia+inteligência+artificial+inovação+big+tech+Brasil&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://startupi.com.br/feed/",
    ],
    "Política": [
        "https://news.google.com/rss/search?q=política+Brasil+Congresso+governo+Brasília+reforma&hl=pt-BR&gl=BR&ceid=BR:pt-419",
    ],
    "ETFs Internacionais": [
        "https://news.google.com/rss/search?q=ETF+bolsa+internacional+Japão+Alemanha+Índia+mercado+global+ações&hl=pt-BR&gl=BR&ceid=BR:pt-419",
    ],
    "Tesouro Americano": [
        "https://news.google.com/rss/search?q=tesouro+americano+treasury+juros+Federal+Reserve+títulos+EUA&hl=pt-BR&gl=BR&ceid=BR:pt-419",
    ],
}


# ============================================================
# COTAÇÕES (brapi.dev)
# ============================================================
def brapi_get(path, params):
    params = dict(params)
    if BRAPI_TOKEN:
        params["token"] = BRAPI_TOKEN
    url = f"{BRAPI_BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "newsletter/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def top5_por_tipo(tipo):
    """Top 5 do mercado por maior alta do dia. tipo: 'fund', 'stock' ou 'bdr'."""
    try:
        data = brapi_get("/quote/list", {
            "type": tipo,
            "sortBy": "change",
            "sortOrder": "desc",
            "limit": "5",
        })
        itens = data.get("stocks", []) or []
        resultado = []
        for it in itens[:5]:
            resultado.append({
                "ticker": it.get("stock", ""),
                "nome": it.get("name", ""),
                "preco": it.get("close"),
                "variacao": it.get("change"),
                "logo": it.get("logo"),
            })
        return resultado
    except Exception as e:
        print(f"  [brapi] erro em top5 {tipo}: {e}")
        return []


def cotacoes(tickers):
    """Cotação e variação de tickers específicos, preservando a ordem informada."""
    if not tickers:
        return []
    try:
        lista = ",".join(tickers)
        data = brapi_get(f"/quote/{lista}", {})
        results = data.get("results", []) or []
        mapa = {r.get("symbol"): r for r in results}
    except Exception as e:
        print(f"  [brapi] erro em cotações: {e}")
        mapa = {}

    resultado = []
    for t in tickers:
        r = mapa.get(t, {})
        resultado.append({
            "ticker": t,
            "nome": r.get("longName") or r.get("shortName") or t,
            "preco": r.get("regularMarketPrice"),
            "variacao": r.get("regularMarketChangePercent"),
            "logo": r.get("logourl"),
        })
    return resultado


def fmt_preco(v):
    try:
        return f"R$ {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "—"


def fmt_var(v):
    """Retorna (texto, cor, seta)."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—", C_ZERO, ""
    if v > 0:
        return f"+{v:.2f}%".replace(".", ","), C_UP, "&#9650;"
    if v < 0:
        return f"{v:.2f}%".replace(".", ","), C_DOWN, "&#9660;"
    return "0,00%", C_ZERO, "&#9632;"


# ============================================================
# NOTÍCIAS (RSS)
# ============================================================
def is_recente(entry):
    hoje = datetime.date.today()
    for campo in ("published_parsed", "updated_parsed"):
        t = entry.get(campo)
        if t:
            try:
                data_entry = datetime.date(t.tm_year, t.tm_mon, t.tm_mday)
                return data_entry == hoje
            except Exception:
                pass
    return True


def limpar_resumo(texto):
    texto = re.sub(r'<[^>]+>', '', texto)
    texto = re.sub(r'The post .+', '', texto)
    texto = re.sub(r'\s+', ' ', texto).strip()
    if texto.startswith("http") or len(texto) < 30:
        return ""
    return texto[:200] + "..." if len(texto) > 200 else texto


def buscar_noticias(feeds, max_total=5):
    noticias = []
    for url in feeds:
        try:
            d = feedparser.parse(url)
            fonte = d.feed.get("title", url)
            for entry in d.entries[:20]:
                if not is_recente(entry):
                    continue
                titulo = entry.get("title", "").strip()
                link = entry.get("link", "")
                resumo = limpar_resumo(entry.get("summary", entry.get("description", "")))
                if titulo and link:
                    noticias.append((titulo, link, fonte, resumo))
        except Exception:
            pass
    return noticias[:max_total]


# ============================================================
# HTML (tema escuro, tabelas + estilos inline p/ compatibilidade)
# ============================================================
def chip_logo(logo, ticker):
    ini = (ticker[:2] or "?").upper()
    if logo:
        return (
            f'<table cellpadding="0" cellspacing="0" style="border-collapse:collapse;"><tr>'
            f'<td width="34" height="34" align="center" valign="middle" '
            f'style="background:#ffffff; border-radius:9px;">'
            f'<img src="{logo}" width="24" height="24" alt="{ini}" style="display:block; border-radius:4px;">'
            f'</td></tr></table>'
        )
    return (
        f'<table cellpadding="0" cellspacing="0" style="border-collapse:collapse;"><tr>'
        f'<td width="34" height="34" align="center" valign="middle" '
        f'style="background:#232328; border-radius:9px; color:{C_ACCENT}; '
        f'font-family:Arial,sans-serif; font-size:11px; font-weight:bold;">{ini}</td>'
        f'</tr></table>'
    )


def render_linhas_cotacao(itens):
    vazio = (f'<tr><td style="padding:14px 0; color:{C_MUTED}; font-size:13px;">'
             f'Cotações indisponíveis no momento.</td></tr>')
    if not itens:
        return vazio
    linhas = ""
    for it in itens:
        if not it.get("ticker"):
            continue
        var_txt, var_cor, seta = fmt_var(it["variacao"])
        preco_txt = fmt_preco(it["preco"])
        nome = (it.get("nome") or "")[:34]
        linhas += f"""
        <tr>
          <td style="padding:11px 0; border-bottom:1px solid {C_LINE};">
            <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
              <tr>
                <td width="46" valign="middle">{chip_logo(it.get("logo"), it["ticker"])}</td>
                <td valign="middle">
                  <div style="color:{C_INK}; font-size:14px; font-weight:bold; letter-spacing:.3px;">{it['ticker']}</div>
                  <div style="color:{C_INK2}; font-size:11px; padding-top:2px;">{nome}</div>
                </td>
                <td align="right" valign="middle" style="color:{C_INK}; font-size:13px; font-variant-numeric:tabular-nums; white-space:nowrap;">{preco_txt}</td>
                <td align="right" valign="middle" width="92" style="color:{var_cor}; font-size:14px; font-weight:bold; font-variant-numeric:tabular-nums; white-space:nowrap;">{seta}&nbsp;{var_txt}</td>
              </tr>
            </table>
          </td>
        </tr>"""
    return linhas or vazio


def secao_cotacao(titulo, itens):
    return f"""
  <tr><td style="padding:20px 26px 2px;">
    <div style="color:{C_ACCENT}; font-size:11px; font-weight:bold; letter-spacing:1.5px; text-transform:uppercase; padding-bottom:4px;">{titulo}</div>
    <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
      {render_linhas_cotacao(itens)}
    </table>
  </td></tr>"""


def render_linhas_noticia(noticias):
    if not noticias:
        return f'<tr><td style="padding:10px 0; color:{C_MUTED}; font-size:13px;">Sem notícias recentes.</td></tr>'
    itens = ""
    for titulo, link, fonte, resumo in noticias:
        resumo_html = f'<div style="color:{C_INK2}; font-size:12px; padding-top:3px;">{resumo}</div>' if resumo else ""
        itens += f"""
        <tr>
          <td style="padding:11px 0; border-bottom:1px solid {C_LINE};">
            <a href="{link}" style="color:{C_INK}; text-decoration:none; font-size:14px; font-weight:500; line-height:1.35;">{titulo}</a>
            {resumo_html}
            <div style="color:{C_MUTED}; font-size:11px; padding-top:4px;">{fonte}</div>
          </td>
        </tr>"""
    return itens


def gerar_html(data_ref, edicao, top_fiis, top_acoes, top_bdrs, cot_etfs, cot_tesouro, noticias_por_tema):
    secoes_topo = (
        secao_cotacao("Top 5 FIIs / Fiagros &middot; maiores altas", top_fiis)
        + secao_cotacao("Top 5 Ações &middot; maiores altas", top_acoes)
        + secao_cotacao("Top 5 BDRs &middot; maiores altas", top_bdrs)
        + secao_cotacao("Meus ETFs", cot_etfs)
        + secao_cotacao("Tesouro Americano", cot_tesouro)
    )

    secoes_noticias = ""
    for tema, noticias in noticias_por_tema.items():
        secoes_noticias += f"""
      <tr><td style="padding:18px 0 2px;">
        <div style="color:{C_ACCENT}; font-size:11px; font-weight:bold; letter-spacing:1.5px; text-transform:uppercase; padding-bottom:2px;">{tema}</div>
        <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">{render_linhas_noticia(noticias)}</table>
      </td></tr>"""

    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0; padding:0; background:{C_PAGE}; -webkit-text-size-adjust:100%;">
<table width="100%" bgcolor="{C_PAGE}" cellpadding="0" cellspacing="0" style="background:{C_PAGE}; padding:24px 0;">
<tr><td align="center">
<table width="600" cellpadding="0" cellspacing="0" style="width:600px; max-width:600px; background:{C_CARD}; border-radius:16px; overflow:hidden; border:1px solid {C_LINE};">

  <!-- Header -->
  <tr><td style="padding:28px 26px 22px; border-bottom:2px solid {C_ACCENT};">
    <div style="color:{C_ACCENT}; font-size:11px; font-weight:bold; letter-spacing:3px; text-transform:uppercase;">Relatório Diário &middot; {edicao}</div>
    <div style="color:{C_INK}; font-size:25px; font-weight:bold; letter-spacing:.3px; padding-top:6px; font-family:Arial,sans-serif;">Carteira &amp; Mercado</div>
    <div style="color:{C_INK2}; font-size:13px; padding-top:6px;">Referência: {data_ref}</div>
  </td></tr>

  {secoes_topo}

  <!-- Divisória -->
  <tr><td style="padding:14px 26px 0;"><div style="height:1px; background:{C_LINE};"></div></td></tr>

  <!-- Notícias -->
  <tr><td style="padding:18px 26px 2px;">
    <div style="color:{C_INK}; font-size:17px; font-weight:bold; letter-spacing:.3px;">Notícias do Mercado</div>
    <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
      {secoes_noticias}
    </table>
  </td></tr>

  <!-- Aviso -->
  <tr><td style="padding:16px 26px 6px;">
    <div style="color:{C_MUTED}; font-size:11px; font-style:italic; line-height:1.5;">
      Cotações via brapi.dev e notícias agregadas automaticamente. Conteúdo informativo,
      não constitui recomendação de investimento. Consulte seu assessor antes de decidir.
    </div>
  </td></tr>

  <!-- Footer -->
  <tr><td style="padding:16px 26px 22px; border-top:1px solid {C_LINE};">
    <div style="color:{C_MUTED}; font-size:11px; text-align:center; letter-spacing:.5px;">
      Gerado automaticamente &middot; {data_ref}
    </div>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>"""


def enviar_email(assunto, html):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = assunto
    msg["From"] = EMAIL_REMETENTE
    msg["To"] = ", ".join(EMAIL_DESTINATARIOS)
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as servidor:
        servidor.login(EMAIL_REMETENTE, EMAIL_SENHA)
        servidor.sendmail(EMAIL_REMETENTE, EMAIL_DESTINATARIOS, msg.as_string())


def main():
    hoje = datetime.date.today()
    data_ref = hoje.strftime("%d/%m/%Y")

    # GitHub Actions roda em UTC. 08h Brasília = 11h UTC; 17h Brasília = 20h UTC.
    hora_utc = datetime.datetime.utcnow().hour
    edicao = "Manhã" if hora_utc < 15 else "Tarde"

    print(f"[{data_ref}] Montando relatório ({edicao})...")

    print("  Cotações: top 5 FIIs, ações e BDRs...")
    top_fiis = top5_por_tipo("fund")
    top_acoes = top5_por_tipo("stock")
    top_bdrs = top5_por_tipo("bdr")

    print("  Cotações: painéis ETFs e Tesouro Americano...")
    cot_etfs = cotacoes(ETFS)
    cot_tesouro = cotacoes(TESOURO_AMERICANO)

    print("  Notícias segmentadas...")
    noticias_por_tema = {}
    for tema, feeds in FEEDS.items():
        noticias_por_tema[tema] = buscar_noticias(feeds)
        print(f"    {tema}: {len(noticias_por_tema[tema])} notícias")

    html = gerar_html(data_ref, edicao, top_fiis, top_acoes, top_bdrs, cot_etfs, cot_tesouro, noticias_por_tema)
    enviar_email(f"Relatório de Investimentos ({edicao}) — {data_ref}", html)
    print(f"  Relatório enviado para: {', '.join(EMAIL_DESTINATARIOS)}")


if __name__ == "__main__":
    main()
