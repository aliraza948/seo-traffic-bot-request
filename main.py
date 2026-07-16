#!/usr/bin/env python3
"""
Traffic Simulator using curl_cffi
Simulates organic search traffic from configurable keywords across multiple engines.
Features: sub-page browsing, IP check, infinite mode, rotating fingerprints,
          proxy rotation, jitter, rotating file logging with backup.

Rich Console Edition — color-coded output with live dashboard and toggleable output types.
"""

import time
import random
import logging
import threading
import urllib.parse
import itertools
from logging.handlers import RotatingFileHandler
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

import yaml
from curl_cffi import requests as cffi_requests
from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.text import Text
from rich.theme import Theme
from rich.logging import RichHandler
from rich import box
from rich.columns import Columns
from rich.rule import Rule
from rich.align import Align
from rich.style import Style

# ═══════════════════════════════════════════════════════════════
#  Rich Theme & Console Setup
# ═══════════════════════════════════════════════════════════════

THEME = Theme({
    # Output type styles
    "success":      "bold green",
    "failure":      "bold red",
    "warning":      "bold yellow",
    "debug":        "dim cyan",
    "info":         "bold white",
    "search_engine":"bold blue",
    "landing_page": "bold magenta",
    "sub_page":     "cyan",
    "ip_check":     "bold yellow",
    "proxy":        "dim yellow",
    "cycle":        "bold white on dark_blue",
    "banner":       "bold bright_white",
    "stat_key":     "dim white",
    "stat_val":     "bold bright_white",
    "stat_ok":      "bold green",
    "stat_fail":    "bold red",
    "muted":        "dim white",
    "engine_name":  "bold blue",
    "keyword":      "italic white",
    "url":          "underline cyan",
    "status_ok":    "green",
    "status_err":   "red",
    "toggle_on":    "bold green",
    "toggle_off":   "dim red",
    "header":       "bold bright_cyan",
})

console = Console(theme=THEME, highlight=False)

# ═══════════════════════════════════════════════════════════════
#  Output Toggle System
#  Lets you show/hide different categories of console output
# ═══════════════════════════════════════════════════════════════

class OutputToggles:
    """Controls which categories of output are printed to the console."""

    CATEGORIES = {
        "banner":       ("Banner / startup info",     True),
        "cycle":        ("Cycle start/end messages",  True),
        "ip_check":     ("Outbound IP reveal",         True),
        "search_engine":("Search engine requests",     True),
        "landing_page": ("Landing page visits",        True),
        "sub_page":     ("Sub-page visits",            True),
        "success":      ("Successful visits (✓)",      True),
        "failure":      ("Failed visits (✗)",          True),
        "warning":      ("Warnings",                   True),
        "debug":        ("Debug messages",             False),
        "proxy":        ("Proxy selection",            False),
        "stats":        ("Live stats summary",         True),
    }

    def __init__(self, overrides: dict | None = None):
        self._state: dict[str, bool] = {
            k: default for k, (_, default) in self.CATEGORIES.items()
        }
        if overrides:
            for k, v in overrides.items():
                if k in self._state:
                    self._state[k] = bool(v)

    def is_on(self, category: str) -> bool:
        return self._state.get(category, True)

    def toggle(self, category: str):
        if category in self._state:
            self._state[category] = not self._state[category]

    def set(self, category: str, value: bool):
        if category in self._state:
            self._state[category] = value

    def print_toggle_table(self):
        """Print a nice table showing the current toggle state."""
        t = Table(title="Output Toggles", box=box.ROUNDED, border_style="bright_cyan",
                  title_style="header", show_header=True, header_style="bold cyan")
        t.add_column("Category",    style="bold white", width=18)
        t.add_column("Description", style="muted",      width=32)
        t.add_column("State",       style="bold",       width=6, justify="center")
        for key, (desc, _) in self.CATEGORIES.items():
            state     = self._state.get(key, True)
            state_txt = Text("ON" if state else "OFF",
                             style="toggle_on" if state else "toggle_off")
            t.add_row(key, desc, state_txt)
        console.print(t)


# Global toggles instance (overrides can come from config.yml → console_toggles)
toggles = OutputToggles()


