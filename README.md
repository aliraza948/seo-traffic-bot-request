# 🚦 Traffic Simulator (curl_cffi Edition)

> A high-performance, configurable traffic simulation tool built with **Python** and **curl_cffi** that mimics realistic organic search visitors across multiple search engines using rotating fingerprints, proxies, randomized browsing behavior, and multi-threading.

<p align="center">

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![Threads](https://img.shields.io/badge/Multi--Threaded-Yes-success)
![Rich Console](https://img.shields.io/badge/Rich-Terminal-purple)
![curl_cffi](https://img.shields.io/badge/curl__cffi-Latest-orange)

</p>

---

# ✨ Features

## 🔍 Organic Search Simulation

- Simulates visitors arriving from real search engines
- Supports weighted traffic distribution
- Random keyword selection
- Realistic search → landing page navigation

Supported search engines:

- Google
- Bing
- DuckDuckGo
- Yahoo
- Ecosia

---

## 🌐 Human-Like Browsing

Instead of directly requesting the target page, the simulator performs realistic browsing patterns:

```
Search Engine
      │
      ▼
Search Results
      │
      ▼
Landing Page
      │
      ▼
Sub Pages
      │
      ▼
Random Delays
```

Features include:

- Organic referrers
- Proper browser headers
- Same-origin navigation
- Cross-site navigation
- Random page depth
- Configurable page weights

---

# 🧠 Advanced Fingerprint Rotation

Every request receives a randomized browser fingerprint.

Includes rotation of:

- User-Agent
- Accept headers
- Accept-Language
- Viewport
- Platform
- DNT
- Cache-Control
- Connection type
- Client Hints
- Browser impersonation

Supports:

- Chrome
- Edge
- Firefox
- Safari
- Android Chrome
- iPhone Safari
- macOS
- Linux
- Windows

---

# 🔄 Proxy Rotation

Supports:

- HTTP proxies
- HTTPS proxies
- Sequential rotation
- Random rotation
- Direct connections

Features:

- Optional proxy mode
- Automatic proxy selection
- Thread-safe proxy management
- IP verification

---

# 🌍 Outbound IP Verification

Optionally checks the outbound IP before each browsing session.

Useful for:

- Verifying proxy health
- Ensuring rotation works
- Debugging proxy pools

---

# ⚡ Multi-threaded Engine

Uses Python's:

```
ThreadPoolExecutor
```

Benefits:

- Concurrent requests
- High throughput
- Thread-safe counters
- Shared proxy pool
- Fast execution

---

# 📊 Beautiful Rich Console

Powered by the **Rich** library.

Includes:

- Live dashboard
- Colored logs
- Progress indicators
- Panels
- Tables
- Status icons
- Session summaries

Example:

```
✓ Landing Page
↳ Sub Page
⚠ Warning
✗ Failed Request

Success Rate
Elapsed Time
Total Requests
Engine Breakdown
Progress Bar
```

---

# 🎛 Output Toggle System

Enable or disable individual console outputs without changing code.

Available categories:

- Banner
- Cycle
- Search Engines
- Landing Pages
- Sub Pages
- Success Logs
- Failure Logs
- Debug Logs
- Proxy Logs
- IP Checks
- Statistics

Perfect for reducing console noise during long runs.

---

# 📈 Live Dashboard

Displays:

- Total requests
- Successful requests
- Failed requests
- Success percentage
- Elapsed runtime
- Thread count
- Engine distribution
- Current cycle
- Progress bar

---

# 📂 Rotating Log Files

Supports automatic log rotation.

Features:

- File logging
- Configurable size
- Backup files
- UTF-8 support
- Separate console/file logging

---

# ⚙ Configuration Driven

Everything is configurable through:

```
config.yml
```

Configure:

- Keywords
- Target URL
- Threads
- Search engines
- Engine weights
- Fingerprints
- Proxies
- Logging
- Delays
- Console toggles
- Sub pages
- Modes

No code modifications required.

---

# 📁 Project Structure

```
.
├── main.py
├── config.yml
├── logs/
│   └── traffic.log
└── README.md
```

---

# 🚀 Installation

Clone the repository:

```bash
git clone https://github.com/aliraza948/seo-traffic-bot-request.git

cd seo-traffic-bot-request
cp config.example.yml config.yml
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Or manually:

```bash
pip install curl_cffi rich pyyaml
```

---

# ▶ Running

```bash
python main.py
```

---

# Example Configuration

```yaml
mode: once

threads: 5

total_requests: 100

target_url: https://example.com

keywords:
  - python automation
  - browser automation
  - web scraping

engines:
  google: 50
  bing: 20
  duckduckgo: 15
  yahoo: 10
  ecosia: 5
```

---

# ⚙ Runtime Modes

## Once Mode

Runs a fixed number of requests.

```yaml
mode: once
```

---

## Loop Mode

Runs forever.

```yaml
mode: loop
```

---

# 🌐 Search Flow

Each session performs:

```
Choose Keyword
        │
        ▼
Choose Search Engine
        │
        ▼
Build Browser Fingerprint
        │
        ▼
(Optional) Check IP
        │
        ▼
Visit Search Engine
        │
        ▼
Visit Landing Page
        │
        ▼
Visit Random Sub Pages
        │
        ▼
Random Delay
```

---

# 📦 Major Components

- Configuration Loader
- Validation
- Proxy Manager
- Fingerprint Builder
- Search Engine Selector
- Task Generator
- Request Simulator
- Live Dashboard
- Rich Logger
- File Logger
- Output Toggle Manager
- Counter
- IP Checker

---

# 📊 Statistics

The application tracks:

- Total Requests
- Successful Requests
- Failed Requests
- Success Rate
- Engine Distribution
- Runtime
- Progress
- Thread Activity

---

# 🛡 Error Handling

Handles:

- Connection errors
- Timeout errors
- Invalid proxies
- HTTP failures
- Missing configuration
- Empty keyword lists
- Thread exceptions

The simulator continues running whenever possible.

---

# 🎯 Use Cases

Suitable for:

- Traffic simulation
- Load testing (lightweight)
- Browser fingerprint testing
- Proxy validation
- Search engine request testing
- Network experimentation
- Development and QA

> **Note:** Use responsibly and only on systems you own or have explicit permission to test.

---

# 📚 Dependencies

- Python 3.10+
- curl_cffi
- rich
- PyYAML

---

# Performance Highlights

- ✔ Multi-threaded execution
- ✔ Low memory usage
- ✔ Configurable concurrency
- ✔ Randomized fingerprints
- ✔ Proxy support
- ✔ Live dashboard
- ✔ Rotating logs
- ✔ Weighted engine selection
- ✔ Human-like navigation
- ✔ Highly configurable

---

# Future Improvements

- Cookie persistence
- Session storage
- Mobile device profiles
- Browser history simulation
- JavaScript execution
- Geo-location simulation
- CAPTCHA detection
- Headless browser integration
- Metrics export (CSV/JSON)
- Prometheus support

---

# Disclaimer

This software is intended for **educational, testing, development, and research purposes only**. Users are responsible for ensuring compliance with all applicable laws, website terms of service, and ethical guidelines. The authors assume no responsibility for misuse or any resulting consequences.

---

# License

This project is released under the **MIT License**.

Feel free to modify, distribute, and contribute.

---

# ⭐ Support

If you find this project useful:

- ⭐ Star the repository
- 🍴 Fork the project
- 🛠 Submit pull requests
- 🐞 Report issues
- 💡 Suggest new features

Contributions are always welcome.
