# Deploying to Vercel

The app is a standard Next.js 16 App Router project with Payload CMS 3 mounted at `/admin` and `/api`. It runs on Vercel's Node.js runtime. Vercel does **not** host the database or uploaded media for this project: you need a managed PostgreSQL database (Neon is what the code is set up for) and an S3-compatible bucket.

## 1. External services

| Service | Requirement |
| --- | --- |
| PostgreSQL | Neon (or any managed Postgres). Provide a pooled URL for runtime and a direct URL for migrations. `sslmode=require`. |
| Object storage | S3-compatible bucket (AWS S3, Cloudflare R2, Neon/Tigris, etc.). Keep it private; Payload serves files through `/api/media/file/*`. Vercel's filesystem is ephemeral, so uploads without S3 would be lost. `payload.config.ts` refuses to start on Vercel without S3 settings. |

## 2. Vercel project

1. Vercel dashboard → **Add New → Project** → import the GitHub repository.
2. Framework preset: **Next.js** (auto-detected). Root directory: repository root.
3. Build command: `npm run build` (default; it runs the `prebuild` patch script). Install command: `npm ci`. Output: default.
4. Node.js version (Settings → Build and Deployment): **22.x**, matching CI.
5. Production branch: `main`. With the Git integration, every pull request gets a preview deployment and every push to `main` gets a production deployment.

## 3. Environment variables

Set these in Vercel → Settings → Environment Variables. Never commit `.env`; `.gitignore` already excludes it. See `.env.example` for comments.

| Variable | Production | Preview | Notes |
| --- | --- | --- | --- |
| `PAYLOAD_SECRET` | required | required (different value) | ≥ 32 random characters. |
| `DATABASE_URL` | required | required | Direct (non-pooler) URL; used by migrations. |
| `DATABASE_URL_POOLED` | required | required | Pooled URL used by the running app. |
| `DATABASE_PUSH` | `false` | `false` | Schema changes go through migrations only. |
| `NEXT_PUBLIC_SERVER_URL` | `https://your-domain` | preview URL or leave production origin | Must be HTTPS in production; used for CSRF, image hosts and metadata. |
| `ALLOW_FIRST_USER` | `false` | `false` | Only `true` for a one-time local bootstrap. |
| `S3_BUCKET` | required | required | |
| `AWS_REGION` | required | required | `S3_REGION` alias also works. |
| `AWS_ENDPOINT_URL_S3` | if non-AWS | if non-AWS | `S3_ENDPOINT` alias also works. |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | required | required | Scoped to this bucket only. |
| `S3_PUBLIC_URL` | optional | optional | Only for an intentionally public CDN bucket. |

Use a **separate Neon branch and bucket (or prefix) for Preview** so pull-request deployments cannot modify production content. `NEON_API_KEY` is not needed at runtime and should not be added to Vercel.

## 4. Database migrations

Migrations are not run automatically during the Vercel build. Before promoting a release that contains new files in `src/migrations`:

1. Back up / branch the production database in Neon.
2. Locally, with production credentials in your shell (not committed): `npm run db:status`, then `npm run db:migrate`.
3. Deploy. Never run `npm run db:migration` (migration creation) against production.

For a brand-new database: `npm run db:migrate`, then `npm run seed`.

## 5. CI gate before production

`.github/workflows/ci.yml` runs lint, typecheck, tests and a production build on every PR to `main` and every push to `main`, using a read-only token and no secrets.

To stop failed CI from reaching production:

1. GitHub → Settings → Branches (or Rulesets) → protect `main`: require a pull request, and require the status check **Lint, typecheck, test, build** to pass. Block force pushes.
2. Vercel → Project → Settings → **Deployment Checks**: add the same GitHub Actions check. Vercel then builds production deployments but does not assign the production domain until the check passes.

## 6. Domain

Vercel → Settings → Domains → add your domain, then create the DNS records Vercel shows (an `A` record for the apex, `CNAME` to `cname.vercel-dns.com` for `www`). After it verifies, update `NEXT_PUBLIC_SERVER_URL` to the final HTTPS origin and redeploy so CSRF origins, sitemap and image hosts match.

## 7. Rollback

- **App:** Vercel → Deployments → choose the last good production deployment → **Instant Rollback** (or **Promote to Production**). This is instant and does not rebuild. Alternatively `git revert` the bad commit on `main`.
- **Database:** application rollback does not undo migrations. Restore from the Neon backup/branch taken before migrating, or write a forward fix migration. Prefer additive migrations so older deployments remain compatible.

## 8. Post-deploy checks

- `/`, `/projects`, `/community` and a detail page render real CMS content.
- `/admin` login works; the first-user screen is not available.
- Upload an image in Media and confirm it displays after a redeploy (proves S3 persistence).
- Publish/unpublish an entry and confirm the public page updates without redeploying.
