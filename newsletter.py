import feedparser
import smtplib
import datetime
import re
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# --- Configurações ---
EMAIL_REMETENTE = "rrovnews@gmail.com"
EMAIL_SENHA = os.environ.get("GMAIL_SENHA", "gnob zaev kbwx pcko")
EMAIL_DESTINATARIOS = ["rodrigo.guerrero@sap.com", "rrovguerrero@gmail.com"]

# --- Carteira ativa (ativos com posição > 0) ---
CARTEIRA = [
    "BTLG11", "KNHF11", "KDIF11", "KNIP11", "KNCR11",  # FIIs ativos
    "XPML11", "BINC11", "JSRE11",                        # FIIs ativos
    "PETR4", "BRAP3", "CPFE3",                           # Ações ativas
    "MSFT34", "GOGL34", "AMZO34", "BIVB39", "BSOX39",   # BDRs ativos
    "IVVB11", "NASD11",                                  # ETFs ativos
]

NOMES = {
    "MSFT34": "Microsoft", "NVDC34": "Nvidia", "AMZO34": "Amazon",
    "TSLA34": "Tesla", "GOGL34": "Google", "AAPL34": "Apple",
    "IVVB11": "S&P 500", "NASD11": "Nasdaq", "GOLD11": "Ouro",
    "USTK11": "US Stocks", "TOTS3": "Totvs", "PETR4": "Petrobras",
    "BRAP3": "Bradespar", "CPFE3": "CPFL Energia", "CSAN3": "Cosan",
    "BTLG11": "BTG Logística", "KNHF11": "Kinea Hedge",
    "KDIF11": "Kinea Infra", "KNCA11": "Kinea CA",
    "KNIP11": "Kinea IP", "KNCR11": "Kinea CR",
    "XPML11": "XP Malls", "BINC11": "BTG Income",
    "JSRE11": "JS Real Estate", "HGBS11": "CSHG Brasil Shopping",
    "BSOX39": "iShares PHLX Semiconductor", "BIVB39": "iShares MSCI Brazil",
}

# Palavras-chave por ativo para cruzar com manchetes
KEYWORDS = {
    "PETR4":  ["petrobras", "petróleo", "pré-sal", "combustível", "gasolina", "diesel", "opep", "barril"],
    "BRAP3":  ["bradespar", "vale", "minério", "ferro", "mineração", "níquel"],
    "CPFE3":  ["cpfl", "energia elétrica", "tarifa energia", "aneel", "setor elétrico"],
    "CSAN3":  ["cosan", "raízen", "combustível", "etanol", "açúcar", "logística"],
    "TOTS3":  ["totvs", "erp", "software gestão", "tecnologia empresarial"],
    "MSFT34": ["microsoft", "azure", "windows", "inteligência artificial", "copilot"],
    "NVDC34": ["nvidia", "chip", "semicondutor", "gpu", "inteligência artificial"],
    "AMZO34": ["amazon", "aws", "e-commerce", "cloud"],
    "TSLA34": ["tesla", "veículo elétrico", "elon musk", "carro elétrico"],
    "GOGL34": ["google", "alphabet", "youtube", "android", "buscador"],
    "AAPL34": ["apple", "iphone", "ipad", "mac", "app store"],
    "IVVB11": ["s&p 500", "sp500", "bolsa americana", "wall street", "mercado americano"],
    "NASD11": ["nasdaq", "tecnologia eua", "big tech"],
    "GOLD11": ["ouro", "gold", "reserva valor", "metal precioso"],
    "XPML11": ["shopping", "varejo", "consumo", "aluguel"],
    "BTLG11": ["logística", "galpão", "e-commerce", "armazém"],
    "KNIP11": ["inflação", "ipca", "cri", "cra", "renda fixa"],
    "KNCR11": ["cdi", "crédito", "renda fixa", "spread"],
    "KNHF11": ["hedge", "multimercado", "juro", "câmbio"],
    "KDIF11": ["infraestrutura", "concessão", "rodovia", "saneamento"],
}

SINAIS_POSITIVOS = [
    "alta", "sobe", "subiu", "crescimento", "lucro", "resultado positivo",
    "expansão", "recorde", "aprovação", "acordo", "avanço", "valoriza",
    "melhora", "supera", "forte", "otimismo", "recuperação", "ganho",
]
SINAIS_NEGATIVOS = [
    "queda", "cai", "caiu", "perda", "prejuízo", "recessão", "crise",
    "risco", "temor", "pressão", "fraco", "incerteza", "corte", "redução",
    "desaceleração", "colapso", "tensão", "conflito", "sanção", "tarifa",
]

