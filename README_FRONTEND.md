# PayShield frontend

The React/Vite operations interface is part of the main PayShield project.

For installation, environment setup, backend startup, first-admin bootstrap, and the frontend run commands, follow the root [README.md](README.md).

## Frontend commands

From this directory:

```cmd
npm ci
npm run dev
```

Create `frontend/.env.local` only if the backend is not running at `http://127.0.0.1:8000`. Set:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

For a production bundle:

```cmd
npm run build
```

The interface loads operational records from the backend API. It does not seed demo payments, incidents, provider records, or dashboard figures in frontend code. Empty states are expected when the database contains no corresponding records.

This frontend is an educational portfolio interface and has not been security-reviewed for production deployment.
