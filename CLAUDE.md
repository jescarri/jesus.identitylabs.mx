# jesus.identitylabs.mx

Hugo blog using the Blowfish theme as a Hugo module. Pushing to `main` deploys to GitHub Pages.

## SEO rules

These come from a site audit. They apply to every page you add or edit.

### Front matter

- **Description, 70-160 characters, unique to the page.** Posts set `summary`; standalone and section pages (`about`, `resume`, `_index.md`) set `description`. If both exist, `summary` wins. `summary` also feeds RSS and site search, so write it for readers. A page with neither gets no meta description: the site-wide one in `languages.en.toml` belongs to the home page only.
- **Title, 60 characters or less, important words first.** `title` is also the visible headline. When a longer headline reads better, keep it and add a short `seoTitle` for the `<title>` tag. Leave the site name out of both: `head.html` appends it when the result fits in 60.
- **Claims match the post.** Take numbers, part names and causes in titles and descriptions from the post body.

```toml
title = 'Building a cheap and standalone ESP32 APRS Tracker: Five Years of Iteration'
seoTitle = "Building a Cheap, Standalone ESP32 APRS Tracker"
summary = "Five years and three iterations of a standalone ESP32 and DRA818V APRS tracker, cheap enough to lose on a high-altitude balloon flight."
```

### Body

- **Headings start at `##`.** The theme renders `title` as the page's only H1. Nest with `###` below that. `#` comments inside code fences are fine.
- **Every image has alt text** saying what it shows: `![alt](file.png)` or `{{< figure src="..." alt="..." >}}`. Use `alt=""` only for pure decoration.
- **Placeholder or very short pages stay out of search.** Expand them with useful content, or set both `robots = "noindex, follow"` and `xml = false` (the theme's switch for leaving a page out of the sitemap). Example: `content/blog/hello-world/index.md`.

### Theme overrides

`layouts/partials/head.html` and `layouts/partials/home/hero.html` are copies of the theme's files, with local changes marked `OVERRIDE`. Fix template-level SEO problems there, once, instead of page by page. When upgrading Blowfish, copy the new versions and reapply the `OVERRIDE` blocks.

### Check before finishing

Build with the production flags and inspect the rendered HTML of every page you touched (all pages after a template or config change):

```bash
out=$(mktemp -d) && hugo --minify -d "$out"
rg -oU '<title>[^<]*|<meta name="?description"?[^>]*>|<meta name="?robots"?[^>]*>|<h1|<img[^>]*>' "$out/blog/<slug>/index.html"
```

Drafts and future-dated posts are skipped, so add `-D -F` to check those. Done means each page has one `<h1`, a title of 60 characters or less, a unique description of 70-160 characters, and an `alt` on every `<img>` (`--minify` prints an empty one as a bare `alt`).
