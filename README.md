# Olist Multi-Agent Framework

MVP independente baseado no documento **“Mapa de Agentes de IA – Olist (Esboço inicial) (1)”**.
O framework usa regras transparentes e dados de exemplo: não chama modelos externos,
não envia mensagens e não altera pedidos. A ideia é validar os contratos e a colaboração
entre agentes antes de conectar dados atuais ou serviços da Olist.

## Agentes e limites

| Onda | Agente | Responsabilidade | Limite de autonomia |
|---|---|---|---|
| 1 | Reviews | Classifica causas em comentários e produz evidências estruturadas. | Classifica; equipes decidem. |
| 1 | Logística | Sinaliza pedidos em risco com base em datas do pedido. | Recomenda; mudanças de prazo/transportadora exigem aprovação humana. |
| 1 | Atendimento | Prepara rascunhos factuais de status para pedidos sinalizados. | Não envia; cancelamento, reembolso, casos sensíveis ou fatos insuficientes são escalados. |
| 2 | Retenção | Recomenda abordagem a clientes elegíveis na janela de 30 dias. | Não envia campanhas; exige aprovação de Marketing e bloqueia problemas não resolvidos. |
| 3 (opcional) | Qualidade de Vendedores | Identifica sinais de qualidade e recomenda acompanhamento. | Não aplica sanções; revisão humana obrigatória. |

O fluxo integra Reviews → Logística/Vendedores, Logística → Atendimento e
Atendimento/Logística → Retenção. A retenção também pode receber o estado da experiência
do cliente (boa, resolvida ou não resolvida).

## Requisitos

- Python 3.10 ou superior
- Nenhuma dependência externa

## Executar

Na pasta `olist_multi_agents`:

```powershell
python -m olist_agents.demo
python -m unittest discover -s tests -v
```

O exemplo imprime classificações, riscos, rascunhos e recomendações e gera
`olist_report.html` na raiz do projeto para visualizar o resultado no navegador;
o relatório também apresenta a justificativa acadêmica de cada módulo no contexto
do Tech Challenge e delimita os resultados como demonstrativos. A demo não executa
ações.
O agente opcional de qualidade de vendedores pode ser ativado passando
`include_seller_quality=True` ao `OlistOrchestrator`.

## Publicar o relatório com Tomcat (Render Free)

O `Dockerfile` empacota o relatório estático em Apache Tomcat e escuta na porta
`10000`, esperada pelo Render. O `render.yaml` configura o serviço e o plano Free.
Para publicar:

1. Execute a demo para gerar/atualizar `olist_report.html`.
2. Envie para o GitHub `render.yaml`, `Dockerfile`, `.dockerignore`,
   `tomcat/server.xml` e `olist_report.html`.
3. No Render, escolha **New > Blueprint**, conecte o repositório
   `DanielMaccaferri/TECH_CHALLENGE_olist_multi_agents` e selecione o Blueprint.
4. Revise e aplique a configuração. O Render fará o deploy e fornecerá uma URL
   pública `*.onrender.com` com HTTPS.

O plano Free é adequado para demonstrações, não produção: a aplicação suspende
após 15 minutos sem tráfego e pode levar cerca de um minuto para voltar na próxima
visita. Limites de uso e disponibilidade são definidos pelo Render.

## Integração

O ponto de entrada é `OlistOrchestrator.run(...)`. Forneça registros `Review`, `Order` e
`CustomerProfile`, com datas e estados validados pela fonte atual. O documento usa dados
de 2016–2018 e métricas ilustrativas; este MVP não os trata como dados atuais, metas ou
previsões. Antes de produção, valide a atualidade, qualidade, finalidade e base legal dos
dados sob a LGPD; conecte políticas aprovadas para respostas e estabeleça autenticação,
autorização, auditoria, retenção e observabilidade.

## Limitações do protótipo

- A classificação de comentários e os limiares de vendedor são regras simples, não ML.
- O risco logístico considera datas explícitas; não estima atrasos com sazonalidade ou
  modelos históricos.
- O framework não acessa dados pessoais diretamente nem contém políticas comerciais.
- `as_of` é obrigatório para tornar avaliações de prazo reprodutíveis.
