# Usage

`proxied_selenium` provides utilities for routing Selenium Chrome WebDriver traffic through an authenticated HTTP proxy by running a local, unauthenticated proxy bridge on `127.0.0.1`.

## Python API

All public symbols are exported from `proxied_selenium`:

```python
from proxied_selenium import (
    AuthenticatedProxyBridge,
    apply_proxy_to_options,
    maybe_proxy_context,
)
```

### `AuthenticatedProxyBridge`

Context manager that starts a local threaded TCP proxy server on `127.0.0.1` (ephemeral port) and forwards HTTP `CONNECT` tunnels to an upstream proxy with a Basic `Proxy-Authorization` header.

```python
class AuthenticatedProxyBridge:
    def __init__(
        self,
        upstream_host: str,
        upstream_port: str,
        username: str,
        password: str,
    )

    @property
    def proxy_url(self) -> str:
        ...
```

Behavior:

- Raises `RuntimeError("Proxy credentials missing; set PROXY_* values.")` if any of `upstream_host`, `upstream_port`, `username`, or `password` is falsy.
- Converts `upstream_port` to `int` during initialization.
- On `__enter__`, binds a threaded TCP server (`daemon_threads = True`, `allow_reuse_address = True`) to `127.0.0.1:0` and starts serving in a daemon thread.
- `proxy_url` returns `f"http://{self.listen_host}:{self.listen_port}"` (e.g. `http://127.0.0.1:54321`). Access it inside the `with` block, as `listen_port` is `None` before entering.
- On `__exit__`, calls `shutdown()` and `server_close()` on the server and joins the server thread with a 2-second timeout.

Example:

```python
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from proxied_selenium import AuthenticatedProxyBridge, apply_proxy_to_options

with AuthenticatedProxyBridge(
    upstream_host="proxy.example.com",
    upstream_port="8080",
    username="your_username",
    password="your_password",
) as bridge:
    options = Options()
    options.add_argument("--headless")
    apply_proxy_to_options(options, bridge.proxy_url)

    with webdriver.Chrome(options=options) as driver:
        driver.get("https://httpbin.org/ip")
        print(driver.page_source)
```

### `apply_proxy_to_options`

Configures a `selenium.webdriver.chrome.options.Options` instance to route traffic through the local bridge.

```python
def apply_proxy_to_options(
    chrome_options: Options,
    proxy_url: Optional[str],
) -> None
```

Behavior:

- When `proxy_url` is truthy, appends:
  - `--proxy-server={proxy_url}`
  - `--proxy-bypass-list=<-loopback>`
- When `proxy_url` is `None` or empty, leaves `chrome_options` unchanged.

### `maybe_proxy_context`

Context manager that conditionally starts an `AuthenticatedProxyBridge` only when all four proxy parameters are truthy.

```python
@contextmanager
def maybe_proxy_context(
    proxy_host: str,
    proxy_port: str,
    username: str,
    password: str,
)
```

Behavior:

- If `all([proxy_host, proxy_port, username, password])` is true, enters `AuthenticatedProxyBridge(proxy_host, proxy_port, username, password)` and yields the bridge instance.
- Otherwise, yields `None`.

Example:

```python
import os
from selenium.webdriver.chrome.options import Options
from proxied_selenium import apply_proxy_to_options, maybe_proxy_context

with maybe_proxy_context(
    proxy_host=os.environ.get("PROXY_HOST"),
    proxy_port=os.environ.get("PROXY_PORT"),
    username=os.environ.get("PROXY_USERNAME"),
    password=os.environ.get("PROXY_PASSWORD"),
) as bridge:
    options = Options()
    options.add_argument("--headless")
    if bridge:
        apply_proxy_to_options(options, bridge.proxy_url)
```

## Running the Example Script

`example.py` tests both a direct headless Chrome connection and a proxied connection against `https://httpbin.org/ip` and compares the reported IP addresses.

1. Install dependencies (including `python-dotenv` for `.env` loading):

```bash
pip install -r requirements.txt
```

2. Create a `.env` file in the repository root based on `.env.example`:

```dotenv
PROXY_HOST=proxy.example.com
PROXY_PORT=8080
PROXY_USERNAME=your_username
PROXY_PASSWORD=your_password
```

3. Run the script:

```bash
python3 example.py
```

If `.env` is absent or any of `PROXY_HOST`, `PROXY_PORT`, `PROXY_USERNAME`, or `PROXY_PASSWORD` is unset, `example.py` runs only the direct connection test and skips the proxy test.

## Protocol Constraints and Troubleshooting

- **HTTPS / `CONNECT` only:** The local bridge only handles HTTP `CONNECT` requests. Plain HTTP (non-`CONNECT`) proxy requests receive `HTTP/1.1 405 Only CONNECT supported by proxy helper`.
- **Upstream unreachable (`502 Failed to reach upstream proxy`):** Raised when the bridge cannot open a TCP connection to `(upstream_host, upstream_port)` within the 30-second socket timeout. Check host, port, and network connectivity.
- **Upstream rejected tunnel (`502 Upstream proxy refused tunnel`):** Raised when the upstream proxy does not return an HTTP `200` status for the `CONNECT` request (for example, invalid username/password or proxy access restrictions).
- **Idle tunnel timeout:** Active tunnels are relayed with a 30-second `select` timeout; idle connections close after 30 seconds without data in either direction.
- **Missing credentials (`RuntimeError`):** `AuthenticatedProxyBridge` requires all four arguments (`upstream_host`, `upstream_port`, `username`, `password`) to be non-empty. Use `maybe_proxy_context` if proxying is optional.
