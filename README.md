# Stream Route Review

An offline handoff check for an authorized event viewing route. A legitimate weekly listing, a current subscription, and a later replay do **not** prove access to a specific live event.

Runs with Python 3.10+ and no dependencies:

```sh
python stream_route.py example-hold.json
python stream_route.py example-review.json
```

Both examples are fictional. The first has a valid-looking rights announcement and three different routes (another market's weekly show, this market's weekly show and a later replay), but no platform ticket confirmation for the exact live event. It returns HOLD. The second adds that separate exact confirmation and returns REVIEW. Neither result tests playback.

## Set up an operator record

1. Copy the JSON example. Define a route with the exact event ID, market code, mode, provider, proposed access type and UTC viewing window. Windows are start-inclusive and end-exclusive. Use `live` and `replay` separately. Access types: `free`, `subscription`, `event-ticket`, `subscription-and-ticket`.
2. Use `as_of` for the time of review and `max_age_days` for your freshness policy. The program uses the supplied timestamp, not the current clock. Update it before each real handoff.
3. Read official sources yourself. For each note, record the source role (`rights-holder`, `platform`, `directory`, `other`), opaque publisher reference, observation time, route details and coverage window. Use `confirmed` only when the source records the exact terms, otherwise `unknown` or `unavailable` with null access. Keep source URLs and supporting captures in your authorized records outside the input.
4. Change the route revision whenever the plan changes, and recheck before labeling evidence with that new revision. No historical record automatically becomes current; the program rejects a mismatching revision label.
5. Read the conflicts, missing roles and excluded evidence. If two fresh, full-window first-party records support the exact terms and there is no current conflict, the decision is REVIEW, not approval, authorization, or assurance that an account can play it.

Exit codes: 0 = REVIEW; 2 = HOLD; 1 = malformed input. No playback, subscription, purchase, upload, redirect or provider account operation. This tool does not authenticate labels as sources, verify identities or independence, issue legal advice or find unofficial streams. Use opaque values only.

## Why this check matters

AEW's [Hulu Japan announcement](https://www.allelitewrestling.com/news/all-elite-wrestling-programming-to-begin-streaming-exclusively-on-hulu-japan-beginning-november) and [Hulu Japan's release](https://news.hulu.jp/aew/) are an example of a territory-specific change where weekly streaming and a live ticket are separate. The source pages are context, not a live route database or current access recommendation.

[WhereSports](https://wheresports.com/wrestling/) provides schedule and broadcaster discovery. This project deliberately does not replace a directory: it checks an operator-supplied claim for one event, territory, viewing mode, access type and full time window. No head-to-head performance claim.

MIT · walker512
