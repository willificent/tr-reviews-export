#!/usr/bin/env python3
"""Export the reviews shown on a public TaskRabbit Tasker profile.

    ./scrape_tr_reviews.py --slug example-tasker-42 --tasker 12345678 --out reviews.json

Writes reviews.json plus reviews.csv beside it: one row per review, newest first,
with the reviewer name as the platform displays it, the date, the star rating and
the text. Standard library only.

The profile page is a Next.js app; its review lists come from the site's own tRPC
endpoints. Both are plain GETs:

    page.tasker.profile          {locale, slug}                     -> bff.id, bff.categories[].id
    page.tasker.categoryReviews  {categoryId, locale, page, taskerId} -> bff.reviews[], bff.totalPages

See README.md for the request shapes and for the ground rules on whose reviews you
may pull.
"""

import argparse
import csv
import datetime
import json
import pathlib
import time
import urllib.parse
import urllib.request

API = "https://www.taskrabbit.com/next-api/trpc/"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")


def trpc(procedure, payload, timeout=30):
    """One tRPC batch call, unwrapped to its JSON result."""
    encoded = urllib.parse.quote(json.dumps({"0": {"json": payload}}))
    request = urllib.request.Request(
        API + procedure + "?batch=1&input=" + encoded,
        headers={"User-Agent": UA, "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode())[0]["result"]["data"]["json"]["bff"]


def local_date(unix_ts):
    try:
        from zoneinfo import ZoneInfo
        moment = datetime.datetime.fromtimestamp(unix_ts, ZoneInfo("America/Chicago"))
    except Exception:
        moment = datetime.datetime.fromtimestamp(
            unix_ts, datetime.timezone(datetime.timedelta(hours=-6)))
    return moment.strftime("%Y-%m-%d")


def main():
    parser = argparse.ArgumentParser(description="Export reviews from a public TaskRabbit profile.")
    parser.add_argument("--slug", required=True, help="profile slug, e.g. example-tasker-42")
    parser.add_argument("--tasker", required=True, type=int, help="numeric tasker id (bff.id)")
    parser.add_argument("--out", default="reviews.json", help="JSON output path (CSV goes beside it)")
    parser.add_argument("--pause", type=float, default=0.35, help="seconds between requests")
    args = parser.parse_args()

    profile = trpc("page.tasker.profile", {"locale": "en-US", "slug": args.slug})
    rating = (profile.get("rating") or {})
    print("%s | rating %s | %s tasks | %d categories"
          % (profile.get("displayName"), rating.get("average"),
             profile.get("taskCount"), len(profile.get("categories") or [])))

    reviews, per_category = {}, {}
    for category in profile.get("categories") or []:
        page, collected, total, pages = 1, [], None, 1
        while True:
            body = trpc("page.tasker.categoryReviews",
                        {"categoryId": category["id"], "locale": "en-US",
                         "page": page, "taskerId": args.tasker})
            collected.extend(body["reviews"])
            total, pages = body.get("totalReviews"), body.get("totalPages") or 1
            if page >= pages:
                break
            page += 1
            time.sleep(args.pause)
        per_category[category["name"]] = total
        for review in collected:
            reviews.setdefault(review["id"], review)
        time.sleep(args.pause)

    rows = [{
        "id": review["id"],
        "date": local_date(review["createdAt"]),
        "rating": review["displayRating"],
        "name": (review.get("poster") or {}).get("displayName"),
        "text": (review.get("message") or "").strip(),
    } for review in reviews.values()]
    rows.sort(key=lambda row: (row["date"], row["id"]), reverse=True)

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=1, ensure_ascii=False))

    csv_path = out.with_suffix(".csv")
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["date", "name", "rating", "text", "id"])
        writer.writeheader()
        writer.writerows(rows)

    print("unique reviews: %d (%d with text) -> %s, %s"
          % (len(rows), sum(1 for row in rows if row["text"]), out, csv_path))
    print("per category:", json.dumps(per_category))


if __name__ == "__main__":
    main()
