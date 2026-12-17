# Canonical AI crawler reference

This is the canonical crawler reference for every SEO/GEO skill in this
repo. Every crawler claim in a skill, workflow, or report must trace to a
bot listed here, and every bot listed here was verified against its
operator's official documentation (see the per-entry doc links and the
verification dates in the table below).

## Statistics & source-marker contract

This file and every other file under `skills/*/references/` is scanned by
`scripts/lint_stats.py` (run in CI). The contract: **every
statistic-looking number in a reference file must be followed, on the same
line, by a source marker**:

```
[source: <url>, <YYYY-MM-DD>, <status>]
```

- `<url>` — the URL the number comes from.
- `<YYYY-MM-DD>` — the publication date of that source.
- `<status>` — re-verification status: `verified` or `not-re-verified`.

Version numbers (`GPTBot/1.4`, `HTTP/1.1`, `v2`), dates, HTTP status
codes, IP addresses, and CIDR blocks are not statistics and are exempt.
The format is defined mechanically in `scripts/lint_stats.py` and tested
in `tests/test_lint_stats.py`.

## Capability vocabulary

- **Search citability** — the bot indexes/surfaces content so the site can
  appear in the operator's search or answer surfaces.
- **Training** — crawled content may be used to train foundation models.
  A training opt-out is a policy choice, never a visibility failure.
- **User-triggered fetch** — the bot fetches a page because a user asked
  the product to; robots.txt rules generally do not apply to these.

Never conflate search-citability bots with training bots. The
claim→bot table at the bottom of this file is the enforcement point.

## Omitted bots (documented, not guessed)

Per the repo's honesty contract, a bot whose behavior is **not documented
by its operator** is omitted here rather than guessed (the
`anthropic-ai` lesson from claude-seo). Bots from the ticket's list that
are omitted, and why:

- **Amazonbot** — omitted. Amazon publishes no official operator
  documentation describing the `Amazonbot` user-agent string, its
  governed capability, or its robots.txt behavior. (Checked
  docs.aws.amazon.com on 2026-12-17; the Knowledge Bases web-crawler
  docs describe a customer-configured crawl, not an operator-published
  bot identity with a documented capability.) A site blocking or allowing
  `Amazonbot` cannot be traced to a documented Amazon policy, so no
  claim may cite it.
- **FacebookBot** — omitted. Meta's official crawler documentation lists
  `facebookexternalhit`, `Meta-WebIndexer`, `Meta-ExternalAgent`,
  `Meta-ExternalAds`, and `Meta-ExternalFetcher` — but no bot named
  `FacebookBot`. The ticket's `FacebookBot` entry appears to be a stale
  community name; the documented equivalents (Meta-ExternalAgent for
  training, Meta-WebIndexer for AI-search citability) are listed in the
  "Related documented bots" section below so claims still have a correct
  target, but the name `FacebookBot` itself is not an operator-documented
  identity.
- **cohere-ai** — omitted. Cohere publishes no official documentation of
  a `cohere-ai` user agent, its capability, or robots.txt behavior
  (checked docs.cohere.com and cohere.com on 2026-12-17).

## Bot reference

Verification date for every entry: 2026-12-17, status: `verified`
against the linked operator documentation, except where noted.

### OpenAI

