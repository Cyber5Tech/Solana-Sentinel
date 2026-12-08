
# Solana Sentinel - Development Instructions

## Project Overview
Solana Sentinel is an autonomous blockchain threat intelligence platform.

Watchtower is the monitoring engine.
Sentinel is the AI investigation engine.

## Architecture
- frontend/: Next.js, TypeScript and Tailwind CSS.
- backend/: Python and FastAPI.
- backend/watchtower/: Monitoring and anomaly detection.
- backend/sentinel/: AI investigation engine.
- backend/detection/: Threat detection rules.
- backend/agents/: AI agent orchestration.
- backend/api/: API endpoints.

## Development Rules
- Write clean, modular and maintainable code.
- Use TypeScript for frontend development.
- Use Python for backend development.
- Never hardcode API keys or secrets.
- Use environment variables for credentials.
- Never expose private wallet keys.
- Validate all external API responses.
- Distinguish verified findings from AI-generated hypotheses.
- Never fabricate threat intelligence.
- Include error handling and logging.
- Document important functions and API endpoints.

## Product Principles
- Evidence-based threat detection.
- Transparent risk assessments.
- Meaningful Solana integration.
- CoinGecko data must drive relevant intelligence workflows.
- Prioritise working features over unnecessary complexity.
