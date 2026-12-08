CREATE TABLE IF NOT EXISTS claims (
    claim_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id VARCHAR(100) NOT NULL,
    policy_number VARCHAR(100) NOT NULL,
    claim_type VARCHAR(50) NOT NULL,
    description TEXT,
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    status VARCHAR(30) DEFAULT 'SUBMITTED',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_claims_customer
ON claims(customer_id);

CREATE INDEX IF NOT EXISTS idx_claims_policy
ON claims(policy_number);

CREATE INDEX IF NOT EXISTS idx_claims_status
ON claims(status);