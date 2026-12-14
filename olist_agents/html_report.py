from __future__ import annotations

from datetime import date
from html import escape
from pathlib import Path

from .orchestrator import OrchestrationResult


def _text(value: object) -> str:
    return escape(str(value), quote=True)


def _empty_state(message: str) -> str:
    return f'<p class="empty">{_text(message)}</p>'


def _render_reviews(result: OrchestrationResult) -> str:
    if not result.review_insights:
        return _empty_state("Nenhuma avaliação analisada.")

    causes = {"logistics": "Logística", "product": "Produto", "other": "Outro"}
    rows = []
    for insight in result.review_insights:
        cause = causes.get(insight.cause, insight.cause)
        comment = "Comentário disponível" if insight.has_comment else "Sem comentário"
        rows.append(
            "<tr>"
            f"<td>{_text(insight.order_id)}</td>"
            f'<td><span class="score">{insight.score}<small>/5</small></span></td>'
            f'<td><span class="tag">{_text(cause)}</span></td>'
            f"<td>{_text(comment)}</td>"
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table><thead><tr>'
        "<th>Pedido</th><th>Nota</th><th>Categoria</th><th>Comentário</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _render_logistics(result: OrchestrationResult) -> str:
    if not result.logistics_risks:
        return _empty_state("Nenhum pedido sinalizado.")

    levels = {
        "high": ("Alto", "high"),
        "medium": ("Médio", "medium"),
        "low": ("Baixo", "low"),
    }
    cards = []
    for risk in result.logistics_risks:
        level, level_class = levels.get(
            risk.level.lower(), (risk.level, "neutral")
        )
        reasons = "".join(f"<li>{_text(reason)}</li>" for reason in risk.reasons)
        approval = (
            '<p class="notice">Requer aprovação humana</p>'
            if risk.requires_human_approval
            else ""
        )
        cards.append(
            f'<article class="item-card risk-{level_class}">'
            '<div class="item-heading">'
            f"<div><span class=\"eyebrow\">PEDIDO</span><h3>{_text(risk.order_id)}</h3></div>"
            f'<span class="badge badge-{level_class}">Risco {_text(level)}</span>'
            "</div>"
            f'<p class="muted">Cliente {_text(risk.customer_id)} '
            f"&middot; Vendedor {_text(risk.seller_id)} "
            f"&middot; {_text(risk.customer_state)}</p>"
            f"<ul>{reasons}</ul>"
            f'<p class="recommendation"><strong>Proximo passo</strong><br>'
            f"{_text(risk.recommended_action)}</p>"
            f"{approval}</article>"
        )
    return "".join(cards)


def _render_support(result: OrchestrationResult) -> str:
    if not result.support_drafts:
        return _empty_state("Nenhum rascunho necessario.")

    cards = []
    for draft in result.support_drafts:
        status = "Escalado" if draft.escalated else "Pronto para revisao"
        badge_class = "badge-warning" if draft.escalated else "badge-success"
        escalation = (
            f'<p class="muted">Motivo do escalonamento: '
            f"{_text(draft.escalation_reason)}</p>"
            if draft.escalation_reason
            else ""
        )
        cards.append(
            '<article class="item-card">'
            '<div class="item-heading">'
            f"<h3>Pedido {_text(draft.order_id)}</h3>"
            f'<span class="badge {badge_class}">{_text(status)}</span>'
            "</div>"
            f'<blockquote>{_text(draft.message)}</blockquote>'
            f"{escalation}"
            '<p class="notice">Rascunho nao enviado</p>'
            "</article>"
        )
    return "".join(cards)


def _render_retention(result: OrchestrationResult) -> str:
    if not result.retention_recommendations:
        return _empty_state("Nenhuma recomendação nesta análise.")

    cards = []
    for recommendation in result.retention_recommendations:
        status = "Elegível" if recommendation.eligible else "Não elegível"
        badge_class = "badge-success" if recommendation.eligible else "badge-neutral"
        suggestion = (
            f'<p class="recommendation"><strong>Sugestao</strong><br>'
            f"{_text(recommendation.recommendation)}</p>"
            if recommendation.recommendation
            else ""
        )
        approval = (
            '<p class="notice">Sujeito à aprovação de Marketing; campanha não enviada</p>'
            if recommendation.requires_marketing_approval
            else ""
        )
        cards.append(
            '<article class="item-card">'
            '<div class="item-heading">'
            f"<h3>Cliente {_text(recommendation.customer_id)}</h3>"
            f'<span class="badge {badge_class}">{_text(status)}</span>'
            "</div>"
            f'<p class="muted">{_text(recommendation.reason)}</p>'
            f"{suggestion}{approval}</article>"
        )
    return "".join(cards)


def _render_sellers(result: OrchestrationResult) -> str:
    if not result.seller_quality_signals:
        return _empty_state("Nenhum sinal identificado.")

    cards = []
    for signal in result.seller_quality_signals:
        average_score = (
            f"{signal.average_score:.1f}/5"
            if signal.average_score is not None
            else "Sem dados"
        )
        negative_rate = (
            f"{signal.negative_review_rate:.0%}"
            if signal.negative_review_rate is not None
            else "Sem dados"
        )
        late_rate = (
            f"{signal.late_shipping_rate:.0%}"
            if signal.late_shipping_rate is not None
            else "Sem dados"
        )
        review_notice = (
            '<p class="notice">Revisão humana necessária; nenhuma sanção aplicada</p>'
            if signal.requires_human_review
            else ""
        )
        cards.append(
            '<article class="item-card">'
            f"<h3>Vendedor {_text(signal.seller_id)}</h3>"
            '<div class="seller-metrics">'
            f'<div><span>Nota media</span><strong>{_text(average_score)}</strong></div>'
            f'<div><span>Avaliações negativas</span><strong>{_text(negative_rate)}</strong></div>'
            f'<div><span>Envios atrasados</span><strong>{_text(late_rate)}</strong></div>'
            f'<div><span>Comentários logísticos</span>'
            f"<strong>{signal.logistics_review_count}</strong></div>"
            "</div>"
            f'<p class="recommendation"><strong>Recomendacao</strong><br>'
            f"{_text(signal.recommendation)}</p>"
            f"{review_notice}</article>"
        )
    return "".join(cards)


def render_html_report(
    result: OrchestrationResult,
    as_of: date,
    order_count: int,
    review_count: int,
) -> str:
    eligible_count = sum(
        recommendation.eligible
        for recommendation in result.retention_recommendations
    )
    sections = (
        (        "Avaliações analisadas", len(result.review_insights), _render_reviews(result)),
        ("Alertas logísticos", len(result.logistics_risks), _render_logistics(result)),
        ("Atendimento - rascunhos", len(result.support_drafts), _render_support(result)),
        (
            "Retenção - recomendações",
            len(result.retention_recommendations),
            _render_retention(result),
        ),
        (
            "Qualidade de vendedores",
            len(result.seller_quality_signals),
            _render_sellers(result),
        ),
    )
    section_html = "".join(
        f'<section class="panel"><div class="section-heading">'
        f"<div><span class=\"eyebrow\">ANÁLISE</span><h2>{_text(title)}</h2></div>"
        f'<span class="count">{count}</span></div>{content}</section>'
        for title, count, content in sections
    )
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>Painel Olist - Relatório de operações</title>
  <style>
    :root {{
      font-family: Inter, "Segoe UI", Arial, sans-serif;
      color: #172b3a;
      background: #f3f6f8;
      font-synthesis: none;
      text-rendering: optimizeLegibility;
      --muted: #647789;
      --line: #e3eaf0;
      --green: #0c8b72;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; min-width: 320px; }}
    .shell {{ width: min(1120px, calc(100% - 40px)); margin: 38px auto; }}
    .hero {{
      position: relative; overflow: hidden; padding: 34px 38px; border-radius: 22px;
      color: white; background: linear-gradient(120deg, #123b50, #087a70);
      box-shadow: 0 16px 38px #123b5026;
    }}
    .hero::after {{
      content: ""; position: absolute; width: 250px; height: 250px; right: -80px; top: -110px;
      border: 1px solid #ffffff30; border-radius: 50%;
      box-shadow: 0 0 0 28px #ffffff0d, 0 0 0 58px #ffffff0a;
    }}
    .brand {{ color: #a8e6d5; font-size: 12px; font-weight: 800; letter-spacing: .16em; }}
    h1 {{ margin: 12px 0 6px; font-size: clamp(28px, 4vw, 42px); letter-spacing: -.04em; }}
    .hero p {{ margin: 0; color: #d3e8e7; }}
    .date {{ position: absolute; right: 34px; bottom: 30px; color: #e4f6ef; font-size: 14px; }}
    .stats {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 20px 0; }}
    .stat {{
      padding: 20px; border: 1px solid var(--line); border-radius: 15px;
      background: white; box-shadow: 0 4px 14px #18394b08;
    }}
    .stat span {{ display: block; color: var(--muted); font-size: 13px; }}
    .stat strong {{ display: block; margin-top: 8px; font-size: 29px; letter-spacing: -.04em; }}
    .stat.alert strong {{ color: #c4483c; }}
    .stat.good strong {{ color: var(--green); }}
    .notice-bar {{
      margin: 0 0 20px; padding: 12px 16px; border: 1px solid #d5e7df;
      border-radius: 11px; color: #32604c; background: #edf7f1; font-size: 13px;
    }}
    .sections {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }}
    .panel {{
      min-width: 0; padding: 23px; border: 1px solid var(--line);
      border-radius: 17px; background: white; box-shadow: 0 4px 14px #18394b08;
    }}
    .section-heading, .item-heading {{
      display: flex; align-items: center; justify-content: space-between; gap: 12px;
    }}
    .section-heading {{ margin-bottom: 17px; }}
    .eyebrow {{ color: #8293a1; font-size: 10px; font-weight: 800; letter-spacing: .14em; }}
    h2 {{ margin: 5px 0 0; font-size: 18px; letter-spacing: -.02em; }}
    h3 {{ margin: 2px 0 0; font-size: 15px; }}
    .count {{
      display: grid; width: 30px; height: 30px; place-items: center;
      border-radius: 10px; color: #176957; background: #e9f5f0;
      font-size: 13px; font-weight: 800;
    }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; text-align: left; font-size: 13px; }}
    th {{ padding: 10px 8px; color: var(--muted); font-size: 11px; font-weight: 700; }}
    td {{ padding: 12px 8px; border-top: 1px solid #edf1f4; }}
    .score {{ color: #172b3a; font-size: 15px; font-weight: 800; }}
    .score small {{ color: var(--muted); font-size: 11px; }}
    .tag, .badge {{
      display: inline-flex; align-items: center; padding: 6px 9px;
      border-radius: 99px; font-size: 11px; font-weight: 750; white-space: nowrap;
    }}
    .tag, .badge-neutral {{ color: #526576; background: #eef2f5; }}
    .badge-high, .badge-warning {{ color: #a33b34; background: #fff0ed; }}
    .badge-medium {{ color: #966018; background: #fff6e3; }}
    .badge-low, .badge-success {{ color: #187455; background: #e9f7ef; }}
    .item-card {{
      margin-top: 11px; padding: 15px; border: 1px solid #e8edf1;
      border-radius: 12px; background: #fff;
    }}
    .risk-high {{ border-left: 3px solid #d35c50; }}
    .risk-medium {{ border-left: 3px solid #d69a36; }}
    .risk-low {{ border-left: 3px solid #3d9b75; }}
    .muted, .empty {{ color: var(--muted); font-size: 13px; line-height: 1.55; }}
    .muted {{ margin: 8px 0; }}
    ul {{ margin: 10px 0; padding-left: 19px; color: #344b5b; font-size: 13px; line-height: 1.65; }}
    .recommendation {{ margin: 12px 0 0; color: #344b5b; font-size: 13px; line-height: 1.55; }}
    .notice {{ margin: 12px 0 0; color: #966018; font-size: 12px; font-weight: 700; }}
    blockquote {{
      margin: 12px 0 6px; padding: 12px 14px; border-left: 3px solid #9ccbb9;
      border-radius: 0 8px 8px 0; color: #344b5b; background: #f5faf7;
      font-size: 13px; line-height: 1.6;
    }}
    .seller-metrics {{
      display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px;
      margin-top: 13px; padding: 12px; border-radius: 10px; background: #f5f8fa;
    }}
    .seller-metrics span {{ display: block; color: var(--muted); font-size: 11px; }}
    .seller-metrics strong {{ display: block; margin-top: 4px; font-size: 14px; }}
    .empty {{ margin: 0; padding: 16px; border-radius: 10px; background: #f6f8fa; }}
    footer {{ padding: 20px 0 4px; color: #83929e; font-size: 12px; text-align: center; }}
    @media (max-width: 760px) {{
      .shell {{ width: min(100% - 24px, 600px); margin: 16px auto; }}
      .hero {{ padding: 26px 23px 60px; }}
      .date {{ right: 23px; bottom: 22px; }}
      .stats {{ grid-template-columns: repeat(2, 1fr); gap: 10px; }}
      .stat {{ padding: 15px; }}
      .sections {{ grid-template-columns: 1fr; gap: 12px; }}
      .panel {{ padding: 18px; }}
    }}
  </style>
</head>
<body>
  <main class="shell">
    <header class="hero">
      <div class="brand">OLIST / OPERAÇÕES</div>
      <h1>Painel de operações</h1>
      <p>Resumo dos agentes de atendimento, logística e experiência do cliente.</p>
      <div class="date">Análise de {_text(as_of.strftime("%d/%m/%Y"))}</div>
    </header>
    <section class="stats" aria-label="Resumo">
      <article class="stat"><span>Pedidos analisados</span><strong>{order_count}</strong></article>
      <article class="stat"><span>Avaliações analisadas</span><strong>{review_count}</strong></article>
      <article class="stat alert"><span>Alertas logísticos</span><strong>{len(result.logistics_risks)}</strong></article>
      <article class="stat good"><span>Clientes elegíveis à retenção</span><strong>{eligible_count}</strong></article>
    </section>
    <p class="notice-bar">Demonstração com dados de exemplo. Nenhuma mensagem foi enviada ou pedido alterado.</p>
    <div class="sections">
      {section_html}
    </div>
    <footer>Recomendações automatizadas exigem revisão humana antes de qualquer ação.</footer>
  </main>
</body>
</html>
"""


def write_html_report(
    result: OrchestrationResult,
    as_of: date,
    order_count: int,
    review_count: int,
    output_path: Path,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        render_html_report(result, as_of, order_count, review_count),
        encoding="utf-8",
    )
    return output_path
