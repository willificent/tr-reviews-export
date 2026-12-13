# tr-reviews-export

Pull the reviews on a public TaskRabbit Tasker profile into JSON and CSV, with reviewer
names and dates attached, in about forty seconds. No browser, no login, no cookie.

I wrote this because I wanted my own reviews on my own site. The reviews page on a Tasker
profile is a Next.js app, and the list it renders comes from the site's own JSON endpoint.
Every "next page" click in the browser is a plain GET, so the whole list is a loop.

```
$ ./scrape_tr_reviews.py --slug william-s--162 --tasker 17288088 --out reviews.json
William S. | rating 5.0 | 847 tasks | 17 categories
unique reviews: 243 (171 with text) -> reviews.json, reviews.csv
```

## What you get

One row per review, newest first:

```json
{
  "id": 12329519,
  "date": "2026-12-13",
  "rating": 5,
  "name": "A. Client",
  "text": "..."
}
```

Rating-only reviews are kept with an empty `text` so the export is a complete record;
filter them out downstream if you only want quotes. The numeric `id` is the platform's
review id and is the right deduplication key.

## How it works

Two endpoints, both under the site's own Next.js API prefix:

```
# 1. profile: categories and the numeric tasker id
GET /next-api/trpc/page.tasker.profile?batch=1&input={"0":{"json":{"locale":"en-US","slug":"<slug>"}}}

# 2. reviews: one page at a time, per category
GET /next-api/trpc/page.tasker.categoryReviews?batch=1&input={"0":{"json":{
      "categoryId":514,"locale":"en-US","page":1,"taskerId":17288088}}}
```

The second returns `bff.reviews[]` (`poster.displayName`, unix `createdAt`,
`displayRating`, `message`) plus `bff.totalPages`. The `input` parameter is a tRPC
batch envelope; URL-encode the JSON and it is an ordinary GET.

The profile slug is the part after `/profile/` in the profile URL. `tr.co/<slug>` short
links 302 there. The numeric `taskerId` is the `bff.id` from call 1, so you never have to
find it by hand.

Paging is by category, not globally: a Tasker with 73 door-and-cabinet reviews and 46
plumbing reviews returns 73 on one list and 46 on another, and some reviews appear under
the skill they were booked as. Loop every category, dedupe on `id`.

If you ever need to rediscover this: load a profile in a browser, hook `window.fetch`,
click "2" in a skill's review pagination, and read the URL it calls.

## Ground rules

- **Your own profile.** This exists so a tradesperson can carry their own reviews to
  their own site. Pulling somebody else's review corpus to republish it is a different
  thing and not what the script is for.
- **Respect the rate limit.** The script sleeps 0.35s between requests. Don't remove it;
  243 reviews is roughly 45 requests and one person's browsing session.
- **Check the terms.** Automated collection is a contractual question between you and the
  platform, not a technical one. Read your agreement and decide for yourself. The endpoint
  is public; that does not make bulk use permitted.
- **Names are other people's data.** If you publish reviews, publish the ones you were
  given permission to show, and keep reviewer names to the form the platform already
  displays publicly (first name + last initial).

## Install

Python 3.9+. Standard library only.

```bash
git clone https://github.com/willificent/tr-reviews-export
cd tr-reviews-export
./scrape_tr_reviews.py --slug <your-slug> --tasker <your-numeric-id> --out reviews.json
```

`--pause` changes the delay between requests (default 0.35s). `--out` writes JSON and a
CSV beside it.

## License

MIT. No warranty; the endpoint is undocumented and can change or disappear without notice,
in which case the browser-tracing recipe above is the recovery path.
