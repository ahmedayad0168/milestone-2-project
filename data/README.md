# Data directory

Place only synthetic or explicitly approved, non-sensitive input files here. The Docker Compose service bind-mounts this directory read-only at `/app/data`; it is excluded from Git and the Docker build context. Do not place real customer PII, payment data, secrets, or confidential operational exports here unless an approved privacy/security review has been completed.
