# PromiseKeeper AI API Documentation

Base URL: `http://127.0.0.1:8000`

## Authentication

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`

Protected endpoints require:

```http
Authorization: Bearer <access-token>
```

## Customers and Orders

- `GET /api/v1/customers`
- `GET /api/v1/customers/{customer_id}`
- `GET /api/v1/orders`
- `GET /api/v1/orders/{order_id}`
- `PATCH /api/v1/orders/{order_id}`

## Tickets and Messages

- `GET /api/v1/tickets`
- `POST /api/v1/tickets`
- `GET /api/v1/tickets/{ticket_id}/messages`
- `POST /api/v1/tickets/{ticket_id}/messages`

## Commitments and Verification

- `GET /api/v1/commitments`
- `POST /api/v1/commitments`
- `PATCH /api/v1/commitments/{commitment_id}`
- `DELETE /api/v1/commitments/{commitment_id}`
- `POST /api/v1/commitments/{commitment_id}/verify`

## Memory and Recommendations

- `GET /api/v1/memories`
- `POST /api/v1/memories/retain/{commitment_id}`
- `GET /api/v1/memories/recall`
- `GET /api/v1/lessons`
- `POST /api/v1/lessons`
- `POST /api/v1/recommendations`
- `POST /api/v1/recommendations/approve`

## Dashboard and Settings

- `GET /api/v1/analytics/overview`
- `GET /api/v1/activities`
- `GET /api/v1/notifications`
- `GET /api/v1/settings/preferences`
- `PUT /api/v1/settings/preferences`
- `GET /api/v1/health`

Swagger UI: `http://127.0.0.1:8000/docs`

Redoc: `http://127.0.0.1:8000/redoc`

## Data status

All verification, memory, refund and replacement records in demo mode are synthetic. No external carrier, billing, Groq or Hindsight service is claimed as connected.