# --- Fontes RSS ---
FEEDS = {
    "Economia Brasil": [
        "https://news.google.com/rss/search?q=economia+Brasil+PIB+inflação+Selic+câmbio+Copom&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=ibovespa+bolsa+Brasil+mercado+financeiro+hoje&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://www.infomoney.com.br/feed/",
        "https://feeds.folha.uol.com.br/mercado/rss091.xml",
        "https://news.google.com/rss/search?q=Banco+Central+Brasil+política+monetária+fiscal&hl=pt-BR&gl=BR&ceid=BR:pt-419",
    ],
    "Ações & FIIs": [
        "https://news.google.com/rss/search?q=Petrobras+PETR4+resultados+dividendos&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=CPFL+energia+elétrica+ANEEL+tarifas+setor+elétrico+Brasil&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=Vale+minério+ferro+Bradespar+BRAP3&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=fundos+imobiliários+FII+dividendos+shopping+logística&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=renda+fixa+CRI+CRA+CDI+IPCA+inflação+fundo&hl=pt-BR&gl=BR&ceid=BR:pt-419",
    ],
    "Agronegócio & Commodities": [
        "https://www.noticiasagricolas.com.br/rss/noticias.xml",
        "https://news.google.com/rss/search?q=agronegócio+soja+milho+exportação+Brasil+safra&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=petróleo+barril+Opep+commodities+preço&hl=pt-BR&gl=BR&ceid=BR:pt-419",
    ],
    "Tecnologia & Inovação": [
        "https://news.google.com/rss/search?q=inteligência+artificial+tecnologia+transformação+digital+Brasil&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=Microsoft+Google+Amazon+resultados+trimestre+big+tech&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://startupi.com.br/feed/",
    ],
    "Internacional — Impacto no Brasil": [
        "https://news.google.com/rss/search?q=Federal+Reserve+juros+EUA+impacto+emergentes+Brasil&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=China+economia+crescimento+importação+Brasil+commodities&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://news.google.com/rss/search?q=tarifas+Trump+comércio+internacional+dólar+real&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        "https://feeds.bbci.co.uk/news/business/rss.xml",
    ],
}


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
    texto = re.sub(r'The post .+', '', texto)  # remove rodapé de blogs
    texto = re.sub(r'\s+', ' ', texto).strip()
    # Google News não tem resumo real — descarta se for só um link
    if texto.startswith("http") or len(texto) < 30:
        return ""
    return texto[:220] + "..." if len(texto) > 220 else texto


def buscar_noticias(feeds, max_por_feed=5):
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
                if len(noticias) >= max_por_feed * len(feeds):
                    break
        except Exception:
            pass
    return noticias[:6]


def buscar_noticias_carteira(tickers):
    noticias = []
    for ticker in tickers:
        nome = NOMES.get(ticker, ticker)
        query = nome if nome != ticker else ticker
        url = f"https://news.google.com/rss/search?q={query}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
        try:
            d = feedparser.parse(url)
            for entry in d.entries[:10]:
                if not is_recente(entry):
                    continue
                titulo = entry.get("title", "").strip()
                link = entry.get("link", "")
                resumo = limpar_resumo(entry.get("summary", entry.get("description", "")))
                if titulo and link:
                    noticias.append((ticker, nome, titulo, link, resumo))
        except Exception:
            pass
    return noticias


def analisar_impacto(todas_noticias):
    """Cruza todas as manchetes com os ativos da carteira e detecta impacto."""
    todos_titulos = [t.lower() for t, _, _, _ in todas_noticias]
    impactos = []

    for ticker, keywords in KEYWORDS.items():
        nome = NOMES.get(ticker, ticker)
        manchetes_relevantes = []
        for titulo_lower in todos_titulos:
            if any(kw in titulo_lower for kw in keywords):
                manchetes_relevantes.append(titulo_lower)

        if not manchetes_relevantes:
            continue

        positivos = sum(1 for m in manchetes_relevantes if any(s in m for s in SINAIS_POSITIVOS))
        negativos = sum(1 for m in manchetes_relevantes if any(s in m for s in SINAIS_NEGATIVOS))

        if positivos > negativos:
            sinal = "positivo"
            cor = "#1a7f3c"
            icone = "&#9650;"  # seta para cima
        elif negativos > positivos:
            sinal = "negativo"
            cor = "#c0392b"
            icone = "&#9660;"  # seta para baixo
        else:
            sinal = "neutro"
            cor = "#888888"
            icone = "&#9654;"  # seta lateral

        impactos.append((ticker, nome, sinal, cor, icone, len(manchetes_relevantes)))

    return impactos


