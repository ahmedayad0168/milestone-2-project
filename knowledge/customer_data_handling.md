# Customer Data Handling Rules

**Policy version:** 1.0 (demo policy)

Use customer information only to complete a specific support or operational request. The current assistant build is not connected to a customer database; it cannot look up customer records. If a reviewed integration is added later, retrieve a record only when the requester provides the exact email address or order ID and the application confirms authorization. Do not list all customers, infer personal details, or expose unnecessary fields.

The demo data is synthetic. Real deployments must authenticate staff, enforce role-based access, log access to personal data, minimize returned fields, and follow the organization's applicable privacy and retention requirements.
