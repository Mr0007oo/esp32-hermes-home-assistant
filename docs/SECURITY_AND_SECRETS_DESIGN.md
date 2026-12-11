# Security and Secrets Design

Server secrets are environment or server-store values. Browser and firmware responses must not contain Agent Zero, Home Assistant, LLM or search credentials. WebSockets require the existing admin session and exact-origin checks. Audio ownership is tied to the active dashboard session.
