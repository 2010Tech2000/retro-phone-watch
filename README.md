# Retro phone watch

Prepared for Vinted Lithuania: listing prices up to €35, searches every two hours,
Discord delivery, no Vinted account or paid API required. Uses only Python's standard library.

Live dry-run on 28 December 2026 retrieved readable listings for all seven configured searches.
GitHub cloud access and Discord delivery still require a live deployment test.

## Deploy

1. Create a public GitHub repository and upload this folder's contents, including `.github`.
2. In your Discord alert channel, open Edit Channel → Integrations → Webhooks. Create a
   webhook and copy its URL. Keep that URL private; anyone with it can post in the channel.
3. In the GitHub repository, open Settings → Secrets and variables → Actions. Add a repository
   secret named `DISCORD_WEBHOOK_URL` with that URL. Do not put it in a source file or chat.
4. Open Actions → Retro phone watch → Run workflow. Check that the job succeeds and alerts arrive.
5. Scheduled checks then use `17 */2 * * *` (every two hours at minute 17, UTC).

Standard GitHub-hosted runners in public repositories are free under current GitHub terms.
Schedules can be delayed and may be disabled after 60 days without repository activity.
This is not a permanent uptime guarantee. No paid services or API subscriptions are configured.

## What the alerts mean

Each alert contains a listing title, listing price, link, visible condition information,
and a short note. Fees and shipping are additional. Cheap listings are candidates, not
verified resale bargains: no sold-price evidence, demand estimate, guaranteed functionality,
or profit calculation is available. Model variants, locks and condition need human review.
The first run sends up to 15 existing matches; subsequent runs can send remaining matches
and new finds. Old pending listings may have sold by the time you open them.

Edit `config.json` to adjust brands/models, exclusions, price cap or alert limit.
The initial searches are deliberately broad and can include newer phones and accessories.

Listings are read from public catalogue HTML. Vinted may block requests or change its layout;
such failures fail the workflow rather than claiming no deals were found. There are no proxy,
CAPTCHA or access-control bypasses. Vinted's terms restrict unauthorized bots/scraping.

Delivered IDs and pending alerts persist in seven-day GitHub artifacts. Losing or expiring
the state may cause repeated alerts. Failed delivery is retained for retry. A crash between
delivery and saving state can also cause a duplicate. Pending alerts are limited to the newest
2000 matches to prevent unbounded storage.

## Local checks

`python -m unittest -v`

`python watch.py --dry-run` fetches listings and prints findings without posting or saving state.

For live local delivery, set `DISCORD_WEBHOOK_URL` privately in the environment and run
`python watch.py`. GitHub needs no access to your PC once deployed.
