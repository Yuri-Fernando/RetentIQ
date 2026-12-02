-- RetentIQ FP&A — warehouse financeiro (SQLite; SQL portável para PostgreSQL salvo triggers).
-- Regra de segregação: TODA tabela de dimensão/fato/snapshot tem case_id; nenhuma view soma casos.
-- Dinheiro em centavos inteiros (INTEGER). Nulo = indisponível (nunca zero).

CREATE TABLE IF NOT EXISTS dim_case (
    case_id      TEXT NOT NULL PRIMARY KEY,
    label        TEXT NOT NULL,
    currency     TEXT NOT NULL CHECK (length(currency) = 3),
    base_origin  TEXT NOT NULL CHECK (base_origin IN ('real_observed', 'derived_real', 'synthetic', 'derived_mixed', 'unavailable')),
    notes        TEXT
);

CREATE TABLE IF NOT EXISTS dim_source (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    source_id    TEXT NOT NULL,
    url          TEXT,
    license      TEXT,
    status       TEXT NOT NULL,
    fetched_at   TEXT,
    manifest_json TEXT,
    PRIMARY KEY (case_id, source_id)
);

CREATE TABLE IF NOT EXISTS dim_metric_provenance (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    metric       TEXT NOT NULL,
    origin       TEXT NOT NULL CHECK (origin IN ('real_observed', 'derived_real', 'synthetic', 'derived_mixed', 'unavailable')),
    inputs       TEXT,
    note         TEXT,
    PRIMARY KEY (case_id, metric)
);

CREATE TABLE IF NOT EXISTS dim_account (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    template_id  TEXT NOT NULL,
    code         TEXT NOT NULL,
    name         TEXT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('leaf', 'group', 'subtotal')),
    parent_code  TEXT,
    components   TEXT,
    sort_order   INTEGER NOT NULL,
    na_reason    TEXT,
    PRIMARY KEY (case_id, code)
);

CREATE TABLE IF NOT EXISTS dim_product (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    product_key  TEXT NOT NULL,
    sku_name     TEXT,
    category     TEXT NOT NULL,
    brand        TEXT,
    launch_period TEXT,
    discontinued_period TEXT,
    PRIMARY KEY (case_id, product_key)
);

CREATE TABLE IF NOT EXISTS dim_store (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    store_key    TEXT NOT NULL,
    store_name   TEXT NOT NULL,
    uf           TEXT,
    region       TEXT,
    store_type   TEXT NOT NULL,
    PRIMARY KEY (case_id, store_key)
);

CREATE TABLE IF NOT EXISTS fact_retail_sales (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    period       TEXT NOT NULL CHECK (length(period) = 7),
    product_key  TEXT NOT NULL,
    category     TEXT NOT NULL,
    store_key    TEXT NOT NULL,
    channel_key  TEXT NOT NULL,
    campaign_key TEXT,
    qty          INTEGER NOT NULL CHECK (qty >= 0),
    returned_qty INTEGER NOT NULL CHECK (returned_qty >= 0 AND returned_qty <= qty),
    gross_cents  INTEGER NOT NULL CHECK (gross_cents >= 0),
    discount_cents INTEGER NOT NULL CHECK (discount_cents >= 0),
    return_cents INTEGER NOT NULL CHECK (return_cents >= 0),
    tax_cents    INTEGER NOT NULL CHECK (tax_cents >= 0),
    net_cents    INTEGER NOT NULL,
    cogs_cents   INTEGER NOT NULL CHECK (cogs_cents >= 0),
    freight_cents INTEGER NOT NULL,
    payment_fee_cents INTEGER NOT NULL,
    commission_cents INTEGER NOT NULL,
    stockout_flag INTEGER NOT NULL DEFAULT 0,
    CHECK (net_cents = gross_cents - discount_cents - return_cents - tax_cents),
    PRIMARY KEY (case_id, period, product_key, store_key, channel_key)
);

