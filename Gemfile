# frozen_string_literal: true

source "https://rubygems.org"

# The Chirpy theme pulls in Jekyll 4, jekyll-paginate, jekyll-seo-tag,
# jekyll-archives, jekyll-sitemap and jekyll-include-cache.
gem "jekyll-theme-chirpy", "~> 7.6"

group :jekyll_plugins do
  # Old non-post URLs (/year-archive/, /category/) redirect to the Chirpy tabs.
  gem "jekyll-redirect-from", "~> 0.16"
end

# Ruby 3.x no longer bundles webrick, which `jekyll serve` needs.
gem "webrick", "~> 1.8"
