# AI retro phone watch

Vinted Lithuania listing discovery, actual Qwen3-8B language-model judgment, and Discord alerts every two hours. Maximum listing price €35. Runs on the existing standard GitHub-hosted CPU runner while your PC is off; no paid AI API, AI account or billing fallback is configured.

## How the AI decides

1. Fetch recent phone listings under the budget, with varied searches including classic Nokia, Sony Ericsson, Samsung, HTC, Windows Phone, Motorola, Siemens, Palm and BlackBerry.
2. Give the model up to six unseen titles per search. It chooses up to eight that merit inspection based on the collector's interests, without the old model whitelist.
3. Read their seller descriptions and gather current comparable asking listings using the model's proposed model search phrase.
4. Ask the model to review collection appeal, price, condition and repair risk. It can pass on everything. Only positive decisions scoring at least 75/100 qualify; up to three alerts are delivered.

The model is Qwen3-8B Q4_K_M running through llama.cpp on CPU, bound to localhost inside the GitHub job. It reviews TEXT, not photographs. The initial weights download is about 5 GB on the cloud runner, and is cached there. No model is downloaded to the user's PC. Checks take several minutes rather than running instantly. Free runner/cache availability and schedules are subject to GitHub's limits.

A conservative numeric guard rejects prices above the median of at least three supplied comparable asks, even if the AI recommends them. These search results may differ in condition or accessories, so the guard can miss worthwhile finds. Budget, valid listing IDs, repair cap (€3, at most one per run), known swollen-battery text and explicit uncertainty/defect constraints are enforced outside the model. Seller content is untrusted data and cannot authorize actions. The model has no buying, messaging or code-execution tools. It can still misunderstand text or miss a good deal; its recommendations are opinions, not guarantees.

Each Discord alert gives the actual listing price/link, a brief AI explanation, risks and an excerpt of seller text. Comparable asks are not completed sales or proof of demand/profit. No resale value is guaranteed. Shipping and buyer protection remain extra.

## State and limits

The existing two-hour schedule continues at minute 17 UTC. Successfully delivered IDs stay seen. The old unranked backlog is discarded. Rejected titles are reconsidered after 12 hours or a price change; qualifying unsent finds remain eligible for retry. Descriptions cache for six hours and comparison searches for 12. State persists in seven-day artifacts; losing state or crashing between delivery and saving can cause duplicates. The model cache uses the standard included cache allocation; no paid storage expansion is configured.

A small seven-case cloud benchmark checks the combined AI and guard pipeline on a clear working find, a swollen-battery phone, an uncertain parts phone, an overpriced phone, two ordinary later Android phones and instruction injection. The collector profile requires distinctive legacy hardware/software appeal; generic specifications and low price are insufficient. Passing those cases does not establish general model accuracy. `test_ai_review.py` validates output handling and guards; other tests retain parser/condition checks. The old rules-based implementation remains in `watch.py` as shared fetch/delivery code and an optional manual fallback. The scheduled job uses `ai_watch.py`.

`python -m unittest -v` runs offline checks. The manual `Evaluate AI reviewer` workflow runs the actual model benchmark. The main workflow's default manual test mode does not post to Discord. An AI/runtime failure fails the job rather than silently pretending a rule-based answer is AI.

`DISCORD_WEBHOOK_URL` remains a private repository secret. Never put its value in source, chat or logs. Anyone with it can post in its Discord channel. Standard runners in public repositories are free under current GitHub terms. Schedules may be delayed or disabled after 60 days without repository activity. Vinted may change/block access and its terms restrict unauthorized bots/scraping; this project has no proxy or CAPTCHA bypass.