CREATE TABLE IF NOT EXISTS fact_opex (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    period       TEXT NOT NULL,
    cc_key       TEXT NOT NULL,
    account_code TEXT NOT NULL,
    account_name TEXT NOT NULL,
    store_key    TEXT,
    nature       TEXT NOT NULL CHECK (nature IN ('fixo', 'variavel')),
    amount_cents INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_gl (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    entry_id     TEXT NOT NULL,
    line_no      INTEGER NOT NULL,
    period       TEXT NOT NULL,
    account_code TEXT NOT NULL,
    debit_cents  INTEGER NOT NULL CHECK (debit_cents >= 0),
    credit_cents INTEGER NOT NULL CHECK (credit_cents >= 0),
    entry_type   TEXT NOT NULL,
    PRIMARY KEY (case_id, entry_id, line_no)
);

CREATE TABLE IF NOT EXISTS fact_inventory (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    period       TEXT NOT NULL,
    product_key  TEXT NOT NULL,
    opening_qty  INTEGER NOT NULL,
    purchases_qty INTEGER NOT NULL,
    sold_net_qty INTEGER NOT NULL,
    shrinkage_qty INTEGER NOT NULL,
    closing_qty  INTEGER NOT NULL,
    closing_cost_cents INTEGER NOT NULL,
    unit_cost_cents INTEGER NOT NULL,
    PRIMARY KEY (case_id, period, product_key)
);

CREATE TABLE IF NOT EXISTS fact_order_item (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    order_id     TEXT NOT NULL,
    order_item_id INTEGER NOT NULL,
    product_id   TEXT NOT NULL,
    seller_id    TEXT NOT NULL,
    category     TEXT NOT NULL,
    purchase_period TEXT,
    status_group TEXT,
    customer_state TEXT,
    price_cents  INTEGER,
    freight_cents INTEGER,
    allocated_payment_cents INTEGER,
    PRIMARY KEY (case_id, order_id, order_item_id)
);

CREATE TABLE IF NOT EXISTS fact_order_payment (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    order_id     TEXT NOT NULL,
    payment_cents INTEGER,
    payment_lines INTEGER NOT NULL,
    payment_types TEXT,
    PRIMARY KEY (case_id, order_id)
);

CREATE TABLE IF NOT EXISTS fact_public_statement (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    cd_cvm       INTEGER NOT NULL,
    cnpj         TEXT NOT NULL,
    entity_name  TEXT NOT NULL,
    doc_type     TEXT NOT NULL CHECK (doc_type IN ('DFP', 'ITR')),
    statement    TEXT NOT NULL,
    scope        TEXT NOT NULL,
    dt_refer     TEXT NOT NULL,
    version      INTEGER NOT NULL,
    publication_date TEXT,
    dt_ini       TEXT,
    dt_fim       TEXT NOT NULL,
    account_code TEXT NOT NULL,
    account_name TEXT NOT NULL,
    currency     TEXT NOT NULL,
    scale_original TEXT NOT NULL,
    value_cents  INTEGER
);
CREATE INDEX IF NOT EXISTS ix_public_statement ON fact_public_statement (case_id, cd_cvm, statement, account_code, dt_fim);

CREATE TABLE IF NOT EXISTS plan_version (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    version_id   TEXT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('budget', 'forecast', 'scenario')),
    fiscal_year  INTEGER NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('draft', 'submitted', 'approved', 'locked', 'rejected')),
    created_by   TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    approved_by  TEXT,
    approved_at  TEXT,
    assumptions_json TEXT NOT NULL,
    PRIMARY KEY (case_id, version_id)
);

CREATE TABLE IF NOT EXISTS fact_plan (
    case_id      TEXT NOT NULL,
    version_id   TEXT NOT NULL,
    period       TEXT NOT NULL,
    category     TEXT,
    channel_key  TEXT,
    leaf         TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    FOREIGN KEY (case_id, version_id) REFERENCES plan_version (case_id, version_id)
);
CREATE INDEX IF NOT EXISTS ix_fact_plan ON fact_plan (case_id, version_id, period);

-- Drivers da versão (grão mês × categoria × canal) e fixos (mês × folha): base do what-if.
CREATE TABLE IF NOT EXISTS fact_plan_driver (
    case_id      TEXT NOT NULL,
    version_id   TEXT NOT NULL,
    period       TEXT NOT NULL,
    category     TEXT NOT NULL,
    channel_key  TEXT NOT NULL,
    units        REAL NOT NULL,
    gross_price  REAL NOT NULL,
    discount_rate REAL NOT NULL,
    return_rate  REAL NOT NULL,
    tax_rate     REAL NOT NULL,
    unit_cost    REAL NOT NULL,
    freight_rate REAL NOT NULL,
    payfee_rate  REAL NOT NULL,
    commission_rate REAL NOT NULL,
    PRIMARY KEY (case_id, version_id, period, category, channel_key)
);
CREATE TABLE IF NOT EXISTS fact_plan_fixed (
    case_id      TEXT NOT NULL,
    version_id   TEXT NOT NULL,
    period       TEXT NOT NULL,
    leaf         TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    PRIMARY KEY (case_id, version_id, period, leaf)
);
CREATE TABLE IF NOT EXISTS fact_campaign_cost (
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    campaign_key TEXT NOT NULL,
    period       TEXT NOT NULL,
    channel_key  TEXT NOT NULL,
    media_cents  INTEGER NOT NULL CHECK (media_cents >= 0),
    incremental_cost_cents INTEGER NOT NULL CHECK (incremental_cost_cents >= 0),
    PRIMARY KEY (case_id, campaign_key)
);

