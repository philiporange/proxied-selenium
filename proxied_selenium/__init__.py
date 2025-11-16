"""
Utilities for running Selenium through authenticated HTTP proxies.

Chrome headless cannot respond to proxy authentication prompts, so simply
setting `--proxy-server=http://user:pass@host:port` fails with HTTP 407.  This
module exposes a tiny local proxy (AuthenticatedProxyBridge) that injects the
credentials before forwarding traffic to the upstream proxy, plus helpers to
configure Selenium to use that bridge.
"""

from .proxied_selenium import (
    AuthenticatedProxyBridge,
    apply_proxy_to_options,
    maybe_proxy_context,
)

__all__ = ["AuthenticatedProxyBridge", "apply_proxy_to_options", "maybe_proxy_context"]