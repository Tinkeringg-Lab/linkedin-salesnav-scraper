# LinkedIn Sales Navigator Scraper

Automates LinkedIn Sales Navigator people search results and exports each lead to a CSV file. Uses Selenium with Chrome to log in, walk every results page, and scrape name, title, company, location, and profile links.

## What it does

- Logs into LinkedIn with credentials from `config.json`
- Opens your Sales Navigator people search URL
- Scrolls through each result on the current page and extracts lead fields
- Appends rows to `output.csv` (created in the project root if missing)
- Clicks **Next** and repeats until there are no more pages
- Handles LinkedIn rate limits with configurable wait and retry
- Derives a public profile URL (`http://linkedin.com/in/{id}`) from each Sales Navigator lead link

**Requirements:** LinkedIn account with Sales Navigator access, Google Chrome installed, Python 3.8+.

## How to use

### 1. Clone the repository

```bash
git clone https://github.com/Tinkeringg-Lab/linkedin-salesnav-scraper.git
cd linkedin-salesnav-scraper
```

### 2. Create a virtual environment (recommended)

```bash
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure `config.json`

Edit `config.json` with your own values. **Do not commit real credentials** to a public repository.

| Field | Description |
|-------|-------------|
| `email` | LinkedIn login email |
| `password` | LinkedIn login password |
| `start_url` | Full Sales Navigator people search URL (copy from your browser after you build the search) |
| `profile_extract_delay_seconds` | Seconds to wait between scraping each profile (default: `2`) |
| `rate_limit_wait_seconds` | Base wait when rate-limited; multiplied by retry count (default: `60`) |
| `max_rate_limit_retries` | Max rate-limit retries per page before stopping (default: `5`) |

**Getting `start_url`:** In Sales Navigator, run your people search with the filters you want, then copy the URL from the address bar into `start_url`.

**Tuning delays:** If your connection is slow or LinkedIn shows security checks, increase `profile_extract_delay_seconds` (e.g. `3`–`5`). On the first run, you may need extra time after login for 2FA or verification (the script waits 15 seconds after submit).

### 5. Run the scraper

```bash
python app.py
```

Chrome opens automatically. The script logs in, navigates to your search, scrapes all pages, then closes the browser after a short delay.

**First-time / 2FA tip:** If login or security checks need more time, stop the script (`Ctrl+C`), raise delays in `config.json`, and run again. Some users prefer logging in manually in the opened Chrome window before scraping; the current flow uses automated login via `config.json`.

## How it works

```mermaid
flowchart TD
    A[Start: load config.json] --> B[Launch Chrome via Selenium]
    B --> C[Open linkedin.com/login]
    C --> D[Enter email and password]
    D --> E[Wait for security / 2FA buffer]
    E --> F[Navigate to start_url]
    F --> G{More pages?}
    G --> H{Rate limited?}
    H -->|Yes| I[Wait and refresh]
    I --> H
    H -->|No| J[Find result list items]
    J --> K[For each item: scroll into view]
    K --> L[Extract name, title, company, location, link]
    L --> M[Append row to output.csv]
    M --> N{More items on page?}
    N -->|Yes| K
    N -->|No| O{Next button enabled?}
    O -->|Yes| P[Click Next]
    P --> G
    O -->|No| Q[Quit browser]
    G -->|Done| Q
```

**Flow in short:**

1. **Config** — `app.py` reads `config.json` at startup.
2. **Browser** — `webdriver-manager` installs/matches ChromeDriver; Chrome starts with no persistent profile.
3. **Login** — Fills `session_key` and `session_password`, submits, waits, then loads `start_url`.
4. **Per page** — Waits for `.artdeco-list`, finds `li.artdeco-list__item.pl3.pv3`, runs `scroll_extract` for each row.
5. **Per row** — Scrolls the card into view, reads `data-anonymize` fields and the name link `href`, sleeps `profile_extract_delay_seconds`, writes to CSV.
6. **Pagination** — Clicks `button.artdeco-pagination__button--next` until disabled or missing.
7. **Rate limits** — If page text contains “too many requests” or “please try again later”, waits with backoff and refreshes.

## Output format

Results are appended to **`output.csv`** in the project root.

**Header row (written once when the file is new):**

| Column | Description |
|--------|-------------|
| `person_name` | Full name from the result card |
| `person_title` | Job title |
| `person_company` | Company name |
| `person_location` | Location string |
| `person_link` | Sales Navigator lead URL (`/sales/lead/...`) |
| `User Profile` | Public profile URL derived from the lead link (`http://linkedin.com/in/{id}`), or `NA` if missing |

**Example row:**

```csv
person_name,person_title,person_company,person_location,person_link,User Profile
Jane Doe,Mathematics Teacher,Example School,"Austin, Texas",https://www.linkedin.com/sales/lead/ACwAAA...,http://linkedin.com/in/ACwAAA...
```

Failed extractions for a row still write a line with `NA` for fields that could not be read.

## Project layout
```
linkedin-salesnav-scraper/
├── app.py              # Main scraper script
├── config.json         # Credentials and URLs (use placeholders in git; fill locally)
├── requirements.txt    # Python dependencies
├── output.csv     # Output (created on first run; not in repo by default)
└── README.md
```