def gerar_html_analise(data_ref, todas_noticias, impactos):
    """Gera o e-mail de análise de impacto na carteira."""

    # Resumo macro: conta sinais do dia
    titulos_lower = [t.lower() for t, _, _, _ in todas_noticias]
    macro_positivos = sum(1 for t in titulos_lower if any(s in t for s in SINAIS_POSITIVOS))
    macro_negativos = sum(1 for t in titulos_lower if any(s in t for s in SINAIS_NEGATIVOS))
    total = macro_positivos + macro_negativos or 1
    humor = "POSITIVO" if macro_positivos > macro_negativos else ("NEGATIVO" if macro_negativos > macro_positivos else "NEUTRO")
    humor_cor = "#1a7f3c" if humor == "POSITIVO" else ("#c0392b" if humor == "NEGATIVO" else "#888")

    # Barras de progresso
    pct_pos = int(macro_positivos / total * 100)
    pct_neg = int(macro_negativos / total * 100)

    # Linhas de impacto por ativo
    linhas_ativos = ""
    for ticker, nome, sinal, cor, icone, qtd in impactos:
        acao = {
            "positivo": "Monitorar oportunidade de reforço de posição.",
            "negativo": "Atenção: avaliar se o risco justifica manutenção.",
            "neutro": "Sem sinal claro — acompanhar próximos dias.",
        }[sinal]
        linhas_ativos += f"""
        <tr>
          <td style="padding:10px 0; border-bottom:1px solid #f0f0f0;">
            <table width="100%" cellpadding="0" cellspacing="0">
              <tr>
                <td style="width:80px; font-weight:bold; font-size:13px; color:#333;">{ticker}</td>
                <td style="font-size:13px; color:#555;">{nome}</td>
                <td style="text-align:right; font-weight:bold; color:{cor}; font-size:13px;">{icone} {sinal.upper()}</td>
              </tr>
              <tr>
                <td colspan="3" style="font-size:12px; color:#777; padding-top:4px;">{acao} ({qtd} manchete{'s' if qtd > 1 else ''} relacionada{'s' if qtd > 1 else ''})</td>
              </tr>
            </table>
          </td>
        </tr>"""

    if not linhas_ativos:
        linhas_ativos = '<tr><td style="padding:10px 0; color:#999; font-size:13px;">Nenhum ativo com manchetes relevantes hoje.</td></tr>'

    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0; padding:0; background:#f5f5f5; font-family:Arial, sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f5f5f5; padding:20px 0;">
