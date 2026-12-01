# blackdog0403.github.io

Personal blog at <https://blackdog0403.github.io>, built with Jekyll 4 and the
[Chirpy](https://github.com/cotes2020/jekyll-theme-chirpy) theme (gem
`jekyll-theme-chirpy` ~> 7.6). GitHub Actions builds and deploys it on every push
to `master` (`.github/workflows/pages.yml`).

## Run locally

Ruby 3.3 and Bundler:

```sh
bundle install
bundle exec jekyll serve --host 127.0.0.1
```

## Layout

| Path | What it is |
| --- | --- |
| `_posts/` | Posts. URLs are `/:categories/:title/` (not Chirpy's `/posts/:title/`) so old links keep working. |
| `_tabs/` | Sidebar pages: categories, tags, archives, about. `/category/` and `/year-archive/` redirect to them. |
| `_layouts/report.html` | Post layout that embeds a self-contained report from `assets/reports/` in an auto-sized iframe. |
| `assets/reports/` | Standalone HTML reports. They follow the blog's light/dark mode when embedded. |
| `_layouts/home.html` | Override of Chirpy 7.6.0 `_layouts/home.html` (post list). Adds the topic chips, the title icons and the card tag chips; the changes are marked `blog:`. The card is a `<div>` and the post link is on the title, stretched over the card, so the tag links are not nested in it. Re-sync on theme upgrades. |
| `_includes/comments/disqus.html` | Copy of Chirpy 7.6.0's Disqus include with one line changed: the thread key is `page.disqus_identifier` or `page.id` (the old site's key, no trailing slash) instead of `page.url`, so existing comments stay attached. The two comma-path posts set `disqus_identifier` explicitly. Re-sync on theme upgrades. |
| `_includes/card-tags.html` | Up to 4 tag chips per post-list card, linking to `/tags/<slug>/`. |
| `_includes/topic-chips.html` | Category chips with post counts above the post list (home and `/pageN/`). Same top-level rule and counts as the Categories tab. |
| `_includes/post-icon.html`, `_data/post-icons.yml` | Icon left of each post title in the post list: the post's `icon:`, else its first category's icon, else the default. |
| `assets/img/icons/aws/` | Official AWS Architecture Icons (48 px SVG), unchanged copies from `tools/diagrams/icons/`. |
| `_data/design-tokens.yml` | Colors and fonts for the blog and the reports, output as `--bd-*` CSS variables. |
| `assets/css/jekyll-theme-chirpy.scss` | Theme stylesheet entry plus the small override layer that applies the tokens. |
| `gosample/` | Go Tour exercises, published as plain pages. |
| `demos/` | Test code for posts. Not published. |

## Writing

- Tags: 3 to 5 per post from `tools/tag-vocabulary.md` (not published); add
  new names there. The post list card shows the first 4.
- Mermaid diagrams: add `mermaid: true` to the post front matter and use a
  ```` ```mermaid ```` code block. Diagrams switch with the light/dark mode.
- Post list icon: optional `icon:` in the front matter, a name from
  `_data/post-icons.yml` (`icon: aws-transit-gateway`), Font Awesome classes
  (`icon: fab fa-docker`) or an image path. Without it the post uses its
  first category's icon. For an AWS service, copy the official 48 px SVG from
  `tools/diagrams/icons/` to `assets/img/icons/aws/` unchanged and add it to
  `icons:`.
- Report posts: `layout: report`, `report_src: /assets/reports/<file>.html`,
  `toc: false`. The post body is a short summary for the feed and no-JS readers.

## License

- Blog posts and reports (`_posts/`, `assets/reports/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), unless a post says otherwise.
- Code (`demos/`, `tools/`, and the site's own layouts, includes and styles): MIT, see [LICENSE.txt](LICENSE.txt).
- Third-party parts keep their own terms: the [Chirpy](https://github.com/cotes2020/jekyll-theme-chirpy) theme (MIT), [AWS Architecture Icons](https://aws.amazon.com/architecture/icons/) (AWS terms), and Kubernetes icons ([CC BY 4.0](https://github.com/kubernetes/community/tree/master/icons)).
