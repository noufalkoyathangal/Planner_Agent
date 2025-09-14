-- File: database/init.sql
-- Initial database setup for AURA AI Agent system

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create conversations table
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    title VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    context JSONB DEFAULT '{}',
    status VARCHAR(50) DEFAULT 'active',

    CONSTRAINT conversations_status_check CHECK (status IN ('active', 'completed', 'archived'))
);

-- Create agent_tasks table
CREATE TABLE IF NOT EXISTS agent_tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID REFERENCES conversations(id) ON DELETE CASCADE,
    agent_type VARCHAR(100) NOT NULL,
    intent_type VARCHAR(100) NOT NULL,
    task_input JSONB NOT NULL DEFAULT '{}',
    task_output JSONB,
    status VARCHAR(50) DEFAULT 'pending',
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE,

    CONSTRAINT agent_tasks_status_check CHECK (status IN ('pending', 'in_progress', 'completed', 'failed'))
);

-- Create knowledge_base table for RAG
CREATE TABLE IF NOT EXISTS knowledge_base (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    category VARCHAR(100) NOT NULL,
    title VARCHAR(500) NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE sku_master (
    sku_id VARCHAR(50) PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    cost DECIMAL(10,2) NOT NULL,
    suggested_retail_price DECIMAL(10,2),
    lifecycle_stage VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE store_master (
    store_id VARCHAR(50) PRIMARY KEY,
    store_name VARCHAR(200) NOT NULL,
    store_type VARCHAR(50) NOT NULL,
    location_tier VARCHAR(20) NOT NULL,
    capacity INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vendor_master (
    vendor_id VARCHAR(50) PRIMARY KEY,
    vendor_name VARCHAR(200) NOT NULL,
    payment_terms VARCHAR(20) NOT NULL,
    lead_time_days INTEGER NOT NULL,
    minimum_order_quantity INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE workflows (
    workflow_id UUID PRIMARY KEY,
    workflow_type VARCHAR(50) NOT NULL,
    creator_id VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL,
    data JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE workflow_actions (
    action_id UUID PRIMARY KEY,
    workflow_id UUID REFERENCES workflows(workflow_id),
    user_id VARCHAR(50) NOT NULL,
    action_type VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    description TEXT,
    metadata JSONB
);
-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_conversations_user_session ON conversations(user_id, session_id);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at);
CREATE INDEX IF NOT EXISTS idx_agent_tasks_conversation_id ON agent_tasks(conversation_id);
CREATE INDEX IF NOT EXISTS idx_agent_tasks_status ON agent_tasks(status);
CREATE INDEX IF NOT EXISTS idx_knowledge_base_category ON knowledge_base(category);

-- Insert sample knowledge base entries
INSERT INTO knowledge_base (category, title, content, metadata) VALUES
('retail_planning', 'Assortment Planning Best Practices', 'Assortment planning is the process of selecting the right mix of products to offer customers. Key factors include: seasonality, customer preferences, store format, inventory constraints, and financial targets.', '{"tags": ["assortment", "planning", "best_practices"]}'),
('retail_planning', 'Optimization Strategies', 'Retail optimization involves balancing multiple objectives: maximize revenue, minimize inventory risk, optimize margins, and ensure customer satisfaction. Common approaches include scenario modeling, constraint optimization, and predictive analytics.', '{"tags": ["optimization", "strategies", "scenarios"]}'),
('retail_planning', 'Seasonal Trends Analysis', 'Understanding seasonal patterns is crucial for retail planning. Summer trends typically include increased demand for apparel, accessories, and outdoor products. Planning should account for regional variations and weather patterns.', '{"tags": ["seasonal", "trends", "summer", "analysis"]}')
ON CONFLICT DO NOTHING;

-- Create a trigger to update the updated_at column
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_conversations_updated_at BEFORE UPDATE
    ON conversations FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_knowledge_base_updated_at BEFORE UPDATE
    ON knowledge_base FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