# ═══════════════════════════════════════════════════════════════
#  Rich Logger — replaces standard logging on the console side
# ═══════════════════════════════════════════════════════════════

def rprint(category: str, *args, **kwargs):
    """Print to console only if the category toggle is ON."""
    if toggles.is_on(category):
        console.print(*args, **kwargs)


def log_banner(msg: str):
    rprint("banner", msg, style="banner")

def log_cycle(msg: str):
    rprint("cycle", Panel(msg, style="cycle", padding=(0, 2)))

def log_ip(ip: str, proxy_label: str):
    if toggles.is_on("ip_check"):
        console.print(
            f"  [ip_check]┌─ Outbound IP:[/ip_check] "
            f"[bold yellow]{ip}[/bold yellow]  "
            f"[stat_key]proxy=[/stat_key][proxy]{proxy_label}[/proxy]"
        )

def log_search_engine(url: str):
    if toggles.is_on("search_engine"):
        console.print(f"  [search_engine]▶ SE [/search_engine] [url]{url}[/url]")

def log_landing_page(url: str, status: int, engine: str, keyword: str,
                     fp: dict, use_proxy: bool, summary: str):
    ok = status < 400
    if ok and not toggles.is_on("success"):
        return
    if not ok and not toggles.is_on("failure"):
        return
    if not toggles.is_on("landing_page"):
        return

    icon       = "[success]✓[/success]" if ok else "[failure]✗[/failure]"
    status_sty = "status_ok" if ok else "status_err"
    proxy_txt  = "[success]yes[/success]" if use_proxy else "[muted]no[/muted]"

    console.print(
        f"  {icon} "
        f"[engine_name][{engine.upper():<10}][/engine_name] "
        f"[keyword]'{keyword[:42]}'[/keyword] "
        f"→ [url]{url}[/url]  "
        f"[{status_sty}]HTTP {status}[/{status_sty}]  "
        f"[muted]fp=[/muted][debug]{fp['impersonate']}[/debug]  "
        f"[muted]vp=[/muted][debug]{fp['viewport']}[/debug]  "
        f"[muted]proxy=[/muted]{proxy_txt}  "
        f"[muted]│[/muted] [stat_val]{summary}[/stat_val]"
    )

def log_sub_page(url: str, status: int):
    ok = status < 400
    if ok and not toggles.is_on("sub_page"):
        return
    if not ok and not toggles.is_on("failure"):
        return

    icon       = "[sub_page]↳[/sub_page]" if ok else "[failure]✗[/failure]"
    status_sty = "status_ok" if ok else "status_err"
    console.print(
        f"  {icon} [sub_page][SUB-PAGE][/sub_page]  "
        f"[url]{url}[/url]  "
        f"[{status_sty}]HTTP {status}[/{status_sty}]"
    )

def log_sub_page_error(url: str, err: Exception):
    if toggles.is_on("sub_page") or toggles.is_on("failure"):
        console.print(
            f"  [failure]✗ [SUB-PAGE][/failure] [url]{url}[/url]  "
            f"[warning]ERROR: {err}[/warning]"
        )

def log_visit_failure(engine: str, keyword: str, err: Exception, summary: str):
    if toggles.is_on("failure"):
        console.print(
            f"  [failure]✗ [{engine.upper():<10}][/failure] "
            f"[keyword]'{keyword[:42]}'[/keyword]  "
            f"[warning]FAILED: {type(err).__name__}: {err}[/warning]  "
            f"[muted]│[/muted] [stat_val]{summary}[/stat_val]"
        )

def log_warning(msg: str):
    if toggles.is_on("warning"):
        console.print(f"[warning]⚠  {msg}[/warning]")

def log_debug(msg: str):
    if toggles.is_on("debug"):
        console.print(f"[debug]  … {msg}[/debug]")

def log_proxy(raw: str):
    if toggles.is_on("proxy"):
        console.print(f"[proxy]  ⇄ Proxy: {raw}[/proxy]")


# ═══════════════════════════════════════════════════════════════
#  Fingerprint Data
# ═══════════════════════════════════════════════════════════════

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_2_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.2 Safari/605.1.15",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:115.0) Gecko/20100101 Firefox/115.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.4; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.6367.82 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.6099.144 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 12; SM-A525F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.6045.194 Mobile Safari/537.36",
]

