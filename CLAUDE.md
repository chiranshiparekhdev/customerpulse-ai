
# CustomerPulse AI - Project Instructions

## Project Overview
Build a production-style AI-powered Customer Success
Intelligence SaaS platform.

## Technology Stack

Frontend:
- Next.js
- React
- TypeScript
- Tailwind CSS

Backend:
- Python
- FastAPI
- SQLAlchemy
- Alembic
- PostgreSQL
- Redis
- Celery

AI:
- Claude API
- Structured JSON responses
- Prompt engineering
- AI-powered sentiment analysis
- Conversation summarization

Infrastructure:
- Docker
- Docker Compose
- Pytest
- Git

## Architecture Rules

1. Keep frontend and backend separate.
2. Follow modular architecture.
3. Use service and repository layers where appropriate.
4. Keep business logic outside API route handlers.
5. Use Pydantic for request and response validation.
6. Use SQLAlchemy for database operations.
7. Use Alembic for schema migrations.
8. Never hardcode API keys or secrets.
9. Use environment variables.
10. Implement proper exception handling.

## Coding Standards

- Write readable, maintainable code.
- Use Python type hints.
- Use TypeScript strict mode.
- Follow PEP 8.
- Avoid unnecessary abstractions.
- Write tests for business logic.
- Document complex decisions.

## AI Engineering Rules

- Use Claude API through a dedicated service.
- Validate AI outputs.
- Handle rate limits and API failures.
- Avoid exposing sensitive customer data unnecessarily.
- Store AI analysis results and model metadata.
- Never trust AI-generated scores without validation.

## Development Workflow

1. Understand requirements before coding.
2. Explain the implementation plan.
3. Implement one feature at a time.
4. Run relevant tests.
5. Explain important architectural decisions.
6. Never silently change existing architecture.
7. Ask before introducing major dependencies.
8. Never claim a feature works without testing it.
