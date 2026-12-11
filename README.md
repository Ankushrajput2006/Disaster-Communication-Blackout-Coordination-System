# Relay — Disaster Communication Blackout Coordination

Relay is a self-hosted community coordination app for collecting incident reports and requests for food, water, shelter, and medical assistance. It includes a Flask API, SQLite storage, session-based authentication, an administrator workspace, and an installable offline-capable web app.

> Relay supports community coordination; it is not an emergency dispatch service. Contact local emergency services when available.

## Features

- Member registration and sign-in; administrator accounts are provisioned on first startup.
- Incident reports with category, severity, description, timestamp, optional GPS coordinates, and a landmark.
- Offline report and assistance-request creation in IndexedDB. The page syncs when connectivity returns; supported browsers can also use Background Sync.
- Duplicate submission protection using a per-account client ID, and a visible conflict flag for same-category reports close to the same coordinates or matching description and landmark within 24 hours.
- Food, water, shelter, and medical assistance requests.
- Admin tools for incident/request status, account roles, and account activation.
- Search and filters, live summary cards, category chart, and priority incident list.
- Responsive interface, service-worker app-shell caching, and an installable web manifest.

## Requirements

- Python 3.9 or newer
- A current browser (GPS and Background Sync support depend on the browser and device)

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:ADMIN_EMAIL = "admin@example.org"
$env:ADMIN_PASSWORD = "Choose-A-Strong-Password-123"
$env:SECRET_KEY = "replace-with-a-long-random-secret"
python app.py
```

Open <http://127.0.0.1:5000>. On first startup, Relay creates the administrator account and a small set of clearly illustrative sample incidents and an assistance request. If `ADMIN_PASSWORD` is omitted on the first startup, a random temporary password is printed to the server console. Change it by setting the environment variable before creating a new database; for an existing database, create another admin through the admin access controls or reset credentials out-of-band.

The database defaults to `disaster_coordination.db` in the project directory. Set `DATABASE_PATH` to use another path. To listen on another interface or port, set `HOST` or `PORT`. `COOKIE_SECURE=true` enables the Secure cookie attribute and should be used when serving over HTTPS.

The built-in Flask server is for local development. For deployment, use a production WSGI server behind HTTPS, configure a persistent unpredictable `SECRET_KEY`, set `COOKIE_SECURE=true`, and protect the SQLite file with appropriate filesystem permissions and backups. Do not expose the development server directly to the public internet.

## Run tests

```powershell
python -m unittest discover -s tests -v
```

The test suite uses a temporary SQLite database and does not modify the development database.

## Offline behavior

The app shell is cached by the service worker after the first successful visit. While offline, authenticated users can still submit incident reports and assistance requests; these are stored in the browser's IndexedDB outbox and displayed as pending. Foreground synchronization runs when the app is open and connectivity returns. Browsers supporting Background Sync may also synchronize the outbox in the background. The browser session cookie must still be valid for a server sync; pending entries remain on the device if authentication is unavailable.

GPS is optional and is requested only after the user selects **Use my location**. The browser may require HTTPS (or localhost) and explicit permission. A landmark can be entered instead.

## API overview

All write operations require the `X-CSRF-Token` returned by `GET /api/auth/csrf`. Authentication uses same-origin HTTP-only session cookies; API access is same-origin.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/auth/register` | Register a member and sign in |
| `POST` | `/api/auth/login` | Sign in |
| `POST` | `/api/auth/logout` | Sign out |
| `GET` | `/api/auth/me` | Current session |
| `GET` | `/api/bootstrap` | Reports, requests, current user, and admin user list |
| `POST` | `/api/reports` | Create/idempotently sync an incident report |
| `POST` | `/api/requests` | Create/idempotently sync an assistance request |
| `PATCH` | `/api/reports/<id>` | Admin: update report status |
| `PATCH` | `/api/requests/<id>` | Admin: update assistance request status |
| `PATCH` | `/api/admin/users/<id>` | Admin: update member role and activation |
| `GET` | `/api/admin/stats` | Admin: aggregate counts by category, severity, and status |

Coordinates are validated server-side. Report categories and severity, request categories, and all administrator status changes are allow-listed. Report conflicts are flagged rather than silently discarded.