SEC_CH_UA_MAP = {
    "124": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
    "123": '"Chromium";v="123", "Google Chrome";v="123", "Not-A.Brand";v="8"',
    "120": '"Chromium";v="120", "Google Chrome";v="120", "Not-A.Brand";v="99"',
    "119": '"Chromium";v="119", "Google Chrome";v="119", "Not-A.Brand";v="99"',
    "116": '"Chromium";v="116", "Google Chrome";v="116", "Not-A.Brand";v="99"',
}

PLATFORMS = [
    ("Windows", '"Windows"'), ("Windows", '"Windows"'), ("Windows", '"Windows"'),
    ("Macintosh", '"macOS"'), ("Macintosh", '"macOS"'),
    ("Linux", '"Linux"'),
    ("Android", '"Android"'),
    ("iPhone", '"iOS"'),
]

ACCEPT_LANGUAGES = [
    "en-US,en;q=0.9", "en-US,en;q=0.9,es;q=0.8", "en-GB,en;q=0.9",
    "en-US,en;q=0.8,de;q=0.6", "en-US,en;q=0.9,fr;q=0.7",
    "en-US,en;q=0.8,pt;q=0.6", "en-CA,en;q=0.9", "en-AU,en;q=0.9,en-US;q=0.8",
]

ACCEPT_HEADERS = [
    "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
]

VIEWPORTS = [
    "1920x1080", "1366x768", "1536x864", "1440x900",
    "1280x720", "1280x800", "1600x900", "2560x1440",
    "390x844",   "414x896",  "375x812",  "360x780",
]

SEARCH_URL_TEMPLATES = {
    "google":     "https://www.google.com/search?q={query}&hl=en&gl=us",
    "bing":       "https://www.bing.com/search?q={query}&setlang=en",
    "duckduckgo": "https://duckduckgo.com/?q={query}&kl=us-en",
    "yahoo":      "https://search.yahoo.com/search?p={query}&ei=UTF-8",
    "ecosia":     "https://www.ecosia.org/search?q={query}&tts=st_asst",
}

REFERRERS = {
    "google":     "https://www.google.com/",
    "bing":       "https://www.bing.com/",
    "duckduckgo": "https://duckduckgo.com/",
    "yahoo":      "https://search.yahoo.com/",
    "ecosia":     "https://www.ecosia.org/",
}

CACHE_CONTROL_VALUES = ["max-age=0", "no-cache", ""]


# ═══════════════════════════════════════════════════════════════
#  File Logging  (separate from Rich console)
# ═══════════════════════════════════════════════════════════════

def setup_file_logger(cfg: dict) -> logging.Logger:
    """Sets up a plain-text rotating file logger (no Rich, no console)."""
    log_cfg  = cfg.get("logging", {})
    level    = getattr(logging, log_cfg.get("level", "INFO").upper(), logging.INFO)
    fmt      = "%(asctime)s [%(levelname)-8s] [T%(thread)d] %(message)s"
    datefmt  = "%Y-%m-%d %H:%M:%S"

    logger = logging.getLogger("traffic_sim")
    logger.setLevel(level)
    logger.handlers.clear()

    file_cfg = log_cfg.get("file", {})
    if file_cfg.get("enabled", False) and file_cfg.get("path"):
        fh = RotatingFileHandler(
            filename     = file_cfg["path"],
            maxBytes     = file_cfg.get("max_bytes", 5 * 1024 * 1024),
            backupCount  = file_cfg.get("backup_count", 5),
            encoding     = "utf-8",
        )
        fh.setFormatter(logging.Formatter(fmt, datefmt))
        logger.addHandler(fh)

    return logger


# ═══════════════════════════════════════════════════════════════
#  Config
# ═══════════════════════════════════════════════════════════════

