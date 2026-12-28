# Retro phone watch

A selective collector watch for Vinted Lithuania, with a €35 listing cap and Discord delivery every two hours. Runs in GitHub Actions while your PC is off; no paid services or Vinted login are configured.

## Selection

- Recognizes specific classic Nokia/Symbian, Sony Ericsson, Samsung SGH, early Galaxy/HTC/Xperia, Lumia and classic Motorola models. Modern phones, accessories, bundles and ambiguous matches are excluded.
- Reads each finalist's description. Known defects, missing batteries and untested phones are treated as repair projects. Swollen-battery listings are excluded.
- Compares against other current listings for the same recognized model, without the €35 cap. Requires at least four other matching asks for a market comparison.
- For a seller-described working phone: at least 35% and €8 below the median ask, or a particularly low collection entry price (maximum €8, often lower by model).
- Unknown functionality requires at least 55% and €8 below matching asks.
- Repair candidates must cost €3 or less. At most one is sent per run.
- Maximum three alerts per check, ranked by qualification and price. Zero is a valid result. The old unranked backlog is discarded.

Current asking prices do not establish achieved sale prices, demand, or profit. Condition is based on seller text, not independently tested. Variants and refurbished examples may affect comparisons. Shipping and buyer protection are extra. Collection caps are personal filtering rules, not appraisals.

## Operation

Edit `config.json` for queries, listing cap and request/alert limits. Model patterns and collection caps live in `smart.py`. Each run inspects up to 16 finalist descriptions and makes at most six comparison searches. Descriptions cache for six hours and comparisons for 12 hours. Rejected listings are reconsidered after 12 hours or an asking-price change. Only successfully delivered IDs become seen; failed deliveries can retry. State persists in seven-day workflow artifacts. Expired/lost state or crashes can cause duplicates.

`python -m unittest -v` runs the parser, filter and scoring checks. `python watch.py --dry-run` prints qualified findings without posting. Live runs require the repository secret `DISCORD_WEBHOOK_URL`; never commit or post its value. Anyone possessing that URL can post to its Discord channel.

The workflow runs at minute 17 every two hours UTC. Standard GitHub-hosted runners in public repositories are free under current GitHub terms. Schedules may be delayed or disabled after 60 days without repository activity. Vinted may change/block access, and its terms restrict unauthorized bots/scraping. HTTP blocks fail the run; no proxy or CAPTCHA bypass is used.
