\# Twiggy Genie 🍽️



\*\*AI-powered food discovery and ordering assistant built for the India AI Open Round.\*\*



Twiggy Genie uses an AI chat interface and Model Context Protocol (MCP) tools to help users discover restaurants, explore menus, manage carts, preview simulated orders, and track order status.



\## Live Demo



\- \*\*Frontend:\*\* https://twiggy-genie-oh37-c5oz94jch-laxmiprasanna188s-projects.vercel.app

\- \*\*Backend API:\*\* https://twiggy-genie-c84x.onrender.com

\- \*\*API Documentation:\*\* https://twiggy-genie-c84x.onrender.com/docs

\- \*\*MCP Endpoint:\*\* `/mcp`



\## Features



\- User authentication and profile preferences.

\- Restaurant discovery by city, cuisine, availability, and other filters.

\- Menu browsing with dietary and allergen filtering.

\- Cart management.

\- Order preview and simulated order lifecycle.

\- MCP tools exposed through Streamable HTTP.

\- Bearer-token authentication for MCP requests.

\- AI chat interface with tool integration.

\- Dietary and allergen safety checks.



\## Technology Stack



\- \*\*Frontend:\*\* Next.js, React, TypeScript, Tailwind CSS

\- \*\*Backend:\*\* Python, FastAPI

\- \*\*Database:\*\* PostgreSQL

\- \*\*AI Integration:\*\* MCP (Model Context Protocol)

\- \*\*Deployment:\*\* Vercel and Render



\## MCP Tools



1\. `search\_restaurants`

2\. `get\_menu`

3\. `add\_to\_cart`

4\. `view\_cart`

5\. `preview\_order`

6\. `place\_order`

7\. `track\_order`

8\. `cancel\_order`



\## Local Setup



\### Backend



```bash

cd apps/api

pip install -r requirements.txt

python -m uvicorn app.main:app --reload --port 8000

```



\### Frontend



```bash

cd apps/web

npm install

npm run dev

```



Configure the required environment variables using `.env.example`. Never commit real API keys, database credentials, or bearer tokens.



\## Testing



MCP tools have been tested for connection, restaurant search, menu retrieval, cart addition, cart viewing, and order preview. Further lifecycle and guardrail validation is in progress.



\## Safety



The application uses dietary and allergen constraints and provides simulated order workflows. Demo previews do not place actual food orders.



\## Project Status



This is a demonstration project developed for the India AI Open Round. Some features and evaluation scenarios may require further validation.

