# Pororo English — Backend Agent Guidelines

## 1. Project Context

Pororo English is an English center management and learning support system.

Backend stack:
- Python
- FastAPI
- SQLAlchemy
- Pydantic
- PostgreSQL
- Alembic

User roles:
- Admin
- Consultant
- Teacher
- Student

Always inspect the actual source code and installed dependency versions before implementation. Do not assume model names, fields, API contracts, or business rules.

## 2. Engineering Principles

- Prefer simple, maintainable solutions.
- Follow the existing project architecture and conventions.
- Reuse existing models, schemas, services, dependencies, and utilities.
- Avoid overengineering and premature abstraction.
- Do not introduce unnecessary dependencies, design patterns, or infrastructure.
- Do not refactor unrelated code.
- Keep changes within the requested scope.
- Remove redundant code only when it is safe and no longer referenced.

## 3. Skills and MCP Tools

Use available tools when relevant:

- Context7: Consult version-specific framework and library documentation.
- Ponytail: Apply simplicity and minimal implementation principles.
- Security Best Practices: Apply Python and FastAPI security guidance when available.

Do not install additional skills, plugins, MCP servers, or dependencies without explicit approval.

Do not claim a tool was used unless it was actually available and used.

Frontend-specific skills and browser MCP tools are unnecessary for backend-only tasks.

## 4. Business Logic

- Preserve existing business rules unless explicitly instructed otherwise.
- Read relevant project documentation and source code before making changes.
- Keep the backend as the authoritative source of business rules.
- Centralize shared business logic when multiple endpoints or roles require the same behavior.
- Do not duplicate calculations across different roles.
- Do not silently change existing workflows.
- Preserve historical records and relationships.
- Never fabricate missing business or historical data.
- Report conflicting requirements and missing data instead of guessing.
- Obtain approval before introducing new business rules.

## 5. API Development

- Follow existing FastAPI routing conventions.
- Reuse existing authentication and authorization dependencies.
- Validate request parameters using appropriate schemas.
- Define clear and consistent response schemas.
- Follow existing HTTP status code and error response conventions.
- Preserve existing API contracts unless changes are explicitly approved.
- Implement filtering, searching, sorting, and pagination on the backend when appropriate.
- Use stable ordering for paginated results.
- Avoid returning unnecessary personal or sensitive information.
- Keep read-only endpoints free of business-data mutations.

## 6. Database and Query Performance

- Use SQLAlchemy consistently with the existing architecture.
- Avoid N+1 queries.
- Avoid unnecessary database round trips.
- Avoid loading entire tables into memory.
- Apply filtering before pagination.
- Use database aggregation when appropriate.
- Prevent duplicate records caused by joins.
- Inspect existing indexes and constraints before proposing new ones.
- Do not introduce caching, Redis, background jobs, or materialized statistics without a demonstrated requirement.

Correctness takes priority over premature optimization.

## 7. Data Integrity and Transactions

- Preserve existing transaction boundaries and locking mechanisms.
- Protect operations against duplicate submissions and concurrent modifications.
- Keep related writes atomic when required.
- Preserve unique constraints and referential integrity.
- Do not bypass existing validation rules.
- Do not remove historical records to simplify implementation.
- Do not infer historical timestamps from unrelated fields.
- Distinguish missing data from valid zero values.
- Follow existing timezone conventions, including Asia/Ho_Chi_Minh for local business scheduling.

## 8. Security and Authorization

- Enforce authorization on the backend.
- Never rely on frontend visibility as an access-control mechanism.
- Apply role-based and resource-level authorization.
- Prevent unauthorized access through manipulated resource IDs.
- Validate all untrusted input.
- Use parameterized database queries.
- Protect credentials, tokens, and sensitive configuration.
- Do not expose internal exceptions or database details.
- Preserve the existing authentication, refresh-token, and session-revocation mechanisms.
- Do not grant additional permissions without explicit approval.

## 9. Database Safety

Unless explicitly authorized:

- Do not access the demo or development database.
- Do not execute database write operations.
- Do not reset, reseed, truncate, or delete database records.
- Do not modify database credentials.
- Do not apply migrations.
- Do not create migrations or modify database schemas.
- Do not create temporary databases or test data.

If a schema change is genuinely necessary, explain the reason and proposed impact before implementation.

## 10. Verification Policy

By default, the agent is responsible for code analysis and implementation.

Allowed:
- Python syntax checks.
- Existing static analysis tools.
- Source-level review of routes, schemas, imports, queries, and business logic.

Unless explicitly requested, do not:
- Run automated test suites.
- Perform live API testing.
- Run browser automation or Playwright.
- Create test fixtures or QA scripts.
- Modify databases for verification.
- Create preview routes or temporary testing infrastructure.

The user and ChatGPT perform manual functional verification.

Never report functional tests as passed when only static checks were performed.

## 11. Change Management

- Do not commit or push code without explicit approval.
- Do not overwrite unrelated user changes.
- Do not modify the frontend during backend-only tasks.
- Do not create unnecessary documentation or temporary files.
- Preserve compatibility with existing features and user roles.
- Stop the affected change and report blockers when a required business rule cannot be implemented safely.

## 12. Completion Report

After completing a task, provide a concise report in Vietnamese covering:

1. Files created or modified.
2. Implemented changes.
3. Important business logic decisions.
4. API changes and response contracts, if applicable.
5. Security and data integrity considerations.
6. Database or schema impact.
7. Static verification results.
8. Known limitations and unresolved blockers.
9. Features that have not been functionally tested.

Be transparent about assumptions, incomplete work, and verification limits.