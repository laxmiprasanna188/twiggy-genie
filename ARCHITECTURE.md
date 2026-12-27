\# Twiggy Genie — Architecture



\## 1. Overview



Twiggy Genie is a full-stack restaurant discovery and simulated food-ordering assistant. It combines a Next.js frontend, FastAPI backend, PostgreSQL database, and MCP server.



\## 2. Architecture Diagram



```text

&#x20;                USER

&#x20;                  |

&#x20;                  v

&#x20;         Next.js Web Application

&#x20;         (Chat UI, Cart, Profile)

&#x20;                  |

&#x20;                  v

&#x20;             FastAPI API

&#x20;                  |

&#x20;         +--------+--------+

&#x20;         |                 |

&#x20;         v                 v

&#x20;    REST Endpoints     MCP Endpoint

&#x20;                      Streamable HTTP

&#x20;                           |

&#x20;                           v

&#x20;                    MCP Tool Handlers

&#x20;                           |

&#x20;                           v

&#x20;                      PostgreSQL

```



\## 3. Technology Choices



| Layer | Technology | Responsibility |

|---|---|---|

| Frontend | Next.js, React, TypeScript | User interface and chat |

| Backend | FastAPI, Python | API and application logic |

| Database | PostgreSQL | Users, restaurants, dishes, carts and orders |

| Integration | MCP | AI tool access |

| Deployment | Vercel, Render | Hosting |



\## 4. Main Data Entities



\- \*\*Users:\*\* Authentication, city, address, dietary preference, allergens and budget.

\- \*\*Restaurants:\*\* Restaurant details, cuisine, availability and location.

\- \*\*Dishes:\*\* Menu items, prices, dietary information and allergens.

\- \*\*Cart Items:\*\* User-selected dishes and quantities.

\- \*\*Order Confirmations:\*\* Preview confirmation and expiry information.

\- \*\*Orders:\*\* Simulated order records and lifecycle status.



\## 5. MCP Tools



The MCP server exposes eight tools:



\- `search\_restaurants`

\- `get\_menu`

\- `add\_to\_cart`

\- `view\_cart`

\- `preview\_order`

\- `place\_order`

\- `track\_order`

\- `cancel\_order`



The MCP endpoint is `/mcp` and uses bearer-token authentication.



\## 6. Safety and Validation



\- Validate menu items against user dietary preferences.

\- Check allergens before allowing cart additions.

\- Validate cart contents before order preview.

\- Require explicit acknowledgement for high-value orders.

\- Keep user data and carts isolated by authenticated user.

\- Treat restaurant-provided text as untrusted data.



\## 7. Order Lifecycle



The intended simulated lifecycle is:



```text

PLACED

&#x20;  |

&#x20;  v

ACCEPTED

&#x20;  |

&#x20;  v

PREPARING

&#x20;  |

&#x20;  v

OUT\_FOR\_DELIVERY

&#x20;  |

&#x20;  v

DELIVERED

```



Cancellation is subject to order status validation.



\## 8. Deployment



\- Frontend hosted on Vercel.

\- Backend hosted on Render.

\- PostgreSQL hosted externally.

\- Frontend connects to backend through `NEXT\_PUBLIC\_API\_URL`.



\## 9. Design Trade-offs



\- FastAPI provides a lightweight Python API and MCP integration.

\- PostgreSQL supports relational data and user-specific cart/order records.

\- MCP allows AI clients to discover and invoke structured application tools.

\- Separate frontend and backend deployments simplify development and hosting.



\## 10. Current Limitations



The application is a demonstration system. Order placement and lifecycle operations are simulated; external restaurant ordering integrations are not implemented.