<tr><td align="center">
<table width="620" cellpadding="0" cellspacing="0" style="background:#ffffff; border-radius:8px; overflow:hidden;">

  <!-- Header -->
  <tr><td style="background:#1a3a5c; padding:24px 30px;">
    <h1 style="margin:0; color:#ffffff; font-size:22px;">Análise de Carteira</h1>
    <p style="margin:6px 0 0; color:#aac4e0; font-size:13px;">{data_ref} — Impacto das notícias nos seus investimentos</p>
  </td></tr>

  <!-- Humor do mercado -->
  <tr><td style="padding:24px 30px 10px;">
    <h2 style="margin:0 0 12px; font-size:15px; color:#333;">Humor do Mercado Hoje</h2>
    <table width="100%" cellpadding="0" cellspacing="0">
      <tr>
        <td style="font-size:13px; color:#555; padding-bottom:6px;">
          Sinal predominante: <strong style="color:{humor_cor};">{humor}</strong>
          &nbsp;({macro_positivos} positivos · {macro_negativos} negativos nas manchetes)
        </td>
      </tr>
      <tr>
        <td>
          <table width="100%" cellpadding="0" cellspacing="0" style="border-radius:4px; overflow:hidden; height:10px;">
            <tr>
              <td width="{pct_pos}%" style="background:#1a7f3c; height:10px;"></td>
              <td width="{pct_neg}%" style="background:#c0392b; height:10px;"></td>
              <td style="background:#e0e0e0; height:10px;"></td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </td></tr>

  <!-- Impacto por ativo -->
  <tr><td style="padding:16px 30px 10px;">
    <h2 style="margin:0 0 4px; font-size:15px; color:#333; border-left:4px solid #1a3a5c; padding-left:10px;">Impacto por Ativo</h2>
    <table width="100%" cellpadding="0" cellspacing="0">
      {linhas_ativos}
    </table>
  </td></tr>

  <!-- Aviso -->
  <tr><td style="padding:10px 30px 24px;">
    <p style="margin:0; font-size:11px; color:#aaa; font-style:italic;">
      Esta análise é gerada automaticamente com base em palavras-chave das manchetes do dia.
      Não constitui recomendação de investimento. Consulte seu assessor antes de tomar decisões.
    </p>
  </td></tr>

  <!-- Footer -->
  <tr><td style="background:#f8f8f8; padding:16px 30px; border-top:1px solid #eee;">
    <p style="margin:0; color:#aaa; font-size:11px; text-align:center;">
      Gerado automaticamente por Claude Code · {data_ref}
    </p>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>"""


def gerar_html_newsletter(data_ref, noticias_por_tema, noticias_carteira):
    secoes_html = ""
    for tema, noticias in noticias_por_tema.items():
        itens = ""
        for titulo, link, fonte, resumo in noticias:
            resumo_html = f'<br><span style="color:#666; font-size:12px;">{resumo}</span>' if resumo else ""
            itens += f"""
            <tr>
                <td style="padding:10px 0; border-bottom:1px solid #f0f0f0;">
                    <a href="{link}" style="color:#0066cc; text-decoration:none; font-size:14px; font-weight:500;">{titulo}</a>
                    {resumo_html}
                    <br><span style="color:#bbb; font-size:11px;">{fonte}</span>
                </td>
            </tr>"""
        secoes_html += f"""
        <tr><td style="padding:20px 0 10px;">
            <h2 style="margin:0; font-size:16px; color:#333; border-left:4px solid #0066cc; padding-left:10px;">{tema}</h2>
            <table width="100%" cellpadding="0" cellspacing="0">{itens}</table>
        </td></tr>"""

    carteira_itens = ""
    ticker_atual = None
    for ticker, nome, titulo, link, resumo in noticias_carteira:
        if ticker != ticker_atual:
            carteira_itens += f'<tr><td style="padding-top:12px; color:#555; font-size:13px; font-weight:bold;">{ticker} — {nome}</td></tr>'
            ticker_atual = ticker
        resumo_html = f'<br><span style="color:#666; font-size:12px;">{resumo}</span>' if resumo else ""
        carteira_itens += f"""
        <tr><td style="padding:6px 0 6px 12px; border-bottom:1px solid #f5f5f5;">
            <a href="{link}" style="color:#0066cc; text-decoration:none; font-size:13px;">{titulo}</a>
            {resumo_html}
        </td></tr>"""

    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0; padding:0; background:#f5f5f5; font-family:Arial, sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f5f5f5; padding:20px 0;">
<tr><td align="center">
<table width="620" cellpadding="0" cellspacing="0" style="background:#ffffff; border-radius:8px; overflow:hidden;">

  <tr><td style="background:#0066cc; padding:24px 30px;">
    <h1 style="margin:0; color:#ffffff; font-size:22px;">Newsletter do Rodrigo</h1>
    <p style="margin:6px 0 0; color:#cce0ff; font-size:13px;">Notícias de {data_ref}</p>
  </td></tr>

  <tr><td style="padding:20px 30px;">
    <table width="100%" cellpadding="0" cellspacing="0">
      {secoes_html}
    </table>
  </td></tr>

  <tr><td style="padding:0 30px 20px;">
    <h2 style="margin:0 0 10px; font-size:16px; color:#333; border-left:4px solid #ff6600; padding-left:10px;">Minha Carteira</h2>
    <table width="100%" cellpadding="0" cellspacing="0">
      {carteira_itens}
    </table>
  </td></tr>

  <tr><td style="background:#f8f8f8; padding:16px 30px; border-top:1px solid #eee;">
    <p style="margin:0; color:#aaa; font-size:11px; text-align:center;">
      Gerado automaticamente por Claude Code · {data_ref}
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
    data_hoje = hoje.strftime("%d/%m/%Y")

    print(f"[{data_hoje}] Buscando notícias de {data_ref}...")

    noticias_por_tema = {}
    for tema, feeds in FEEDS.items():
        noticias_por_tema[tema] = buscar_noticias(feeds)
        print(f"  {tema}: {len(noticias_por_tema[tema])} notícias")

    print("  Carteira de investimentos...")
    noticias_carteira = buscar_noticias_carteira(CARTEIRA)
    print(f"  Carteira: {len(noticias_carteira)} notícias")

    # E-mail 1: Newsletter
    html_news = gerar_html_newsletter(data_ref, noticias_por_tema, noticias_carteira)
    enviar_email(f"Newsletter — {data_ref}", html_news)
    print(f"  [1/2] Newsletter enviada")

    # E-mail 2: Análise de carteira
    todas_noticias = [n for lista in noticias_por_tema.values() for n in lista]
    impactos = analisar_impacto(todas_noticias)
    html_analise = gerar_html_analise(data_ref, todas_noticias, impactos)
    enviar_email(f"Análise de Carteira — {data_ref}", html_analise)
    print(f"  [2/2] Análise de carteira enviada")

    print(f"  Destinatários: {', '.join(EMAIL_DESTINATARIOS)}")


if __name__ == "__main__":
    main()
