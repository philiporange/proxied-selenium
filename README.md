# Proxied Selenium

Utilities for running Selenium through authenticated HTTP proxies.

Headless Chrome cannot respond to proxy authentication prompts, so passing `--proxy-server=http://user:pass@host:port` fails with HTTP 407. This package provides a local unauthenticated proxy bridge (`AuthenticatedProxyBridge`) that accepts `CONNECT` tunnel requests from Chrome, injects HTTP Basic `Proxy-Authorization` headers, and forwards traffic to the upstream proxy, along with helpers for configuring Selenium Chrome options.

## Features

- Local `127.0.0.1` proxy bridge on an ephemeral port that injects `Proxy-Authorization` headers for HTTP `CONNECT` tunnels
- Context manager lifecycle (`AuthenticatedProxyBridge`) for automatic startup and teardown on daemon threads
- Optional proxy wrapper (`maybe_proxy_context`) that yields `None` when credentials are not configured
- Chrome WebDriver helper (`apply_proxy_to_options`) to configure `--proxy-server` and `--proxy-bypass-list`

## Installation

Install from source:

```bash
pip install -e .
```

To also run `example.py` (which uses `python-dotenv`):

```bash
pip install -r requirements.txt
```

Requires Python 3.8+ and `selenium>=4.0.0`.

## Quick Start

```python
from selenium import webdriver
from proxied_selenium import AuthenticatedProxyBridge, apply_proxy_to_options

with AuthenticatedProxyBridge(
    upstream_host="proxy.example.com",
    upstream_port="8080",
    username="your_username",
    password="your_password",
) as bridge:
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    apply_proxy_to_options(options, bridge.proxy_url)

    with webdriver.Chrome(options=options) as driver:
        driver.get("https://httpbin.org/ip")
        print(driver.page_source)
```

### Optional Proxy via Environment Variables

```python
import os
from selenium import webdriver
from proxied_selenium import apply_proxy_to_options, maybe_proxy_context

with maybe_proxy_context(
    proxy_host=os.environ.get("PROXY_HOST"),
    proxy_port=os.environ.get("PROXY_PORT"),
    username=os.environ.get("PROXY_USERNAME"),
    password=os.environ.get("PROXY_PASSWORD"),
) as bridge:
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    if bridge:
        apply_proxy_to_options(options, bridge.proxy_url)

    with webdriver.Chrome(options=options) as driver:
        driver.get("https://httpbin.org/ip")
        print(driver.page_source)
```

## Project Structure

- `proxied_selenium/__init__.py` — Public exports: `AuthenticatedProxyBridge`, `apply_proxy_to_options`, `maybe_proxy_context`
- `proxied_selenium/proxied_selenium.py` — Threaded TCP proxy bridge (`CONNECT` tunneling with Basic auth) and Selenium option helpers
- `example.py` — Runnable script comparing direct and proxied IP addresses via `https://httpbin.org/ip`
- `.env.example` — Template for `example.py` proxy environment variables

See [USAGE.md](USAGE.md) for the full API reference, environment variable setup, and troubleshooting.
