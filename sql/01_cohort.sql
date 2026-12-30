-- Cohort de retenção (SQLite): coorte = mês da primeira compra entregue
-- com pagamento; idade = meses entre a coorte e cada compra seguinte.
-- Retorna clientes ativos por (coorte, idade). A retenção % é
-- ativos / tamanho da coorte (idade 0), calculada no Pandas e conferida
-- contra esta consulta.
WITH compras AS (
  SELECT
    customer_unique_id,
    strftime('%Y-%m', order_purchase_timestamp) AS mes_compra
  FROM pedidos
),
primeira AS (
  SELECT customer_unique_id, MIN(mes_compra) AS coorte
  FROM compras
  GROUP BY customer_unique_id
)
SELECT
  p.coorte AS coorte,
  (CAST(strftime('%Y', c.mes_compra || '-01') AS INTEGER)
     - CAST(strftime('%Y', p.coorte || '-01') AS INTEGER)) * 12
  + (CAST(strftime('%m', c.mes_compra || '-01') AS INTEGER)
     - CAST(strftime('%m', p.coorte || '-01') AS INTEGER)) AS idade_meses,
  COUNT(DISTINCT c.customer_unique_id) AS clientes_ativos
FROM compras c
JOIN primeira p ON p.customer_unique_id = c.customer_unique_id
GROUP BY p.coorte, idade_meses
ORDER BY p.coorte, idade_meses;
