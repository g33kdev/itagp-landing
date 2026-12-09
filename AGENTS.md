# AGENTS.md

This file provides guidance to AI coding agents working with code in this repository.

## What this is

The landing page for **Is That a Good Price** (ITAGP), the offline iOS/Android price tracking app by g33kdev, served at itagp.g33kdev.com. It is a Jekyll static site built from Emil Baehr's "Automatic App Landing Page" GitHub Pages theme; `README.md` describes that template, not this site. GitHub Pages builds and deploys it from the `release` branch. There is no build script, test suite or linter.

There are two branches. Work goes into `main`, through a pull request from a feature branch. To publish, open a pull request that merges `main` into `release`. Never commit to `release` directly, so it stays a copy of a point in `main`'s history.

## Commands

Local preview (uses the `github-pages` gem, so the result matches the GitHub Pages build):

```sh
bundle install
bundle exec jekyll serve        # http://localhost:4000, output goes to _site/ (gitignored)
bundle exec jekyll build        # one-off build; use it to check for Liquid/Sass errors
```

## Architecture

- **`_config.yml` drives almost everything.** App info (`ios_app_id`, `play_app_id`, store links, name, price, description), the Google Analytics ID, contact info, the `features` list, and all theme colors live here. The bottom section holds the Jekyll config: the `pages` collection is output at `/:path/`, and markdown is rendered with kramdown.
- **Colors flow from config into Sass.** `main.scss` has empty front matter so Jekyll runs Liquid on it. Liquid turns `site.*` config values into Sass variables, then the file imports the partials in `_sass/` (`base`, `layout`, `github-markdown`). To change a color, edit `_config.yml`, not the Sass.
- **Two layouts.** `index.html` uses `_layouts/default.html`, which renders the landing page: an iPhone preview, the app info, and the `features.html` and `footer.html` includes. Pages in `_pages/` use `_layouts/page.html`, which renders the markdown inside a `markdown-body` article.
- **`_includes/head.html` holds the SEO and sharing tags.** It adds app-link, Open Graph and Twitter card meta tags (from `ios_app_id`, `play_app_id`, `page_title`, `card_image`), the Smart App Banner when `enable_smart_app_banner` is set, and loads Google Analytics when `google_analytics_measurement_id` is set.
- **The iTunes lookup mostly fills blanks.** `_includes/appstoreimages.html` calls the iTunes lookup API at runtime with `ios_app_id` and fills in the icon, name, price and App Store link only where the matching `_config.yml` field is empty. This site sets all of them, so the config values win. The favicon is the exception: it is always replaced with the App Store artwork.
- **The device preview is picked from static files.** `_includes/screencontent.html` loops over `site.static_files`. It shows any image in `assets/screenshot/`, or, if `assets/videos/` holds a video file, it hides the screenshot and adds `<source>` tags (`.mp4`/`.mov` are added as video/mp4, plus `.ogg` and `.webm`). The device frame image is `assets/<device_color>.png`.
- **Header nav comes from page front matter.** `_includes/header.html` lists every page in `site.pages` with `include_in_header: true`, using its `title`, plus a "Press Kit" link if `presskit_download_link` is set.

## Content pages

- `_pages/changelog.md` is the "What's New" page at `/changelog/`. (The README calls this file `CHANGELOG.md`, but the real file is `_pages/changelog.md`.) Update it with the `update-changelog` skill in `.agents/skills/` (`.claude/skills` is a symlink to it). The skill adds `### **Version X.Y.Z**` entries under a `## Changelog` heading, newest first, from the `mobile_offline-vX.Y.Z` tags in `g33kdev/itagp`.
- `_pages/privacypolicy.md` is the privacy policy, with `include_in_header: false`.
- `_pages/app-ads.txt` is the AdMob `app-ads.txt` file. It has no front matter, so Jekyll copies it as is to `/app-ads.txt`.
- Add a page by creating a new `.md` file in `_pages/` with `layout: page`, `title`, and `include_in_header`.
