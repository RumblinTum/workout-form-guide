# Cross-device sync (Supabase): setup

Sync is **off** until you paste two values into `index.html`. Until then the app
makes no network calls and works exactly as before. The demo (`demo/`) never
syncs, whatever you put in the config.

Everything in this folder is public (GitHub Pages serves the repo). That's fine:
it holds no secrets.

## 1. Create the Supabase project

1. Go to <https://supabase.com>, click **Start your project**, and sign up (GitHub or email).
2. **New project**:
   - Name: `workout-form-guide`
   - Database password: click **Generate**, then save it in your password manager right away.
     It's shown once. The app never uses it; you'd only need it for direct database access.
   - Region: **East US (North Virginia)** (`us-east-1`), or the closest US region listed.
   - Plan: **Free**.
3. Wait about 2 minutes for it to provision.

## 2. Create the tables and security rules

1. Left sidebar: **SQL Editor**, then **New query**.
2. Paste the whole of [`schema.sql`](schema.sql) and click **Run**.
3. Check the results of the two verification queries at the bottom:
   - `wfg_kv` and `wfg_history` both show `rowsecurity = true`.
   - 6 policies are listed (kv: read/insert/update/delete; history: read/insert).
     History has no update/delete policy on purpose: it's append-only.
4. Optional extra check: run the commented-out `set role anon; ...` block. A
   "permission denied" error is the **correct** result.

## 3. Turn on email sign-in with a 6-digit code

The app signs people in with a one-time code they type into the app. It does
not use magic links, because on iPhone a link opens Safari instead of the
home-screen app, and the app stays signed out.

1. **Authentication → Sign In / Providers → Email**: make sure **Email** is enabled.
   - **Confirm email**: leave it on (the default). With code sign-in, typing
     the code is itself the confirmation.
   - **Email OTP Expiration**: 600 seconds (10 min) is a reasonable value.
   - **Email OTP Length**: 6. The app expects exactly 6 digits.
2. **Authentication → Emails → Templates**. Edit **both** of these templates so
   they send the code (`{{ .Token }}`) instead of a link (`{{ .ConfirmationURL }}`):
   - **Magic Link** (used when an existing user signs in)
   - **Confirm signup** (used the first time an email address signs in)

   Example subject: `Your Workout sign-in code`

   Example body:

   ```html
   <h2>Your sign-in code</h2>
   <p>Enter this code in the Workout app:</p>
   <p style="font-size:28px;font-weight:bold;letter-spacing:4px">{{ .Token }}</p>
   <p>It expires in 10 minutes. If you didn't ask for it, ignore this email.</p>
   ```

   If a template still contains `{{ .ConfirmationURL }}` instead of `{{ .Token }}`,
   people get a link and no code, and can't sign in from the app.

## 4. URL configuration

**Authentication → URL Configuration**:

- **Site URL**: `https://rumblintum.github.io/workout-form-guide/`
- **Redirect URLs**: add the same URL. While testing locally you can also add
  `http://localhost:8765/`. This is an allow-list, not a secret.

Code sign-in doesn't use redirects, but setting these keeps any link Supabase
does send pointing at the app rather than at `localhost:3000`.

## 5. Paste the URL and anon key into the app

1. Go to **Project Settings → API** (or **Data API** plus **API Keys**, depending on the dashboard version).
2. Copy exactly two values:
   - **Project URL**: looks like `https://abcdefghijklmnop.supabase.co`
   - **anon public** key (labelled *anon* / *public*, or a *publishable* key starting `sb_publishable_`)
3. **Never** copy the `service_role` / *secret* key. It bypasses every security
   rule in `schema.sql`. It must never appear in `index.html`, in a commit, or in
   a chat message.
4. Open `index.html` and find the `SYNC CONFIG` block near the top of the main `<script>`:

   ```js
   const SUPABASE_URL = "https://YOUR-PROJECT-REF.supabase.co";
   const SUPABASE_ANON_KEY = "YOUR-ANON-PUBLIC-KEY";
   ```

   Replace both placeholders. There's no separate on/off switch: sync turns on
   by itself once both values are real. To turn it off again, put the
   placeholders back.
5. Commit and push. **About the plan → Your data** now has a **Sync** section:
   enter your email, tap **Email me a code**, type the 6-digit code, and you're
   signed in.

The anon key is designed to be public. It can only do what the RLS policies
allow: a signed-in user reads and writes their own rows, and nothing else.

## 6. Free-tier email limit

Supabase's built-in email sender is meant for testing and is heavily
rate-limited (only a few auth emails per hour across the whole project). That's
fine for occasional family sign-ins. If the app says *"Too many emails sent"*,
this limit is why: wait an hour, or add your own SMTP provider under
**Authentication → Emails → SMTP Settings** (Resend, Postmark, SES, etc.), which
removes the shared limit. You don't need it to get started.

## How sync behaves

- The device's own storage is still the source of truth. The app never waits
  on the network; changes upload a couple of seconds later, in the background.
- Offline changes are remembered and upload when the device is back online
  (also when the app is reopened or brought to the front).
- Settings, weights and workouts in progress: the most recent edit wins.
  Workout history from all devices is combined, and nothing is ever deleted from it.
- First sign-in on a device uploads whatever is already on it, so nothing is lost.
- **Sign out** uploads pending changes first. If it can't (for example you're
  offline), it asks before going ahead. It then removes this person's workout
  data from the device, so the next person starts clean. Their data is still in
  their account and comes back when they sign in again.