def load_config(path: str = "config.yml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def validate_config(cfg: dict, logger: logging.Logger):
    total = sum(cfg.get("engines", {}).values())
    if total != 100:
        log_warning(f"Engine weights sum to {total} (expected 100) — will still work via weighted pick.")
        logger.warning(f"Engine weights sum to {total} (expected 100)")
    proxy_cfg = cfg.get("proxy", {})
    if proxy_cfg.get("enabled") and not proxy_cfg.get("list"):
        log_warning("Proxy enabled but list is empty — requests will go direct.")
        logger.warning("Proxy enabled but list is empty")
    page_list = cfg.get("pages", {}).get("list", [])
    if cfg.get("pages", {}).get("enabled") and not page_list:
        log_warning("Pages enabled but list is empty — only landing page will be visited.")
        logger.warning("Pages enabled but list is empty")


# ═══════════════════════════════════════════════════════════════
#  Proxy Manager
# ═══════════════════════════════════════════════════════════════

class ProxyManager:
    def __init__(self, cfg: dict, logger: logging.Logger):
        self.enabled = cfg.get("enabled", False)
        self.rotate  = cfg.get("rotate", True)
        self.proxies = cfg.get("list", [])
        self._lock   = threading.Lock()
        self._cycle  = itertools.cycle(self.proxies) if self.proxies else iter([])
        self.logger  = logger

    def get(self) -> dict | None:
        if not self.enabled or not self.proxies:
            return None
        with self._lock:
            raw = random.choice(self.proxies) if self.rotate else next(self._cycle)
        log_debug(f"Proxy selected: {raw}")
        log_proxy(raw)
        self.logger.debug(f"Proxy selected: {raw}")
        return {"http": raw, "https": raw}


# ═══════════════════════════════════════════════════════════════
#  Request Counter  (thread-safe)
# ═══════════════════════════════════════════════════════════════

class Counter:
    def __init__(self):
        self._lock   = threading.Lock()
        self.success = 0
        self.failed  = 0
        self._engine_counts: dict[str, int] = {}
        self._start  = time.time()

    def inc(self, ok: bool, engine: str = ""):
        with self._lock:
            if ok:
                self.success += 1
            else:
                self.failed += 1
            if engine:
                self._engine_counts[engine] = self._engine_counts.get(engine, 0) + 1

    @property
    def total(self):
        return self.success + self.failed

    @property
    def success_rate(self) -> float:
        return (self.success / self.total * 100) if self.total else 0.0

    @property
    def elapsed(self) -> str:
        secs = int(time.time() - self._start)
        h, rem = divmod(secs, 3600)
        m, s   = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    @property
    def engine_counts(self) -> dict:
        with self._lock:
            return dict(self._engine_counts)

    def summary(self) -> str:
        return f"total={self.total} (✓{self.success} ✗{self.failed})"

    def rich_dashboard(self, cfg: dict, cycle: int) -> Panel:
        """Returns a Rich Panel with a live stats dashboard."""
        total_target = cfg.get("total_requests", 0)
        mode         = cfg.get("mode", "once")
        target_url   = cfg.get("target_url", "—")

        # Progress bar
        if total_target > 0 and self.total <= total_target:
            pct   = self.total / total_target
            bar_w = 30
            done  = int(bar_w * pct)
            bar   = f"[green]{'█' * done}[/green][dim]{'░' * (bar_w - done)}[/dim] {pct*100:.1f}%"
        else:
            bar = "[cyan]∞ infinite mode[/cyan]"

        # Engine breakdown
        ec = self.engine_counts
        engine_parts = " ".join(
            f"[blue]{k}[/blue][dim]:{v}[/dim]" for k, v in sorted(ec.items(), key=lambda x: -x[1])
        ) or "[dim]—[/dim]"

        # Rate colour
        rate_sty = "green" if self.success_rate >= 80 else ("yellow" if self.success_rate >= 50 else "red")

        grid = Table.grid(padding=(0, 2))
        grid.add_column(style="stat_key",  justify="right",  min_width=18)
        grid.add_column(style="stat_val",  justify="left",   min_width=22)
        grid.add_column(style="stat_key",  justify="right",  min_width=14)
        grid.add_column(style="stat_val",  justify="left")

        grid.add_row(
            "Target URL",     f"[url]{target_url}[/url]",
            "Mode",           f"[info]{mode}[/info]  [muted]cycle #{cycle}[/muted]",
        )
        grid.add_row(
            "Total Requests", f"[stat_val]{self.total}[/stat_val]" + (f"[muted]/{total_target}[/muted]" if total_target else ""),
            "Elapsed",        f"[info]{self.elapsed}[/info]",
        )
        grid.add_row(
            "✓ Success",      f"[stat_ok]{self.success}[/stat_ok]",
            "✗ Failed",       f"[stat_fail]{self.failed}[/stat_fail]",
        )
        grid.add_row(
            "Success Rate",   f"[{rate_sty}]{self.success_rate:.1f}%[/{rate_sty}]",
            "Engines",        engine_parts,
        )
        grid.add_row(
            "Progress",       bar,
            "Threads",        f"[info]{cfg.get('threads', 3)}[/info]",
        )

        return Panel(
            grid,
            title="[header]  Traffic Simulator — Live Dashboard  [/header]",
            border_style="bright_cyan",
            padding=(0, 1),
        )


# ═══════════════════════════════════════════════════════════════
#  IP Check
# ═══════════════════════════════════════════════════════════════

def fetch_outbound_ip(service_url: str, proxies: dict | None,
                      impersonate: str, logger: logging.Logger) -> str:
    try:
        resp = cffi_requests.get(service_url, proxies=proxies,
                                 impersonate=impersonate, timeout=10)
        data = resp.json()
        return data.get("ip", data.get("query", "unknown"))
    except Exception as e:
        log_debug(f"IP check failed: {e}")
        logger.debug(f"IP check failed: {e}")
        return "unavailable"


# ═══════════════════════════════════════════════════════════════
#  Fingerprint Builder
# ═══════════════════════════════════════════════════════════════

def build_fingerprint(fp_cfg: dict) -> dict:
    impersonate_pool = fp_cfg.get("impersonate_pool", ["chrome120"])
    impersonate      = random.choice(impersonate_pool)

    ua = random.choice(USER_AGENTS) if fp_cfg.get("rotate_user_agent", True) else USER_AGENTS[0]

    accept_lang = (random.choice(ACCEPT_LANGUAGES)
                   if fp_cfg.get("rotate_accept_language", True) else "en-US,en;q=0.9")

    platform_label, platform_hint = (
        random.choice(PLATFORMS) if fp_cfg.get("rotate_platform", True)
        else ("Windows", '"Windows"')
    )

    viewport = (random.choice(VIEWPORTS) if fp_cfg.get("rotate_viewport", True)
                else "1920x1080")

    dnt        = str(random.randint(0, 1)) if fp_cfg.get("rotate_dnt", True) else "1"
    connection = (random.choice(["keep-alive", "close"])
                  if fp_cfg.get("rotate_connection", True) else "keep-alive")

    ch_ua = ""
    for ver, hint in SEC_CH_UA_MAP.items():
        if ver in impersonate or ver in ua:
            ch_ua = hint
            break
    if not ch_ua:
        ch_ua = SEC_CH_UA_MAP["120"]

    is_mobile = platform_label in ("Android", "iPhone")

    return {
        "impersonate":   impersonate,
        "user_agent":    ua,
        "accept_lang":   accept_lang,
        "platform":      platform_label,
        "platform_hint": platform_hint,
        "viewport":      viewport,
        "dnt":           dnt,
        "connection":    connection,
        "ch_ua":         ch_ua,
        "is_mobile":     is_mobile,
        "cache_control": random.choice(CACHE_CONTROL_VALUES),
        "accept":        random.choice(ACCEPT_HEADERS),
    }


def build_headers(fp: dict, referrer: str = "") -> dict:
    headers = {
        "User-Agent":                fp["user_agent"],
        "Accept":                    fp["accept"],
        "Accept-Language":           fp["accept_lang"],
        "Accept-Encoding":           "gzip, deflate, br",
        "Connection":                fp["connection"],
        "DNT":                       fp["dnt"],
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest":            "document",
        "Sec-Fetch-Mode":            "navigate",
        "Sec-Fetch-Site":            "cross-site" if referrer else "none",
        "Sec-Fetch-User":            "?1",
    }
    if referrer:
        headers["Referer"] = referrer
    if fp["cache_control"]:
        headers["Cache-Control"] = fp["cache_control"]
    if "Chrome" in fp["user_agent"] or "Edg/" in fp["user_agent"]:
        headers["Sec-CH-UA"]          = fp["ch_ua"]
        headers["Sec-CH-UA-Mobile"]   = "?1" if fp["is_mobile"] else "?0"
        headers["Sec-CH-UA-Platform"] = fp["platform_hint"]
    return headers


# ═══════════════════════════════════════════════════════════════
#  Sub-page Picker  (weighted)
# ═══════════════════════════════════════════════════════════════

def pick_pages(pages_cfg: dict, base_url: str) -> list[str]:
    if not pages_cfg.get("enabled", False):
        return []
    page_list = pages_cfg.get("list", [])
    if not page_list:
        return []
    depth = pages_cfg.get("depth", 2)
    n     = random.randint(0, depth)
    if n == 0:
        return []

    weights = [p.get("weight", 10) for p in page_list]
    chosen  = random.choices(page_list, weights=weights, k=n)
    seen, urls = set(), []
    for p in chosen:
        path = p["path"].lstrip("/")
        url  = f"{base_url.rstrip('/')}/{path}"
        if url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


# ═══════════════════════════════════════════════════════════════
#  Engine Selector  (weighted)
# ═══════════════════════════════════════════════════════════════

def pick_engine(engines: dict) -> str:
    keys, weights = zip(*engines.items())
    return random.choices(keys, weights=weights, k=1)[0]


# ═══════════════════════════════════════════════════════════════
#  Single Visit Worker
# ═══════════════════════════════════════════════════════════════

def simulate_visit(
    keyword:    str,
    engine:     str,
    target_url: str,
    pages_cfg:  dict,
    fp_cfg:     dict,
    proxy_mgr:  ProxyManager,
    jitter_cfg: dict,
    ip_cfg:     dict,
    counter:    Counter,
    logger:     logging.Logger,
):
    fp          = build_fingerprint(fp_cfg)
    proxies     = proxy_mgr.get()
    jitter      = random.uniform(jitter_cfg.get("min", 2.0), jitter_cfg.get("max", 8.0))
    pg_j_min    = jitter_cfg.get("page_min", 1.0)
    pg_j_max    = jitter_cfg.get("page_max", 4.0)
    proxy_label = proxies["http"] if proxies else "direct"
    session_ok  = True

    # ── Optional IP reveal ──────────────────────────────────────
    if ip_cfg.get("enabled", False):
        ip = fetch_outbound_ip(ip_cfg["service"], proxies, fp["impersonate"], logger)
        log_ip(ip, proxy_label)
        logger.info(f"Outbound IP: {ip}  proxy={proxy_label}")

    query      = urllib.parse.quote_plus(keyword)
    search_url = SEARCH_URL_TEMPLATES.get(engine, SEARCH_URL_TEMPLATES["google"]).format(query=query)

    try:
        # ── Step 1 : Hit the search engine ────────────────────
        se_headers = build_headers(fp, referrer="")
        log_search_engine(search_url)
        logger.debug(f"[SE] GET {search_url}")

        se_resp = cffi_requests.get(
            search_url, headers=se_headers, proxies=proxies,
            impersonate=fp["impersonate"], timeout=20, allow_redirects=True,
        )
        log_debug(f"SE status={se_resp.status_code}")
        logger.debug(f"[SE] status={se_resp.status_code}")
        time.sleep(jitter * 0.35)

        # ── Step 2 : Visit landing page ────────────────────────
        land_headers = build_headers(fp, referrer=search_url)
        land_headers["Sec-Fetch-Site"] = "cross-site"
        log_debug(f"LP GET {target_url}")
        logger.debug(f"[LP] GET {target_url}")

        land_resp  = cffi_requests.get(
            target_url, headers=land_headers, proxies=proxies,
            impersonate=fp["impersonate"], timeout=20, allow_redirects=True,
        )
        status     = land_resp.status_code
        session_ok = status < 400

        log_landing_page(target_url, status, engine, keyword, fp,
                         bool(proxies), counter.summary())
        logger.info(
            f"{'✓' if session_ok else '✗'} [{engine.upper():<10}] '{keyword[:45]}'"
            f" → {target_url}  status={status}"
            f"  fp={fp['impersonate']}  vp={fp['viewport']}"
            f"  proxy={'yes' if proxies else 'no'}"
            f"  | {counter.summary()}"
        )

        # ── Step 3 : Browse sub-pages ─────────────────────────
        sub_pages = pick_pages(pages_cfg, target_url)
        prev_url  = target_url
        for sp_url in sub_pages:
            pg_jitter = random.uniform(pg_j_min, pg_j_max)
            time.sleep(pg_jitter)

            sp_headers = build_headers(fp, referrer=prev_url)
            sp_headers["Sec-Fetch-Site"] = "same-origin"
            sp_headers["Sec-Fetch-User"] = "?1"
            log_debug(f"SP GET {sp_url}")
            logger.debug(f"[SP] GET {sp_url}")

            try:
                sp_resp = cffi_requests.get(
                    sp_url, headers=sp_headers, proxies=proxies,
                    impersonate=fp["impersonate"], timeout=20, allow_redirects=True,
                )
                log_sub_page(sp_url, sp_resp.status_code)
                logger.info(f"{'↳' if sp_resp.status_code < 400 else '✗'} [SUB-PAGE] {sp_url}  status={sp_resp.status_code}")
            except Exception as sp_e:
                log_sub_page_error(sp_url, sp_e)
                logger.warning(f"✗ [SUB-PAGE] {sp_url}  ERROR: {sp_e}")

            prev_url = sp_url

    except Exception as e:
        session_ok = False
        log_visit_failure(engine, keyword, e, counter.summary())
        logger.warning(
            f"✗ [{engine.upper():<10}] '{keyword[:45]}' FAILED:"
            f" {type(e).__name__}: {e}  | {counter.summary()}"
        )

    counter.inc(session_ok, engine)
    time.sleep(jitter)


# ═══════════════════════════════════════════════════════════════
#  Task Generator  (infinite-aware)
# ═══════════════════════════════════════════════════════════════

def task_generator(cfg: dict):
    keywords = cfg.get("keywords", [])
    engines  = cfg.get("engines", {"google": 100})
    total    = cfg.get("total_requests", 10)
    target   = cfg.get("target_url", "https://example.com")

    if not keywords:
        raise ValueError("No keywords defined in config.yml")

    count = 0
    while True:
        yield {
            "keyword":    random.choice(keywords),
            "engine":     pick_engine(engines),
            "target_url": target,
        }
        count += 1
        if total > 0 and count >= total:
            break


# ═══════════════════════════════════════════════════════════════
#  Cycle Runner
# ═══════════════════════════════════════════════════════════════

def run_cycle(cfg: dict, counter: Counter, proxy_mgr: ProxyManager,
              logger: logging.Logger, cycle: int):
    threads    = cfg.get("threads", 3)
    fp_cfg     = cfg.get("fingerprint", {})
    jitter_cfg = cfg.get("jitter", {"min": 2.0, "max": 8.0})
    pages_cfg  = cfg.get("pages", {})
    ip_cfg     = cfg.get("ip_check", {})
    total      = cfg.get("total_requests", 10)

    mode_str = "∞ infinite" if total == 0 else str(total)
    rprint("cycle", Rule(f"[cycle] Cycle #{cycle} — requests={mode_str}, threads={threads} [/cycle]",
                         style="bright_cyan"))
    logger.info(f"Cycle #{cycle} starting: requests={mode_str}, threads={threads}")

    with ThreadPoolExecutor(max_workers=threads) as executor:
        futures = {
            executor.submit(
                simulate_visit,
                t["keyword"], t["engine"], t["target_url"],
                pages_cfg, fp_cfg, proxy_mgr,
                jitter_cfg, ip_cfg, counter, logger,
            ): t
            for t in task_generator(cfg)
        }
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                log_warning(f"Unhandled thread error: {e}")
                logger.error(f"Unhandled thread error: {e}")

    rprint("cycle", Rule(f"[success]Cycle #{cycle} done[/success]  [muted]│[/muted] [stat_val]{counter.summary()}[/stat_val]",
                         style="bright_cyan"))
    logger.info(f"Cycle #{cycle} done | {counter.summary()}")


# ═══════════════════════════════════════════════════════════════
#  Startup Banner
# ═══════════════════════════════════════════════════════════════

def print_banner(cfg: dict, counter: Counter):
    total       = cfg.get("total_requests", 10)
    engines_str = "  ".join(
        f"[blue]{k}[/blue][muted]={v}%[/muted]"
        for k, v in cfg.get("engines", {}).items()
    )

    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="stat_key",  justify="right",  min_width=18)
    grid.add_column(style="stat_val",  justify="left")

    grid.add_row("Mode",           f"[info]{cfg.get('mode', 'once')}[/info]")
    grid.add_row("Target URL",     f"[url]{cfg.get('target_url')}[/url]")
    grid.add_row("Keywords",       f"[stat_val]{len(cfg.get('keywords', []))}[/stat_val]")
    grid.add_row("Total Requests", f"[stat_val]{'∞ (infinite)' if total == 0 else total}[/stat_val]")
    grid.add_row("Threads",        f"[stat_val]{cfg.get('threads', 3)}[/stat_val]")
    grid.add_row("Proxy",          f"[{'success' if cfg.get('proxy', {}).get('enabled') else 'stat_fail'}]"
                                   f"{'enabled' if cfg.get('proxy', {}).get('enabled') else 'DISABLED'}[/]")
    grid.add_row("IP Check",       f"[{'success' if cfg.get('ip_check', {}).get('enabled') else 'muted'}]"
                                   f"{'enabled' if cfg.get('ip_check', {}).get('enabled') else 'disabled'}[/]")
    grid.add_row("Sub-pages",      f"[{'success' if cfg.get('pages', {}).get('enabled') else 'muted'}]"
                                   f"{'enabled' if cfg.get('pages', {}).get('enabled') else 'disabled'}[/]")
    grid.add_row("Engines",        engines_str)

    rprint("banner", Panel(
        grid,
        title="[banner]  🚦 Traffic Simulator — curl_cffi edition  [/banner]",
        border_style="bright_cyan",
        padding=(0, 2),
    ))

    # Show toggle state on startup
    if toggles.is_on("stats"):
        toggles.print_toggle_table()
        console.print()


