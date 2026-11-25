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
| `_data/design-tokens.yml` | Colors and fonts for the blog and the reports, output as `--bd-*` CSS variables. |
| `assets/css/jekyll-theme-chirpy.scss` | Theme stylesheet entry plus the small override layer that applies the tokens. |
| `gosample/` | Go Tour exercises, published as plain pages. |
| `demos/` | Test code for posts. Not published. |

## Writing

- Mermaid diagrams: add `mermaid: true` to the post front matter and use a
  ```` ```mermaid ```` code block. Diagrams switch with the light/dark mode.
- Report posts: `layout: report`, `report_src: /assets/reports/<file>.html`,
  `toc: false`. The post body is a short summary for the feed and no-JS readers.
