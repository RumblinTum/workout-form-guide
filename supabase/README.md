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
3. Check the results of the verification queries at the bottom (the SQL Editor shows the
   last result; select each query and run it on its own to see each one):
   - a) `wfg_kv` and `wfg_history` both show `rowsecurity = true`.
   - b) 6 policies are listed (kv: read/insert/update/delete; history: read/insert).
     History has no update/delete policy on purpose: it's append-only.
   - c) Exactly two grant rows: `wfg_history | authenticated | INSERT, SELECT` and
     `wfg_kv | authenticated | DELETE, INSERT, SELECT, UPDATE`. Nothing for `anon`.
     (Supabase normally grants every API role *all* privileges on new tables, TRUNCATE
     included; the script revokes those first and grants back only what the app uses.)
   - d) Exactly 6 rows, all for `authenticated`, matching c).
   - e) `false, false, false, false`.
   - e2) 3 triggers: `wfg_history_cap_rows`, `wfg_kv_cap_rows`, `wfg_kv_keep_newest`.
   - e3) 1 row: `wfg_history_entry_size`.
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
   - **Project URL**: exactly `https://<project-ref>.supabase.co`, for example
     `https://abcdefghijklmnop.supabase.co`. No path (not `.../rest/v1`), no spaces. A
     trailing slash or capital letters are tolerated. If the value is malformed, sync just
     stays off: the app shows no Sync section, and the browser console says
     `Sync is off: SUPABASE_URL must look like …`.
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

## The sync library (vendored, integrity-checked)

The app doesn't load anything from a CDN. supabase-js is committed to this repo as a single
self-contained file. It's loaded only when sync is configured, and only on a device that is
signed in or asks for a sign-in code. The `<script>` carries Subresource Integrity, so the
browser refuses to run it if a single byte differs.

| | |
|---|---|
| File | `vendor/supabase-js-2.119.2.umd.js` (221,417 bytes) |
| Package | `@supabase/supabase-js@2.119.2` (npm `latest` when vendored, 2026-11-29), file `dist/umd/supabase.js` |
| Downloaded from | <https://registry.npmjs.org/@supabase/supabase-js/-/supabase-js-2.119.2.tgz> (tarball integrity `sha512-4HvF4G2DwdqjmwPBpz9RHnXWfdK0wSkw4yBhxe64CdeF8gdxsTF9WZuHFuNWtQnHllq71ZDyAghr4Q8nC0m/NA==`, matches the registry's published value) |
| Cross-checked against | <https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.119.2/dist/umd/supabase.js> (byte-identical) |
| sha256 | `8816af04d9915dbba1882d6f84f0b402dc40268063a63d9c66d24f52f371c263` |
| SRI (`SUPABASE_JS_SRI` in `index.html`) | `sha384-A97u3Qnt9GZHURO9YJZRe7VQgGUeFzcv6I1oIGnUTxQrCxnpQMwR0/G8F2zt9abZ` |

Check the file: `sha256sum vendor/supabase-js-2.119.2.umd.js`. To upgrade, download the new
`dist/umd/supabase.js` from the npm tarball, save it as `vendor/supabase-js-<version>.umd.js`,
then update `SUPABASE_JS`, `SUPABASE_JS_SRI` (`openssl dgst -sha384 -binary FILE | base64`)
and this table.

## 6. Close sign-ups once the family is in

The project URL and anon key are public (they're in `index.html`), so while sign-ups are open
anyone can request a code for their own email and get an account. RLS keeps them out of your
data, and `schema.sql` caps every account (2,000 settings/workout rows, 5,000 history entries,
200,000 characters per value), but a stranger could still use up free-tier space. So:

1. Have **everyone in the family sign in once** on any device (that creates their account).
   Check **Authentication → Users**: each person should be listed.
2. **Authentication → Sign In / Providers** (in older dashboards: **Authentication → Settings**):
   turn **off** **Allow new users to sign up**, and click **Save**.
3. Existing people keep signing in with a code as before. A new email gets no code; the app says new
   sign-ups are turned off.

**To add someone later:** turn **Allow new users to sign up** back on, have them sign in once,
then turn it off again.

## 7. Free-tier email limit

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
- **A finished workout always wins** over an unfinished copy or a deletion of the same
  workout (same day, Home/Gym and date). This holds whatever the timestamps say, both in
  the app and in the database trigger. So a device that never saw the finished workout,
  for example one that started the same workout and then tapped "Start this workout
  over", can't erase it.
- **First sign-in on a device** uploads whatever is already on it, so nothing is lost:
  - The app first saves an automatic copy of the device's data. **About → Your data →
    Download this device's data from before sync** gives it back as a normal backup file.
  - Weights and rest times are merged per exercise. Where both sides have a value for the
    same exercise, the more recently edited one wins (the account's copy for data saved
    before sync existed).
  - The earliest "first workout" date is kept.
  - Deletions made on the device while it was signed out are dropped, not uploaded.
- **Import while signed in** merges instead of replacing. It adds anything in the backup
  that's missing (workouts, history entries, weights or rest times for other exercises,
  other settings), on this device and in the account. It never deletes anything, and it
  never overwrites a newer value. To fully replace a device's data with a backup, sign
  out first and import. Imported data then counts as old: at the next sign-in, the
  account's newer values win.
- **Several tabs** of the app on one device share the same data. Sync runs in one tab at
  a time, and every step re-reads the shared state, so tabs don't undo each other's edits.
  Signing out in one tab signs out the others.
- **Items too large to sync** (a value over 200,000 characters or a history entry over
  4,000, which the app never normally produces), or rows the database refuses (for example
  once an account reaches the 2,000-row / 5,000-entry limit, decades of normal use), stay on
  the device only. The sync status says how many there are. They don't block the rest
  of the sync and don't trigger the sign-out warning.
- **Sign out** uploads pending changes first. If it can't (for example you're
  offline), it asks before going ahead. It then removes this person's workout
  data from the device, so the next person starts clean. Their data is still in
  their account and comes back when they sign in again.
- If someone else signs in on a device where the previous person's session simply
  expired, the app warns first. If the previous person has changes that never uploaded,
  the warning says so: press **Cancel** and have them sign in again to save those changes.

### Known trade-offs

- **Clock skew.** "Most recent edit" is judged by the device clocks. Each device also
  keeps its own timestamps ahead of every change it has already downloaded, so a device
  whose clock runs slow still beats anything it has seen. But if two devices edit the same
  setting before either one syncs, the device with the later clock wins, even if that
  edit was really made first. Finished workouts and history aren't affected.
- **Old history entries with identical content.** History entries saved before sync was
  set up get an id made from their content (day, Home/Gym, date and set counts), so the
  same entry on two devices, or in a restored backup, isn't counted twice. The flip side:
  two genuinely different pre-sync workouts with identical day, mode, date and counts, one
  on each device, merge into one. Workouts finished after sync is configured get random
  ids and never collide.
- Each sync downloads all of the account's rows. That's fine for one family's workouts
  on the free tier, but it isn't incremental.
