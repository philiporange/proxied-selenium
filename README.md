# Proxied Selenium

Utilities for running Selenium through authenticated HTTP proxies.

Chrome headless cannot respond to proxy authentication prompts, so simply
setting `--proxy-server=http://user:pass@host:port` fails with HTTP 407. This
module exposes a tiny local proxy (`AuthenticatedProxyBridge`) that injects the
credentials before forwarding traffic to the upstream proxy, plus helpers to
configure Selenium to use that bridge.

## Features

- Local proxy bridge that handles authenticated proxy connections
- Context manager for easy setup and teardown
- Selenium Chrome options integration
- Thread-safe operation with daemon threads

## Installation

```bash
pip install proxied-selenium
```

## Usage

### Basic Usage

```python
from selenium import webdriver
from proxied_selenium import AuthenticatedProxyBridge, apply_proxy_to_options

# Set up the proxy bridge
with AuthenticatedProxyBridge(
    upstream_host="proxy.example.com",
    upstream_port="8080",
    username="your_username",
    password="your_password"
) as bridge:
    # Configure Chrome options
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    apply_proxy_to_options(options, bridge.proxy_url)

    # Create driver with proxy
    driver = webdriver.Chrome(options=options)
    driver.get("https://httpbin.org/ip")
    print(driver.page_source)
    driver.quit()
```

### Optional Proxy Handling

```python
from proxied_selenium import maybe_proxy_context, apply_proxy_to_options
import os

# Use environment variables or None for no proxy
with maybe_proxy_context(
    proxy_host=os.environ.get("PROXY_HOST"),
    proxy_port=os.environ.get("PROXY_PORT"),
    username=os.environ.get("PROXY_USER"),
    password=os.environ.get("PROXY_PASS")
) as bridge:
    options = webdriver.ChromeOptions()
    if bridge:
        apply_proxy_to_options(options, bridge.proxy_url)

    driver = webdriver.Chrome(options=options)
    # ... use driver
```

## API Reference

### AuthenticatedProxyBridge

Context manager that creates a local unauthenticated proxy for Chrome/requests.

```python
class AuthenticatedProxyBridge:
    def __init__(self, upstream_host: str, upstream_port: str, username: str, password: str)

    @property
    def proxy_url(self) -> str
        # Returns the local proxy URL (e.g., "http://127.0.0.1:12345")
```

### apply_proxy_to_options

Applies proxy settings to Chrome WebDriver options.

```python
def apply_proxy_to_options(chrome_options: Options, proxy_url: Optional[str]) -> None
```

### maybe_proxy_context

Helper context manager that yields an `AuthenticatedProxyBridge` when credentials exist, otherwise yields `None`.

```python
@contextmanager
def maybe_proxy_context(proxy_host: str, proxy_port: str, username: str, password: str)
```

## Requirements

- Python 3.8+
- Selenium 4.0+

## License

CC0 - Public Domain