# Deployment checklist

## Before starting

- [ ] Review and approve the demo policies with the business owner. They are not legal or contractual advice.
- [ ] Create an OpenRouter API key and check the chosen model's availability, tool-calling support, context window, pricing, and rate limits.
- [ ] Generate separate random values for `API_KEY` and `WEBUI_SECRET_KEY`.
- [ ] Put secrets only in `.env`; never commit `.env` or share `API_KEY` with end users.
- [ ] Confirm a public hostname and DNS A/AAAA records before using the Caddy overlay.
- [ ] Keep real customer data and confidential business data out of free model endpoints unless the provider terms and your organization approve the processing.

## First private startup

1. Copy `.env.example` to `.env` and fill in the required values.
2. Keep `WEBUI_BIND=127.0.0.1`.
3. Start only `docker compose up -d --build`.
4. Create the first Open WebUI administrator over an SSH tunnel to `127.0.0.1:3000`.
5. In **Admin Settings → Authentication**, disable new sign-ups. Set `ENABLE_SIGNUP=false` in `.env`. Keep authentication enabled.
6. Test that an existing account can sign in and that a new registration is rejected.
7. Confirm `GET /ready` from inside the API container and confirm `business-swarm` is available in Open WebUI.

## Public exposure

- [ ] Set `DOMAIN` to a hostname whose DNS points to this VM.
- [ ] Allow inbound TCP 80 and 443. UDP 443 is optional for HTTP/3.
- [ ] Start the Caddy overlay: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`.
- [ ] Confirm HTTPS works and certificate renewal is healthy.
- [ ] Confirm ports 3000 and 8000 are not exposed to the public interface. The API must remain on the private Compose network.
- [ ] Confirm signup remains disabled after restart and a new registration is rejected.
- [ ] Back up `open-webui-data`, `caddy-data`, and `caddy-config` regularly.
- [ ] Monitor host disk, RAM, API errors, and model-provider rate limits.

## Functional acceptance tests

- [ ] NPV/IRR example returns approximately NPV -18.22, IRR 7.93%, simple payback 4 periods.
- [ ] SKU-104 sample returns 4 days of stock cover and a 51-unit unrounded draft quantity under the current 7-day provisional lead-time assumption.
- [ ] Retail returns policy gives 14 calendar days; eligible wholesale claims give 7 days.
- [ ] Damaged/wrong/short delivery evidence is requested within 48 hours.
- [ ] Refund approval states supervisor up to 2,000 EGP and operations manager above that.
- [ ] API rejects missing/wrong API keys and fails closed if `API_KEY` is absent.
- [ ] File access outside `knowledge/` and `data/` is rejected.
- [ ] Private/local URLs are rejected by the webpage fetch tool.
- [ ] Test at least two normal user accounts and verify users cannot see each other's chats.

## Known limitations

- No live SQL Server, ERP, CRM, order, inventory, payment, or courier integration is included.
- Inventory figures are user-supplied or read from a file; the agent does not update stock or issue purchase orders.
- Open WebUI handles front-end user accounts. The API uses one shared service key behind the private Docker network; this is not per-user API authorization.
- Search providers can fail, rate-limit, or return incomplete evidence. Current research output must be checked against source URLs and dates.
- Full tests and Docker image builds must pass in GitHub Actions or on a machine with the project dependencies and Docker installed before production use.