| Field | Value |
| --- | --- |
| Operator | OpenAI |
| User-agent | `OAI-SearchBot` |
| Capability | Search citability — surfaces websites in ChatGPT search results; sites opted out of `OAI-SearchBot` are not shown in ChatGPT search answers (they can still appear as navigational links) |
| Robots.txt obedience | Honored — OpenAI recommends allowing `OAI-SearchBot` in robots.txt; robots.txt updates take ~24 hours to propagate [source: https://platform.openai.com/docs/bots, 2026-12-17, verified] |
| Official docs | https://platform.openai.com/docs/bots |

Example UA string (version may change): `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36; compatible; OAI-SearchBot/1.4; +https://openai.com/searchbot`. Published IPs: https://openai.com/searchbot.json. A `robots.txt` marker may be appended to the UA when fetching robots.txt.

| Field | Value |
| --- | --- |
| Operator | OpenAI |
| User-agent | `GPTBot` |
| Capability | Training — crawls content that may be used to train OpenAI's generative AI foundation models; disallowing `GPTBot` indicates content should not be used for training |
| Robots.txt obedience | Honored — the `GPTBot` robots.txt token is the training opt-out mechanism |
| Official docs | https://platform.openai.com/docs/bots |

Example UA string: `Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.4; +https://openai.com/gptbot`. Published IPs: https://openai.com/gptbot.json.

| Field | Value |
| --- | --- |
| Operator | OpenAI |
| User-agent | `ChatGPT-User` |
| Capability | User-triggered fetch — visits web pages when ChatGPT users or Custom GPTs (including GPT Actions) act on a user's request; not used for automatic crawling, and not used to determine whether content may appear in Search |
| Robots.txt obedience | Not guaranteed — because the fetch is user-initiated, robots.txt rules may not apply |
| Official docs | https://platform.openai.com/docs/bots |

Full UA string: `Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot`. Published IPs: https://openai.com/chatgpt-user.json.

> Note: OpenAI's settings for `OAI-SearchBot` and `GPTBot` are independent;
> allowing one does not imply allowing the other. If both are allowed,
> OpenAI may use the results of one crawl for both purposes.

### Anthropic

All three Anthropic bots are documented in Anthropic's official privacy
center article "Does Anthropic crawl data from the web, and how can site
owners block the crawler?" (published 2026-11-04) [source:
https://privacy.claude.com/en/articles/8896518, 2026-11-04, verified].
Anthropic states its bots honor industry-standard robots.txt directives,
support the non-standard `Crawl-delay` extension, and do not circumvent
anti-crawling technologies. Published IP list:
https://claude.com/crawling/bots.json.

| Field | Value |
| --- | --- |
| Operator | Anthropic |
| User-agent | `Claude-SearchBot` |
| Capability | Search citability — navigates the web to improve search result quality for users; analyzes content to enhance relevance and accuracy of search responses. Disabling it may reduce visibility in user search results |
| Robots.txt obedience | Honored (Anthropic honors robots.txt directives for all its bots) |
| Official docs | https://privacy.claude.com/en/articles/8896518 |

| Field | Value |
| --- | --- |
| Operator | Anthropic |
| User-agent | `ClaudeBot` |
| Capability | Training — collects web content that may contribute to AI model training; restricting `ClaudeBot` signals the site's future materials should be excluded from training datasets. Since 2026-10-30 Anthropic also honors the IETF-draft machine-readable training-preference signal (draft-kelley-aipref); explicit robots.txt rules naming `ClaudeBot` take priority over the general signal |
| Robots.txt obedience | Honored; `Crawl-delay` supported |
| Official docs | https://privacy.claude.com/en/articles/8896518 |

| Field | Value |
| --- | --- |
| Operator | Anthropic |
| User-agent | `Claude-User` |
| Capability | User-triggered fetch — when users ask Claude questions, it may access websites with a `Claude-User` agent; site owners control which sites these user-initiated requests can reach |
| Robots.txt obedience | Honored (robots.txt naming the bot controls these fetches) |
| Official docs | https://privacy.claude.com/en/articles/8896518 |

### Google

Google documents its crawlers and fetchers in the Google Crawling
documentation. Common crawlers always obey robots.txt for automatic
crawls; user-triggered fetchers generally ignore robots.txt because a
user requested the fetch.

| Field | Value |
| --- | --- |
| Operator | Google |
| User-agent | `Googlebot` |
| Capability | Search citability — builds Google's search index; affects Google Search (including AI Overviews and AI Mode), Discover, Images, Video, News. Generative AI features retrieve from the Search index, so Search indexability governs citability in Google's AI surfaces |
| Robots.txt obedience | Always honored for automatic crawls |
| Official docs | https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers |

Example UA strings: `Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/W.X.Y.Z Mobile Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)` (smartphone) and the desktop variant; rarely bare `Googlebot/2.1 (+http://www.google.com/bot.html)`. Verification: [source: https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers, 2026-12-17, verified]. IPs published at https://developers.google.com/static/crawling/ipranges/common-crawlers.json.

| Field | Value |
| --- | --- |
| Operator | Google |
| User-agent | `Google-Extended` |
| Capability | Training — the robots.txt token is used in a control capacity for generative-AI training of Google's models (Gemini and Vertex AI grounding); it has no separate HTTP user-agent string, crawling is done with existing Google user agents. Disallowing `Google-Extended` opts content out of AI training while leaving Search crawling untouched |
| Robots.txt obedience | Honored (robots.txt-only control; no separate fetch identity) |
| Official docs | https://developers.google.com/crawling/docs/google-extended |

Google intends to support the shared machine-readable training
preference signal (`user-agent: __usage_ai-training`) in early 2027
[source: https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers, 2026-12-17, verified].

| Field | Value |
| --- | --- |
| Operator | Google |
| User-agent | `GoogleOther` |
| Capability | Research / internal products — the generic crawler used by various product teams for fetching publicly accessible content (e.g. one-off crawls for internal research and development); affects no specific product |
| Robots.txt obedience | Honored for automatic crawls (common-crawler category) |
| Official docs | https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers |

Companion image/video variants `GoogleOther-Image/1.0` and
`GoogleOther-Video/1.0` exist with the same non-product-specific role
[source: https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers, 2026-12-17, verified].

| Field | Value |
| --- | --- |
| Operator | Google |
| User-agent | `Google-Agent` |
| Capability | User-triggered fetch — used by agents hosted on Google infrastructure to navigate the web and perform actions upon user request |
| Robots.txt obedience | Not guaranteed — user-triggered fetchers generally ignore robots.txt because the fetch was requested by a user |
| Official docs | https://developers.google.com/crawling/docs/crawlers-fetchers/google-user-triggered-fetchers |

Uses IP ranges from user-triggered-agents.json; Google is also
experimenting with the Web Bot Auth protocol (`https://agent.bot.goog`
identity).

| Field | Value |
| --- | --- |
| Operator | Google |
| User-agent | `Google-GeminiNotebook` |
| Capability | User-triggered fetch — requests individual URLs that Gemini Notebook users provide as sources for their projects (successor of `Google-NotebookLM`, supported until August 2026) |
| Robots.txt obedience | Not guaranteed — user-triggered fetcher |
| Official docs | https://developers.google.com/crawling/docs/crawlers-fetchers/google-user-triggered-fetchers |

Example UA: `Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36 (compatible; Google-GeminiNotebook; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-gemininotebook)` (desktop; mobile variant exists).

### Apple

- **Applebot / Applebot-Extended — omitted.** Apple publishes no official
  documentation naming the `Applebot` or `Applebot-Extended` user-agent
  strings, their governed capabilities, or their robots.txt behavior
  (support.apple.com and developer.apple.com checked 2026-12-17; web
  search was unavailable during this verification pass, and no
  operator-published URL could be confirmed). Per the honesty contract,
  both are omitted rather than guessed. Skills must not make
  citability/training claims for Apple surfaces from this reference;
  Apple-Surface readiness is qualitative and labeled not measured.

### Perplexity

Perplexity's official crawler documentation lists `PerplexityBot` and `Perplexity-User`, each setting independent; changes take up to 24 hours to propagate [source: https://docs.perplexity.ai/guides/bots, 2026-12-17, verified].

| Field | Value |
| --- | --- |
| Operator | Perplexity |
| User-agent | `PerplexityBot` |
| Capability | Search citability — designed to surface and link websites in search results on Perplexity; explicitly **not** used to crawl content for AI foundation models |
| Robots.txt obedience | Honored — allow `PerplexityBot` in robots.txt and permit the published IP ranges to appear in Perplexity search results; changes take up to 24 hours [source: https://docs.perplexity.ai/guides/bots, 2026-12-17, verified] |
| Official docs | https://docs.perplexity.ai/guides/bots |

Example UA: `Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)`. Published IPs: https://www.perplexity.ai/perplexitybot.json.

| Field | Value |
| --- | --- |
| Operator | Perplexity |
| User-agent | `Perplexity-User` |
| Capability | User-triggered fetch — when users ask Perplexity a question it may visit a web page to help answer accurately and link it in the response; not used for web crawling or training |
| Robots.txt obedience | Generally ignored — since a user requested the fetch, this fetcher generally ignores robots.txt rules |
| Official docs | https://docs.perplexity.ai/guides/bots |

Example UA: `Mozilla/5.0 (compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)`. Published IPs: https://www.perplexity.ai/perplexity-user.json.

### Meta

Meta's official web-crawlers documentation (the ticket's `FacebookBot`
maps onto these; see the omission note above) [source:
https://developers.facebook.com/docs/sharing/webmasters/web-crawlers,
2026-12-17, verified]:

- `Meta-WebIndexer` — **search citability**: navigates the web to improve
  AI search result quality; allowing it in robots.txt helps Meta cite and
  link content in Meta's AI products.
- `Meta-ExternalAgent` — **training**: crawls the web for use cases such
  as training foundation AI models.
- `Meta-ExternalFetcher` — **user-triggered fetch**: fetches individual
  links at a user's request; may bypass robots.txt.
- `FacebookExternalHit` — link-preview crawler for content shared on Meta
  apps; may bypass robots.txt during security/integrity checks.

Robots.txt is the documented control mechanism for all of them; changes may take up to 24 hours to take effect [source: https://developers.facebook.com/docs/sharing/webmasters/web-crawlers, 2026-12-17, verified].

### Amazon

Omitted — see "Omitted bots" above. No operator-documented `Amazonbot`
identity exists to cite.

### Common Crawl

| Field | Value |
| --- | --- |
| Operator | Common Crawl (non-profit) |
| User-agent | `CCBot` |
| Capability | Training / research — crawls the public web to build the open Common Crawl dataset, widely used for research and model training; CCBot is not a search-citability bot |
| Robots.txt obedience | Honored — checks robots.txt first, supports `Crawl-delay` and `Disallow: /`; an opt-out registry also exists |
| Official docs | https://commoncrawl.org/faq/ |

UA string: `CCBot/2.0 (https://commoncrawl.org/faq/)` (legacy
`CCBot/1.0 (+https://commoncrawl.org/bot.html)`). Current IP ranges
published at https://index.commoncrawl.org/ccbot.json with reverse DNS
`crawl.commoncrawl.org` [source: https://commoncrawl.org/faq/,
2026-12-17, verified].

### ByteDance

- **Bytespider — omitted.** ByteDance/TikTok publish no official crawler
  documentation naming the `Bytespider` user agent, its governed
  capability, or robots.txt behavior (bytedance.com and
  tiktok.com/legal checked 2026-12-17). Omitted rather than guessed.

### Cohere

- **cohere-ai — omitted.** See "Omitted bots" above.

## Claim → bot table

Every citability or training claim in a skill, workflow, or report must
reference exactly the bot that governs it. A claim may only cite the
governing bot — never a training bot for a search claim, never vice
versa.

| Claim | Governing bot (check this) | Never cite |
| --- | --- | --- |
| "Citable in ChatGPT Search" | `OAI-SearchBot` robots.txt status | `GPTBot` (training), `ChatGPT-User` (user-triggered) |
| "Citable in Google AI Overviews / AI Mode" | `Googlebot` indexation status (generative features retrieve from the Search index) | `Google-Extended` (training control), `GoogleOther` |
| "Citable in Perplexity" | `PerplexityBot` robots.txt status | `Perplexity-User` (user-triggered) |
| "Citable in Claude search surfaces" | `Claude-SearchBot` robots.txt status | `ClaudeBot` (training), `Claude-User` |
| "Citable in Meta AI products" | `Meta-WebIndexer` robots.txt status | `Meta-ExternalAgent` (training) |
| "Citable in Apple surfaces (Siri, Spotlight)" | — nothing documented; not measurable, report as not measured | `Applebot`, `Applebot-Extended` (omitted — undocumented) |
| "Content may be used for OpenAI training" | `GPTBot` robots.txt status | `OAI-SearchBot` |
| "Content may be used for Google AI training (Gemini/Vertex)" | `Google-Extended` robots.txt status | `Googlebot` (Search opt-out ≠ training opt-out) |
| "Content may be used for Anthropic training" | `ClaudeBot` robots.txt status (+ the aipref training-preference signal) | `Claude-SearchBot` |
| "Content may be used for Meta training" | `Meta-ExternalAgent` robots.txt status | `Meta-WebIndexer` |
| "Content included in the open research corpus" | `CCBot` robots.txt status | any search-citability bot |
| "Page fetched when a user asks the product" | `ChatGPT-User` / `Claude-User` / `Perplexity-User` / `Google-Agent` / `Google-GeminiNotebook` / `Meta-ExternalFetcher` (user-triggered; robots.txt generally not applied) | any training or citability bot |

Training opt-outs (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended
when documented, Meta-ExternalAgent, CCBot) are **policy findings, never
visibility failures**. A site that blocks a training bot while allowing
the corresponding search-citability bot is exercising documented,
independent controls — report it as a policy choice, not a problem.

## llms.txt rule

Presence of `llms.txt` is **reported for completeness with zero score
weight**. Justification: Google's official guide "Optimizing your website
for generative AI features on Google Search" states that Google Search
does not use llms.txt files and that creating them "will neither harm nor
help your site's visibility or rankings in Google Search" [source:
https://developers.google.com/search/docs/appearance/ai-optimization-guide,
2026-12-17, verified]. An llms.txt file may still be recommended for
non-Google surfaces (other operators' tools may consume it), but that is
a qualitative recommendation, never a scored lever.