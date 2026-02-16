## El País Opinion Scraper – Cross-Browser Automation with BrowserStack

## Project Overview

This project is an end-to-end Selenium automation script that:

- Visits elpais.com (Spanish news website)
- Navigates to the Opinion section
- Scrapes the first 5 articles
- Extracts:
  - Article titles (Spanish)
  - Full article content (Spanish)
- Translates article titles from Spanish → English using Google Translate API
- Downloads the main image of each article (when available)
- Analyzes translated titles to find repeated words
- Runs the same test in parallel on 5 browsers/devices using BrowserStack

This demonstrates:
- Web automation
- Web scraping
- API integration
- Text processing
- File handling (image download)
- Cross-browser & cross-device testing
- Parallel execution


## Tech Stack

- Python
- Selenium WebDriver
- BrowserStack (Cloud cross-browser testing)
- googletrans (Translation API)
- requests (Image download)
- concurrent.futures (Parallel execution)


## Features

- Handles cookie consent popups (including iframes)
- Scrapes first 5 Opinion articles
- Translates titles to English
- Extracts paragraphs + image captions
- Downloads main article image (when available)
- Analyzes repeated words in translated titles
- Runs in parallel on:
  - Chrome (Windows)
  - Safari (macOS)
  - Firefox (Windows)
  - iPhone 13
  - Samsung Galaxy S23 (Android)
- Reports test status back to BrowserStack dashboard
