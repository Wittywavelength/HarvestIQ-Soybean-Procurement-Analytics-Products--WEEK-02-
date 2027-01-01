CREATE TABLE farmers AS SELECT DISTINCT party_code FROM purchases_clean WHERE kind='Purchase';
CREATE TABLE buy_points AS SELECT DISTINCT market FROM purchases_clean WHERE kind='Purchase';
CREATE TABLE calendar AS SELECT DISTINCT txn_date AS day, date_trunc('week',txn_date) AS week FROM purchases_clean;

-- one row per purchase; every measure is computed here only
CREATE TABLE measures AS
WITH b AS (
  SELECT p.*, date_trunc('week',txn_date) AS week,
         CASE WHEN market='Plant gate' THEN 'Gate' WHEN market LIKE '%mandi' THEN 'Mandi' ELSE 'Unknown' END AS channel,
         qty_qtl*(1-deduction_pct/100.0) AS std_qtl
  FROM purchases_clean p WHERE kind='Purchase'),
s AS (SELECT b.*, amount/NULLIF(std_qtl,0) AS std_price FROM b)
SELECT s.*,
  CASE channel WHEN 'Gate' THEN std_price
               WHEN 'Mandi' THEN std_price*(1+c.fee) + c.transport*qty_qtl/std_qtl END AS landed_cost,
  CASE WHEN NOT is_black THEN std_price - i.modal END AS vs_indore_modal,
  CASE WHEN NOT is_black THEN rate_qtl < c.msp END AS below_msp,
  date_diff('day',txn_date,pay_date) AS days_to_pay
FROM s JOIN costs c USING (source_file, source_row)
LEFT JOIN public_prices i ON i.day=s.txn_date AND i.market='Indore';

CREATE TABLE weekly AS
SELECT week, channel, sum(landed_cost*std_qtl)/sum(std_qtl) FILTER (WHERE landed_cost IS NOT NULL) AS landed_cost,
       avg(moisture_pct) AS moisture, avg(fm_pct) AS foreign_matter, count(*) AS purchases
FROM measures WHERE NOT is_black AND channel<>'Unknown' GROUP BY ALL ORDER BY ALL;
