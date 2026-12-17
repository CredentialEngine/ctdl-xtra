-- Enum values for gpt-6-astra/gpt-6.1-sol/gpt-6-luna, claude-haiku-5-5/
-- claude-sonnet-5-5/claude-opus-5-5, and AGENTIC_CRAWL are already added
-- idempotently by 0021_add_latest_provider_models and 0022_add_agentic_crawl_step.
ALTER TABLE "model_api_calls" ADD COLUMN "cost_usd" double precision;
