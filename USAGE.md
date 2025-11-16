The `proxied_selenium` project provides utilities to run Selenium WebDriver through authenticated HTTP proxies, bypassing the limitation where headless Chrome cannot handle proxy authentication prompts (HTTP 407). It achieves this by running a local proxy bridge that injects credentials before forwarding traffic to the upstream authenticated proxy.

### `AuthenticatedProxyBridge`

The `AuthenticatedProxyBridge` is a context manager that sets up a local, unauthenticated proxy server. This local server intercepts connection requests from Selenium, injects the necessary `Proxy-Authorization` header using the provided credentials, and forwards the request to the upstream authenticated proxy.

#### Initialization and Usage

To use the bridge, you must provide the host, port, username, and password for the upstream authenticated proxy. It must be used within a `with` statement to ensure the local proxy server is started and properly shut down.

```python
from proxied_selenium import AuthenticatedProxyBridge

# Replace with your actual proxy details
UPSTREAM_HOST = "proxy.example.com"
UPSTREAM_PORT = "8080"
USERNAME = "user"
PASSWORD = "password"

try:
    with AuthenticatedProxyBridge(
        upstream_host=UPSTREAM_HOST,
        upstream_port=UPSTREAM_PORT,
        username=USERNAME,
        password=PASSWORD
    ) as bridge:
        print(f"Local proxy bridge started at: {bridge.proxy_url}")
        # Use bridge.proxy_url to configure Selenium options
        # ...
except RuntimeError as e:
    print(f"Error initializing bridge: {e}")
```

*   The `AuthenticatedProxyBridge` is initialized with the upstream proxy details (`upstream_host`, `upstream_port`) and authentication credentials (`username`, `password`).
*   It raises a `RuntimeError` if any required proxy credentials are missing during initialization.
*   When entering the context (`__enter__`), it starts a local TCP server on `127.0.0.1` on an ephemeral port in a separate daemon thread.
*   When exiting the context (`__exit__`), it gracefully shuts down the local server and joins the thread.

#### Accessing the Local Proxy URL

The local URL where the bridge is listening can be accessed via the `proxy_url` property. This is the URL that must be passed to Selenium's Chrome options.

```python
from proxied_selenium import AuthenticatedProxyBridge

# Example setup (using dummy data)
UPSTREAM_HOST = "proxy.example.com"
UPSTREAM_PORT = "8080"
USERNAME = "user"
PASSWORD = "password"

with AuthenticatedProxyBridge(
    upstream_host=UPSTREAM_HOST,
    upstream_port=UPSTREAM_PORT,
    username=USERNAME,
    password=PASSWORD
) as bridge:
    local_proxy_url = bridge.proxy_url
    print(f"The URL to configure in Chrome options is: {local_proxy_url}")
    # Expected output format: http://127.0.0.1:#####
```

*   The `proxy_url` property returns the full URL string (e.g., `"http://127.0.0.1:12345"`) pointing to the running local proxy bridge.

### `apply_proxy_to_options`

This function is a helper used to correctly configure Selenium's Chrome options (`Options`) to use the local proxy URL provided by the `AuthenticatedProxyBridge`.

```python
from selenium.webdriver.chrome.options import Options
from proxied_selenium import AuthenticatedProxyBridge, apply_proxy_to_options

# Setup dummy proxy details
UPSTREAM_HOST = "proxy.example.com"
UPSTREAM_PORT = "8080"
USERNAME = "user"
PASSWORD = "password"

options = Options()
options.add_argument("--headless")

with AuthenticatedProxyBridge(
    upstream_host=UPSTREAM_HOST,
    upstream_port=UPSTREAM_PORT,
    username=USERNAME,
    password=PASSWORD
) as bridge:
    apply_proxy_to_options(options, bridge.proxy_url)

    # Check if the arguments were added
    print(options.arguments)
    # Expected output includes:
    # '--proxy-server=http://127.0.0.1:#####', '--proxy-bypass-list=<-loopback>'
```

*   `apply_proxy_to_options` takes a `selenium.webdriver.chrome.options.Options` object and the `proxy_url` string.
*   It adds the `--proxy-server={proxy_url}` argument to direct traffic to the local bridge.
*   It also adds `--proxy-bypass-list=<-loopback>` to ensure local traffic bypasses the proxy, which is generally good practice.
*   If `proxy_url` is `None`, no arguments are added.

### `maybe_proxy_context`

The `maybe_proxy_context` is a convenience context manager that simplifies conditional proxy setup. It checks if all required proxy credentials are provided; if so, it initializes and yields an `AuthenticatedProxyBridge`; otherwise, it yields `None`.

```python
from proxied_selenium import maybe_proxy_context
from selenium.webdriver.chrome.options import Options

# Scenario 1: Credentials provided
PROXY_HOST_1 = "host.com"
PROXY_PORT_1 = "8080"
USER_1 = "u"
PASS_1 = "p"

with maybe_proxy_context(PROXY_HOST_1, PROXY_PORT_1, USER_1, PASS_1) as bridge_1:
    print(f"Bridge 1 created: {bool(bridge_1)}")
    if bridge_1:
        options_1 = Options()
        # apply_proxy_to_options(options_1, bridge_1.proxy_url)

# Scenario 2: Missing credentials (e.g., port is missing)
PROXY_HOST_2 = "host.com"
PROXY_PORT_2 = ""
USER_2 = "u"
PASS_2 = "p"

with maybe_proxy_context(PROXY_HOST_2, PROXY_PORT_2, USER_2, PASS_2) as bridge_2:
    print(f"Bridge 2 created: {bool(bridge_2)}")
    if bridge_2:
        # This block will not execute
        pass
```

*   This context manager is useful when proxy configuration is optional, often sourced from environment variables.
*   It checks if all four arguments (`proxy_host`, `proxy_port`, `username`, `password`) are truthy.
*   If all are present, it behaves exactly like `AuthenticatedProxyBridge`.
*   If any are missing, it yields `None`, allowing the user to conditionally apply proxy settings.