# ═══════════════════════════════════════════════════════════════
#  Entry Point
# ═══════════════════════════════════════════════════════════════

def main():
    cfg    = load_config("config.yml")
    logger = setup_file_logger(cfg)

    # Load toggle overrides from config (optional section: console_toggles)
    toggle_cfg = cfg.get("console_toggles", {})
    for k, v in toggle_cfg.items():
        toggles.set(k, bool(v))

    validate_config(cfg, logger)

    mode      = cfg.get("mode", "once")
    total     = cfg.get("total_requests", 10)
    proxy_mgr = ProxyManager(cfg.get("proxy", {}), logger)
    counter   = Counter()

    print_banner(cfg, counter)
    logger.info("Traffic Simulator started")

    cycle = 0
    try:
        while True:
            cycle += 1
            run_cycle(cfg, counter, proxy_mgr, logger, cycle)

            if toggles.is_on("stats"):
                console.print()
                console.print(counter.rich_dashboard(cfg, cycle))
                console.print()

            if mode != "loop":
                break

            pause = random.uniform(5.0, 15.0)
            rprint("cycle", f"[muted]Pausing {pause:.1f}s before next cycle…[/muted]")
            logger.info(f"Pausing {pause:.1f}s before next cycle")
            time.sleep(pause)

    except KeyboardInterrupt:
        rprint("warning", "\n[warning]Interrupted by user (Ctrl+C).[/warning]")
        logger.info("Interrupted by user (Ctrl+C).")

    # Final summary dashboard
    console.print()
    console.print(counter.rich_dashboard(cfg, cycle))
    console.print(Panel(
        f"[stat_ok]✓ {counter.success}[/stat_ok]  [stat_fail]✗ {counter.failed}[/stat_fail]"
        f"  [muted]total=[/muted][stat_val]{counter.total}[/stat_val]"
        f"  [muted]rate=[/muted][stat_val]{counter.success_rate:.1f}%[/stat_val]"
        f"  [muted]elapsed=[/muted][stat_val]{counter.elapsed}[/stat_val]",
        title="[banner]  Session Finished  [/banner]",
        border_style="bright_cyan",
    ))
    logger.info(f"Session finished | {counter.summary()}")


if __name__ == "__main__":
    main()