# Single-container deployment checklist

## Before deployment

- [ ] Review and approve the demo policies with the business owner.
- [ ] Check the chosen OpenRouter model's availability, tool-calling support, context window, pricing, and rate limits.
- [ ] Generate a strong `APP_ACCESS_PASSWORD` and a separate `SESSION_SECRET`.
- [ ] Keep all secrets in Back4App environment variables, not in GitHub.
- [ ] Confirm the repository root selected in Back4App contains `Dockerfile`.
- [ ] Set the Back4App app's exposed TCP port to `8000`.
- [ ] Enable Auto Deployment for the intended GitHub branch.

## Required Back4App environment variables

- [ ] `APP_ACCESS_PASSWORD`
- [ ] `SESSION_SECRET`
- [ ] `SESSION_COOKIE_SECURE=true`
- [ ] `OPENROUTER_API_KEY`
- [ ] `PORT=8000` if Back4App does not provide it automatically.

## Post-deployment checks

- [ ] `/` displays the built-in Business Swarm sign-in page.
- [ ] Login succeeds with the configured shared workspace password.
- [ ] `/health` returns HTTP 200 and `{"status":"ok"}`.
- [ ] `/ready` reports provider connectivity (HTTP 200) when OpenRouter is configured and reachable.
- [ ] Test one simple question, then one question for each specialist agent.
- [ ] Verify incorrect passwords are rejected.
- [ ] Confirm HTTPS is enabled and the browser session cookie is Secure.
- [ ] Review runtime logs for startup errors and model-provider errors.
- [ ] Push a harmless commit and confirm Back4App auto-deploys the selected branch.

## Functional acceptance tests

- [ ] NPV/IRR example returns approximately NPV -18.22 and IRR 7.93%; simple payback is 4 periods.
- [ ] SKU-104 sample returns 4 days of stock cover and a 51-unit unrounded draft quantity under the current 7-day provisional lead-time assumption.
- [ ] Retail returns policy gives 14 calendar days; eligible wholesale claims give 7 days.
- [ ] Damaged/wrong/short delivery evidence is requested within 48 hours.
- [ ] API rejects missing/wrong bearer keys when `API_KEY` is configured.
- [ ] File access outside `knowledge/` and `data/` is rejected.
- [ ] Private/local URLs are rejected by the webpage fetch tool.

## Known limitations

- This built-in web UI uses one shared password for all users. It is suitable for a controlled demo, not multi-tenant enterprise use.
- Browser conversation history is in page memory and is not persisted to a database.
- No live SQL Server, ERP, CRM, order, inventory, payment, or courier integration is included.
- Inventory figures are user-supplied or read from a file; the agent does not update stock or issue purchase orders.
- Search providers can fail, rate-limit, or return incomplete evidence. Research output must be verified.
- Full tests and Docker image builds must pass in GitHub Actions or on a machine with project dependencies and Docker before production use.
