Crime Data — Fetching and Collection

This directory contains scripts for discovering, extracting, and auditing news articles relevant to the ROUTIQ Chennai crime-data pipeline.

Directory contents

Script

Purpose

extract.py

Extract article content from URLs discovered through the GDELT BigQuery export.

chennai_news_backscraper.py

Experimental publisher sitemap backfiller for Chennai-related articles.

audit_sources.py

Audits publisher sitemap coverage and samples candidate articles for source-quality assessment.

Data locations

All paths below are relative to the repository root.

Resource

Location

GDELT URL export

data/news/raw/bq-results-20261231-123132-1798720351078.csv

Main extraction database

data/news/working/articles.db

Sitemap experiment database

data/news/experiments/news.db

Sitemap source audit

data/news/audit.csv

Label files

data/news/labels/

Raw and working news data are kept outside Git tracking through the existing data/news/ ignore rule.

1. GDELT article extraction

extract.py fetches article URLs from the GDELT export and extracts article metadata and text.

Dependencies

pip install requests trafilatura pandas

Commands

Run from the repository root:

# Extract a deterministic pilot sample (default: 200 URLs)
py scripts/crime/fetch/extract.py

# Process all URLs in the GDELT export
py scripts/crime/fetch/extract.py --all

# Retry previously recorded unsuccessful URLs
py scripts/crime/fetch/extract.py --retry

Extraction behaviour

Reads URLs from the configured GDELT CSV export.

Uses a custom research User-Agent.

Checks publisher robots.txt permissions.

Applies a per-host request delay.

Extracts article content and metadata using Trafilatura.

Stores results in SQLite.

Supports resuming extraction through existing database records.

Extraction statuses

Status

Meaning

ok

Extracted text met the minimum length requirement.

thin

Extracted content was below the minimum length.

blocked_by_robots

Robots policy prevented fetching.

http_error

HTTP request failed.

network_error

Network-level failure.

parse_error

Extraction or parsing failed.

An ok status indicates extraction success, not verified crime relevance, geographical relevance, or article accuracy.

The GDELT first_seen field is a discovery timestamp. It must not be treated as the incident date. Publication and incident dates need separate handling.

2. Publisher sitemap backfiller

chennai_news_backscraper.py is an experimental supplementary discovery route.

It traverses publisher sitemaps, fetches candidate article pages, and extracts metadata and article text.

Example

py scripts/crime/fetch/chennai_news_backscraper.py https://www.thehindu.com --start 2025-01-01 --end 2025-01-31

Optional arguments:

--delay: request delay in seconds (default 2).

--db: SQLite database path.

The default database is:

data/news/experiments/news.db

This database is deliberately separate from the main GDELT extraction database.

Behaviour and limitations

Reads publisher robots.txt.

Uses declared sitemap locations, falling back to /sitemap.xml.

Traverses sitemap indexes recursively.

Uses sitemap lastmod as an initial filtering hint.

Checks extracted publication dates against the requested date window.

Stores matching and non-matching pages in the experimental database.

Supports resuming by skipping URLs already stored.

Sitemap lastmod is not necessarily the publication date. Publication-date extraction may also fail or be incomplete.

This tool is supplementary. It does not replace GDELT discovery or establish complete publisher archive coverage.

3. Publisher source audit

audit_sources.py performs a limited sitemap and candidate-article audit.

Its current role is source-quality investigation, not comprehensive archive counting.

The existing audit output is:

data/news/audit.csv

The audit observes robots restrictions and stops requests to a site when access is denied or rate-limited.

It must not be interpreted as a complete inventory of all articles published by a source.

4. Current extraction pilot

The migrated GDELT extraction database contains 200 attempted URLs:

Status

Count

ok

145

http_error

45

blocked_by_robots

9

network_error

1

Total

200

These are preliminary extraction results, not a crime-dataset coverage estimate.

5. Outstanding work

Inspect the 145 successfully extracted articles.

Measure monthly extraction and source coverage.

Investigate HTTP failures without bypassing publisher restrictions.

Establish a reliable article-to-incident classification workflow.

Evaluate publisher archive coverage and legal/terms-of-use constraints.

Integrate approved supplementary sources where useful.