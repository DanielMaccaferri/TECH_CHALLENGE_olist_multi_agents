from __future__ import annotations

from collections import Counter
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


def _render_academic_rationales() -> str:
    rationales = (
        (
            "Reviews e voz do cliente",
            "Classificar comentários em temas transforma um sinal qualitativo em "
            "informação estruturada para discussão operacional. No Tech Challenge, "
            "isso demonstra uma etapa interpretável de triagem; as regras simples "
            "servem como baseline auditável, não como compreensão automática "
            "completa do texto.",
        ),
        (
            "Logística e priorização",
            "Comparar limites e datas previstas com uma data de referência ajuda a "
            "priorizar pedidos que merecem verificação. A regra é reproduzível e "
            "explicável, mas identifica condições explícitas: não é previsão "
            "estatística de atraso.",
        ),
        (
            "Atendimento assistido",
            "Preparar rascunhos factuais ilustra como reduzir trabalho repetitivo "
            "sem retirar a decisão do atendente. Não enviar automaticamente e "
            "escalar casos sensíveis reduz o risco de comunicar informação "
            "incorreta ou inadequada.",
        ),
        (
            "Retenção responsável",
            "Verificar recência da compra e estado conhecido da experiência antes "
            "de recomendar contato conecta o objetivo de retenção à proteção da "
            "confiança do cliente. Bloquear experiências não resolvidas e exigir "
            "aprovação de Marketing explicita esse equilíbrio.",
        ),
        (
            "Qualidade de vendedores",
            "Combinar avaliações e sinais de atraso pode orientar investigação e "
            "apoio a vendedores. Como percentuais em amostras pequenas são "
            "instáveis, os indicadores são exploratórios e não justificam "
            "sanções automatizadas.",
        ),
        (
            "Orquestração multiagente",
            "Separar classificação, logística, atendimento, retenção e qualidade "
            "em componentes com saídas definidas torna o fluxo do desafio "
            "observável e testável. A orquestração demonstra colaboração entre "
            "responsabilidades sem conceder autonomia para executar ações.",
        ),
        (
            "Reprodutibilidade e validação",
            "Fixar a data de análise (`as_of`) permite repetir a avaliação nas "
            "mesmas condições; testes unitários verificam contratos e casos "
            "importantes. Isso apoia a avaliação acadêmica do protótipo, mas não "
            "substitui validação com dados reais e métricas previamente definidas.",
        ),
        (
            "Ética, privacidade e governança",
            "A demonstração não envia mensagens nem altera pedidos e mantém "
            "aprovação humana em decisões relevantes. Uma integração real "
            "exigiria finalidade e base legal documentadas, minimização de dados, "
            "controles de acesso, auditoria e revisão de conformidade com a LGPD.",
        ),
    )
    cards = "".join(
        '<article class="rationale-card">'
        '<div class="rationale-top">'
        '<span class="eyebrow">TECH CHALLENGE OLIST</span>'
        '<span class="importance">Alta relevância</span>'
        "</div>"
        f"<h3>{_text(title)}</h3>"
        f"<p>{_text(explanation)}</p>"
        "</article>"
        for title, explanation in rationales
    )
    return (
        '<section class="panel academic-panel" aria-labelledby="academic-title">'
        '<div class="section-heading">'
        '<div><span class="eyebrow">CONTEXTO E JUSTIFICATIVA</span>'
        '<h2 id="academic-title">Fundamentação acadêmica do Tech Challenge</h2></div>'
        "</div>"
        '<p class="academic-intro">No contexto do Tech Challenge, os módulos '
        "investigam como sinais operacionais podem ser organizados em um fluxo "
        "multiagente explicável, testável e supervisionado por pessoas. As "
        "justificativas abaixo fundamentam a relevância do desenho proposto; "
        "não representam resultados empíricos.</p>"
        f'<div class="rationale-grid">{cards}</div>'
        '<p class="scope-note"><strong>Limite metodológico:</strong> os registros '
        "e resultados apresentados são exemplos demonstrativos. As justificativas "
        "são argumentos de desenho, não evidência de eficácia, causalidade ou "
        "desempenho real da Olist. Conclusões acadêmicas sobre impacto exigem "
        "dados autorizados, amostra adequada, métricas definidas e avaliação "
        "humana.</p>"
        "</section>"
    )


