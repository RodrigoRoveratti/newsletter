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
        })
    return resultado


def fmt_preco(v):
    try:
        return f"R$ {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "—"


def fmt_var(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—", "#888"
    cor = "#1a7f3c" if v > 0 else ("#c0392b" if v < 0 else "#888")
    sinal = "+" if v > 0 else ""
    return f"{sinal}{v:.2f}%".replace(".", ","), cor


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
                delta = (hoje - data_entry).days
                return 1 <= delta <= 2
            except Exception:
                pass
    return True


def limpar_resumo(texto):
    texto = re.sub(r'<[^>]+>', '', texto)
    texto = re.sub(r'The post .+', '', texto)
    texto = re.sub(r'\s+', ' ', texto).strip()
    if texto.startswith("http") or len(texto) < 30:
        return ""
    return texto[:220] + "..." if len(texto) > 220 else texto


def buscar_noticias(feeds, max_total=6):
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
# HTML
# ============================================================
def render_linhas_cotacao(itens):
    if not itens:
        return '<tr><td style="padding:10px 0; color:#999; font-size:13px;">Cotações indisponíveis no momento.</td></tr>'
    linhas = ""
    for it in itens:
        if not it.get("ticker"):
            continue
        var_txt, var_cor = fmt_var(it["variacao"])
        preco_txt = fmt_preco(it["preco"])
        linhas += f"""
        <tr>
          <td style="padding:9px 0; border-bottom:1px solid #f0f0f0;">
            <table width="100%" cellpadding="0" cellspacing="0">
              <tr>
                <td style="width:90px; font-weight:bold; font-size:13px; color:#333;">{it['ticker']}</td>
                <td style="font-size:13px; color:#555;">{it['nome']}</td>
                <td style="text-align:right; font-size:13px; color:#333; width:95px;">{preco_txt}</td>
                <td style="text-align:right; font-weight:bold; font-size:13px; color:{var_cor}; width:80px;">{var_txt}</td>
              </tr>
            </table>
          </td>
        </tr>"""
    return linhas or '<tr><td style="padding:10px 0; color:#999; font-size:13px;">Cotações indisponíveis no momento.</td></tr>'


def secao_cotacao(titulo, cor_barra, itens):
    return f"""
  <tr><td style="padding:18px 30px 6px;">
    <h2 style="margin:0 0 4px; font-size:15px; color:#333; border-left:4px solid {cor_barra}; padding-left:10px;">{titulo}</h2>
    <table width="100%" cellpadding="0" cellspacing="0">
      {render_linhas_cotacao(itens)}
    </table>
  </td></tr>"""


def render_linhas_noticia(noticias):
    if not noticias:
        return '<tr><td style="padding:10px 0; color:#999; font-size:13px;">Sem notícias recentes.</td></tr>'
    itens = ""
    for titulo, link, fonte, resumo in noticias:
        resumo_html = f'<br><span style="color:#666; font-size:12px;">{resumo}</span>' if resumo else ""
        itens += f"""
        <tr>
          <td style="padding:10px 0; border-bottom:1px solid #f0f0f0;">
            <a href="{link}" style="color:#1a3a5c; text-decoration:none; font-size:14px; font-weight:500;">{titulo}</a>
            {resumo_html}
            <br><span style="color:#bbb; font-size:11px;">{fonte}</span>
          </td>
        </tr>"""
    return itens


def gerar_html(data_ref, top_fiis, top_acoes, top_bdrs, cot_etfs, cot_tesouro, noticias_por_tema):
    secoes_topo = (
        secao_cotacao("Top 5 FIIs / Fiagros — Maiores Altas", "#1a3a5c", top_fiis)
        + secao_cotacao("Top 5 Ações — Maiores Altas", "#1a3a5c", top_acoes)
        + secao_cotacao("Top 5 BDRs — Maiores Altas", "#1a3a5c", top_bdrs)
        + secao_cotacao("Meus ETFs", "#e67e22", cot_etfs)
        + secao_cotacao("Tesouro Americano", "#8e44ad", cot_tesouro)
    )

    secoes_noticias = ""
    for tema, noticias in noticias_por_tema.items():
        secoes_noticias += f"""
      <tr><td style="padding:16px 0 4px;">
        <h3 style="margin:0 0 4px; font-size:14px; color:#444; border-left:3px solid #7f8c8d; padding-left:9px;">{tema}</h3>
        <table width="100%" cellpadding="0" cellspacing="0">{render_linhas_noticia(noticias)}</table>
      </td></tr>"""

    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0; padding:0; background:#f5f5f5; font-family:Arial, sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f5f5f5; padding:20px 0;">
<tr><td align="center">
<table width="640" cellpadding="0" cellspacing="0" style="background:#ffffff; border-radius:8px; overflow:hidden;">

  <!-- Header -->
  <tr><td style="background:#1a3a5c; padding:24px 30px;">
    <h1 style="margin:0; color:#ffffff; font-size:22px;">Relatório de Investimentos</h1>
    <p style="margin:6px 0 0; color:#aac4e0; font-size:13px;">Referência: {data_ref}</p>
  </td></tr>

  {secoes_topo}

  <!-- Notícias -->
  <tr><td style="padding:22px 30px 6px;">
    <h2 style="margin:0 0 2px; font-size:16px; color:#333;">Notícias do Mercado</h2>
    <table width="100%" cellpadding="0" cellspacing="0">
      {secoes_noticias}
    </table>
  </td></tr>

  <!-- Aviso -->
  <tr><td style="padding:12px 30px 16px;">
    <p style="margin:0; font-size:11px; color:#aaa; font-style:italic;">
      Cotações via brapi.dev e notícias agregadas automaticamente. Este relatório é informativo
      e não constitui recomendação de investimento. Consulte seu assessor antes de tomar decisões.
    </p>
  </td></tr>

  <!-- Footer -->
  <tr><td style="background:#f8f8f8; padding:16px 30px; border-top:1px solid #eee;">
    <p style="margin:0; color:#aaa; font-size:11px; text-align:center;">
      Gerado automaticamente · {data_ref}
    </p>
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
    ontem = hoje - datetime.timedelta(days=1)
    data_ref = ontem.strftime("%d/%m/%Y")

    print(f"[{hoje.strftime('%d/%m/%Y')}] Montando relatório...")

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

    html = gerar_html(data_ref, top_fiis, top_acoes, top_bdrs, cot_etfs, cot_tesouro, noticias_por_tema)
    enviar_email(f"Relatório de Investimentos — {data_ref}", html)
    print(f"  Relatório enviado para: {', '.join(EMAIL_DESTINATARIOS)}")


if __name__ == "__main__":
    main()