CREATE TABLE IF NOT EXISTS fact_driver_assumption (
    case_id      TEXT NOT NULL,
    version_id   TEXT NOT NULL,
    driver       TEXT NOT NULL,
    segment      TEXT NOT NULL DEFAULT '*',
    value        REAL,
    unit         TEXT NOT NULL,
    author       TEXT NOT NULL,
    source       TEXT NOT NULL,
    justification TEXT,
    origin       TEXT NOT NULL DEFAULT 'synthetic',
    PRIMARY KEY (case_id, version_id, driver, segment)
);

-- Budget aprovado/travado é imutável: nenhuma linha muda depois do lock.
CREATE TRIGGER IF NOT EXISTS trg_fact_plan_locked_upd BEFORE UPDATE ON fact_plan
WHEN (SELECT status FROM plan_version v WHERE v.case_id = OLD.case_id AND v.version_id = OLD.version_id) IN ('approved', 'locked')
BEGIN SELECT RAISE(ABORT, 'versão aprovada/travada é imutável'); END;
CREATE TRIGGER IF NOT EXISTS trg_fact_plan_locked_del BEFORE DELETE ON fact_plan
WHEN (SELECT status FROM plan_version v WHERE v.case_id = OLD.case_id AND v.version_id = OLD.version_id) IN ('approved', 'locked')
BEGIN SELECT RAISE(ABORT, 'versão aprovada/travada é imutável'); END;
CREATE TRIGGER IF NOT EXISTS trg_fact_plan_locked_ins BEFORE INSERT ON fact_plan
WHEN (SELECT status FROM plan_version v WHERE v.case_id = NEW.case_id AND v.version_id = NEW.version_id) IN ('approved', 'locked')
BEGIN SELECT RAISE(ABORT, 'versão aprovada/travada é imutável'); END;
CREATE TRIGGER IF NOT EXISTS trg_plan_version_locked BEFORE UPDATE ON plan_version
WHEN OLD.status = 'locked'
BEGIN SELECT RAISE(ABORT, 'versão travada não pode mudar de estado'); END;

CREATE TABLE IF NOT EXISTS fpa_run (
    run_id       TEXT NOT NULL PRIMARY KEY,
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    created_at   TEXT NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('running', 'published', 'failed_quality', 'failed')),
    dataset_hash TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    code_version TEXT NOT NULL,
    cutoff       TEXT,
    scenario_id  TEXT NOT NULL DEFAULT 'base',
    currency     TEXT NOT NULL,
    params_json  TEXT NOT NULL,
    duration_s   REAL
);

CREATE TABLE IF NOT EXISTS fact_metric_snapshot (
    run_id       TEXT NOT NULL REFERENCES fpa_run (run_id),
    case_id      TEXT NOT NULL REFERENCES dim_case (case_id),
    snapshot_key TEXT NOT NULL,
    origin       TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (run_id, snapshot_key)
);

-- Snapshot é imutável: não se edita resultado publicado (gera-se um novo run).
CREATE TRIGGER IF NOT EXISTS trg_snapshot_immutable_upd BEFORE UPDATE ON fact_metric_snapshot
BEGIN SELECT RAISE(ABORT, 'snapshot imutável'); END;
CREATE TRIGGER IF NOT EXISTS trg_snapshot_immutable_del BEFORE DELETE ON fact_metric_snapshot
WHEN (SELECT status FROM fpa_run r WHERE r.run_id = OLD.run_id) = 'published'
BEGIN SELECT RAISE(ABORT, 'snapshot publicado é imutável'); END;

CREATE TABLE IF NOT EXISTS fpa_quality_check (
    run_id       TEXT NOT NULL REFERENCES fpa_run (run_id),
    case_id      TEXT NOT NULL,
    check_id     TEXT NOT NULL,
    name         TEXT NOT NULL,
    severity     TEXT NOT NULL CHECK (severity IN ('critical', 'warning', 'info')),
    status       TEXT NOT NULL CHECK (status IN ('pass', 'fail')),
    observed     TEXT,
    expected     TEXT,
    PRIMARY KEY (run_id, check_id)
);