def _render_agent_flow(result: OrchestrationResult) -> str:
    cause_labels = {
        "logistics": "logística",
        "product": "produto",
        "seller": "vendedor",
        "service": "atendimento",
        "payment": "pagamento",
        "other": "outro",
    }
    cause_counts = Counter(insight.cause for insight in result.review_insights)
    review_result = (
        f"{len(result.review_insights)} avaliação(ões) classificada(s): "
        + (
            ", ".join(
                f"{cause_counts[cause]} de {cause_labels.get(cause, cause)}"
                for cause in sorted(cause_counts)
            )
            if cause_counts
            else "nenhuma classificação"
        )
    )

    level_labels = {"high": "alto", "medium": "médio", "low": "baixo"}
    risk_result = (
        ", ".join(
            f"{risk.order_id} ({level_labels.get(risk.level.lower(), risk.level)})"
            for risk in result.logistics_risks
        )
        if result.logistics_risks
        else "nenhum pedido sinalizado"
    )
    support_escalations = sum(draft.escalated for draft in result.support_drafts)
    support_result = (
        f"{len(result.support_drafts)} rascunho(s), "
        f"{support_escalations} escalado(s), "
        f"{sum(draft.sent for draft in result.support_drafts)} enviado(s)"
    )
    eligible_customers = [
        recommendation.customer_id
        for recommendation in result.retention_recommendations
        if recommendation.eligible
    ]
    retention_result = (
        f"{len(eligible_customers)} de {len(result.retention_recommendations)} "
        "cliente(s) elegível(is)"
        + (
            f": {', '.join(eligible_customers)}"
            if eligible_customers
            else "; nenhuma campanha enviada"
        )
    )
    seller_result = (
        ", ".join(signal.seller_id for signal in result.seller_quality_signals)
        if result.seller_quality_signals
        else "nenhum sinal retornado; etapa opcional"
    )

    steps = (
        (
            "01",
            "ReviewsAgent",
            "Percorre cada comentário, normaliza o texto e procura termos-chave "
            "para classificar a causa. Gera um insight com categoria, nota e "
            "presença de comentário; não interpreta contexto além dessas regras.",
            review_result,
        ),
        (
            "02",
            "LogisticsAgent",
            "Compara limite de postagem e previsão de entrega com a data `as_of`. "
            "Marca risco alto quando um prazo já passou e médio quando vence em "
            "até 24 horas. Usa também a contagem de comentários logísticos por "
            "estado recebida do orquestrador.",
            risk_result,
        ),
        (
            "03",
            "SupportAgent",
            "É chamado apenas para pedidos sinalizados pela etapa logística. "
            "Redige uma resposta com fatos do pedido; dados insuficientes ou "
            "previsão vencida são escalados; solicitações sensíveis ou "
            "financeiras também iriam para atendimento humano. O agente não "
            "envia a mensagem.",
            support_result,
        ),
        (
            "04",
            "RetentionAgent",
            "Recebe os perfis de clientes e bloqueia quem tem pedido em risco. "
            "Verifica opt-out, experiência boa/resolvida, compra única e janela "
            "de 30 dias antes de recomendar contato; qualquer campanha depende "
            "de Marketing.",
            retention_result,
        ),
        (
            "05",
            "SellerQualityAgent (opcional)",
            "Agrupa pedidos e avaliações por vendedor e combina nota média, "
            "proporção de notas até 2 e proporção de envios atrasados. Emite um "
            "sinal quando a média é menor que 3,5 ou a proporção negativa supera "
            "25%; recomenda revisão humana, nunca sanção automática.",
            seller_result,
        ),
    )
    cards = "".join(
        '<article class="agent-step">'
        '<div class="agent-step-heading">'
        f'<span class="step-number">{_text(number)}</span>'
        f"<h3>{_text(agent)}</h3>"
        "</div>"
        f'<p class="agent-action"><strong>Como agiu</strong><br>{_text(action)}</p>'
        f'<p class="agent-outcome"><strong>Resultado nesta execução</strong><br>'
        f"{_text(outcome)}</p>"
        "</article>"
        for number, agent, action, outcome in steps
    )
    return (
        '<section class="panel agent-flow-panel" aria-labelledby="agent-flow-title">'
        '<div class="section-heading">'
        '<div><span class="eyebrow">PIPELINE EXECUTADO</span>'
        '<h2 id="agent-flow-title">Quais agentes atuaram em cada etapa</h2></div>'
        "</div>"
        '<p class="academic-intro"><strong>OlistOrchestrator</strong> coordena o '
        "pipeline: envia as avaliações ao ReviewsAgent, passa os insights e "
        "contagens por estado à logística, encaminha riscos ao atendimento e "
        "bloqueia esses clientes na retenção. Por fim, chama o agente opcional "
        "de vendedores quando habilitado.</p>"
        f'<div class="agent-step-grid">{cards}</div>'
        "</section>"
    )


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
        (
            "Avaliações analisadas",
            len(result.review_insights),
            _render_reviews(result),
        ),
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
    .academic-panel {{ margin: 0 0 20px; }}
    .academic-intro {{ max-width: 860px; color: #526576; font-size: 14px; line-height: 1.65; }}
    .rationale-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
    .rationale-card {{ padding: 16px; border: 1px solid #e8edf1; border-radius: 12px; }}
    .rationale-top {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
    .importance {{ color: #176957; background: #e9f5f0; border-radius: 99px; padding: 5px 8px; font-size: 10px; font-weight: 800; white-space: nowrap; }}
    .rationale-card h3 {{ margin: 12px 0 7px; }}
    .rationale-card p {{ margin: 0; color: #526576; font-size: 13px; line-height: 1.6; }}
    .scope-note {{ margin: 16px 0 0; padding: 13px 15px; border-left: 3px solid #d69a36; border-radius: 0 9px 9px 0; color: #654e2d; background: #fff8e9; font-size: 12px; line-height: 1.6; }}
    .agent-flow-panel {{ margin: 0 0 20px; }}
    .agent-step-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
    .agent-step {{ padding: 16px; border: 1px solid #e8edf1; border-radius: 12px; }}
    .agent-step-heading {{ display: flex; align-items: center; gap: 10px; }}
    .agent-step-heading h3 {{ overflow-wrap: anywhere; }}
    .step-number {{ display: grid; width: 30px; height: 30px; flex: 0 0 30px; place-items: center; border-radius: 9px; color: #176957; background: #e9f5f0; font-size: 11px; font-weight: 800; }}
    .agent-action, .agent-outcome {{ margin: 12px 0 0; color: #526576; font-size: 13px; line-height: 1.6; }}
    .agent-outcome {{ padding: 10px; border-radius: 8px; background: #f5f8fa; }}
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
      .rationale-grid {{ grid-template-columns: 1fr; }}
      .agent-step-grid {{ grid-template-columns: 1fr; }}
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
    {_render_academic_rationales()}
    {_render_agent_flow(result)}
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
