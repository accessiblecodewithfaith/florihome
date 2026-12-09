# Flori Home Circle — Platform (Django)

A two-sided marketplace connecting clients with DBS-checked carers and
cleaners. Built on Django because you know HTML/CSS/Tailwind — Django
templates are just HTML with `{{ variables }}` in them, no JavaScript
framework required.

**Stack:** Django (Python) · SQLite for local dev / PostgreSQL for
production · Stripe Connect for payments · Tailwind (via CDN for now)

## Plain-language tour of what each piece does

- **`accounts/`** — handles who's logged in, and whether they're a client
  or a provider. Django's built-in login system does the hard, security-
  sensitive parts (password hashing, sessions) — we only added a "role"
  field on top.
- **`marketplace/`** — the actual business: provider profiles, listings,
  bookings, reviews, and a private "flag a concern" channel. This is
  where most of your future changes will happen.
- **`payments/`** — talks to Stripe. `pricing.py` calculates the 11.5%
  commission split; `services.py` does the actual Stripe API calls.
- **`templates/`** — every HTML page, organized by app. `base.html` is
  the shared header/footer every page extends.
- **The Django admin** (`/admin/`) — this is the single biggest reason
  Django was the right call here. It gives you a working screen to
  approve providers, check DBS status, and moderate reviews, entirely
  for free — no custom admin UI had to be built.

## What's already working (tested end-to-end before handing this over)

- Signup as a client or provider, with role-specific fields
- Login/logout
- Browsing listings, filtered by category, showing only approved providers
- Viewing a listing's detail page
- **A client requesting a booking, including real card collection** via
  Stripe's Payment Element (a pre-built widget from Stripe — the card
  number never touches our server, Stripe handles that directly in the
  browser)
- A provider accepting/declining a booking request from their dashboard
- A provider editing their own profile (bio, rate, photo, service details)
- A provider creating and editing their own listings
- A client leaving a review on a completed booking, landing unpublished
  until staff approve it
- The full admin panel: approving providers, publishing reviews, viewing
  bookings and concerns

I ran all of the above against a real (SQLite) database before sending
this to you — including deliberately breaking things (e.g. a failed
Stripe call) to confirm the app cleans up after itself rather than
leaving broken half-created records behind.

## What's genuinely missing — be aware before you show a client

1. **Stripe webhooks.** Right now we trust the app's own view logic to
   update payment status. A production app should also listen for
   Stripe's webhook events (e.g. a card getting declined after the fact)
   to stay in sync. Not urgent for a first test with a couple of real
   providers, but needed before real launch.
2. **DBS check itself happens outside this app.** You (or an admin) mark
   a provider's `dbs_status` as Verified in the admin panel once a
   third-party DBS check clears — this platform tracks status, it
   doesn't run the check.
3. **Location-based search** — browse currently filters by category only,
   not by distance/postcode.
4. **Email notifications** — nobody gets emailed when a booking is
   requested, accepted, or declined yet; right now it's page-refresh only.

## Local setup — exact commands

```bash
# 1. Create a virtual environment (keeps this project's packages separate
#    from anything else on your machine)
python3 -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set up your environment file
cp .env.example .env
# open .env and paste in a real SECRET_KEY and your Stripe TEST keys

# 4. Create the database tables
python manage.py migrate

# 5. Create an admin account for yourself
python manage.py createsuperuser

# 6. Run it
python manage.py runserver
```

Visit `http://localhost:8000`. Log into `http://localhost:8000/admin/`
with the superuser account you just created — that's where you'll
approve providers and moderate reviews.

## A note on reading errors

You will hit error messages while running this — every developer does,
regardless of experience. Django's error pages are unusually readable:
they show you the exact line of code that broke and a full trace of how
it got there. If you get stuck on one, paste the whole error page text
to me and I'll walk through it in plain terms.

## Deployment (when you're ready — don't rush this)

- **App hosting:** Railway or Render both support Django out of the box
  and are cheap at low traffic (~£5-10/mo)
- **Database:** the same host's managed Postgres add-on
- **Static files:** Django needs `python manage.py collectstatic` run as
  part of deployment — Railway/Render's Django guides cover this exact
  step
- **Stripe:** switch `STRIPE_SECRET_KEY` etc. to your *live* keys only
  once you're ready to take real payments, and set up a webhook endpoint
  pointing at your deployed URL

I'd suggest not touching deployment until the card-collection piece
(item 1 above) is working locally — no point deploying a booking flow
that can't actually take a payment yet.



# Flori Home Circle

A UK marketplace where families book DBS-checked carers and cleaners directly.
Providers sign up, submit their DBS details, and are approved by an admin.
Payments run through Stripe Connect, with an 11.5% platform commission
(the provider keeps 88.5%).

## Stack
- Python / Django (server-rendered templates)
- Tailwind CSS (Play CDN in development)
- Stripe Connect (Express accounts, manual-capture PaymentIntents)
- SQLite locally, Postgres in production
- Docker + Gunicorn + WhiteNoise, deployed with Dokploy

## Project layout
- `accounts/` - custom user model, signup (with GDPR consent), login
- `marketplace/` - provider profiles, listings, bookings, reviews, concerns, browse and search
- `payments/` - commission maths (`pricing.py`) and Stripe services
- `templates/` - all HTML templates
- `static/` - site images

## Run it locally (Windows)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 8010
```
Then open http://127.0.0.1:8010 and the admin at http://127.0.0.1:8010/admin/.
Edit `.env` and set at least `SECRET_KEY`, and your Stripe **test** keys.

## Environment variables
See `.env.example` for the full list. Never commit a real `.env` file.

## Branches
- `staging` - test deployment; work and test here first
- `main` - production; only merge tested code from `staging`

## Admin workflow
1. A provider signs up and submits DBS details and a certificate photo.
2. Staff open the provider in `/admin/`, view the certificate (staff-only link),
   verify it (for example through the DBS Update Service), then set DBS status to
   Verified with verified and expiry dates.
3. Staff use the "Approve selected providers" action. Only approved providers
   with a current DBS appear in search.

## Maintenance commands
```
python manage.py check_dbs_expiry          # mark expired DBS checks
python manage.py purge_dbs_data --dry-run  # preview removal of old DBS data
python manage.py purge_dbs_data            # delete old DBS photos, numbers and dates of birth
```
Schedule both daily in production.

## Data protection
DBS certificate photos, certificate numbers and dates of birth are special-category
personal data. Certificates are stored in a private folder (`PRIVATE_MEDIA_ROOT`),
never served by URL, and only viewable by staff through an authenticated view.
Have the privacy policy, lawful basis and retention period reviewed by a qualified
adviser before launch.

## Status
Work in progress. Not yet built: Stripe webhooks, transactional emails,
provider and client dashboard improvements, private concerns form.