#!/usr/bin/env python3
"""
Example demonstrating proxied Selenium usage.

This script shows how to use the AuthenticatedProxyBridge to route Selenium
requests through an authenticated HTTP proxy and verify the IP address change.
"""

import os
import json
import time
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
except ImportError:
    print("Error: python-dotenv is required. Install with: pip install python-dotenv")
    exit(1)

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

from proxied_selenium import AuthenticatedProxyBridge, apply_proxy_to_options, maybe_proxy_context


def get_ip_address(driver: webdriver.Chrome) -> Optional[str]:
    """Get current IP address from httpbin.org."""
    try:
        driver.get("https://httpbin.org/ip")
        time.sleep(2)  # Wait for page to load

        # Try to get JSON response directly
        page_text = driver.page_source
        if '"origin"' in page_text:
            # Extract IP from the JSON response
            start = page_text.find('"origin":') + 10
            end = page_text.find('"', start)
            if end > start:
                ip = page_text[start:end].strip().strip('"')
                return ip

        # Fallback: look for IP address in page text
        import re
        ip_pattern = r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b'
        match = re.search(ip_pattern, page_text)
        return match.group() if match else None
    except Exception as e:
        print(f"Error getting IP address: {e}")
        return None


def main():
    """Main example function."""
    # Load environment variables from .env file
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        print(f"Loaded environment variables from {env_path}")
    else:
        print("Warning: .env file not found. Using direct connection only.")
        print("Create a .env file based on .env.example to test proxy functionality.")

    # Get proxy configuration from environment
    proxy_host = os.environ.get("PROXY_HOST")
    proxy_port = os.environ.get("PROXY_PORT")
    proxy_username = os.environ.get("PROXY_USERNAME")
    proxy_password = os.environ.get("PROXY_PASSWORD")

    # Set up Chrome options for headless operation
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")

    print("=== Proxied Selenium Example ===")

    # Test direct connection first
    print("\n1. Testing direct connection...")
    try:
        with webdriver.Chrome(options=chrome_options) as driver:
            direct_ip = get_ip_address(driver)
            if direct_ip:
                print(f"   Direct IP: {direct_ip}")
            else:
                print("   Failed to get direct IP address")
    except Exception as e:
        print(f"   Error with direct connection: {e}")
        return

    # Test with proxy if credentials are available
    if all([proxy_host, proxy_port, proxy_username, proxy_password]):
        print(f"\n2. Testing connection through proxy {proxy_host}:{proxy_port}...")

        with maybe_proxy_context(proxy_host, proxy_port, proxy_username, proxy_password) as bridge:
            # Create fresh Chrome options for proxy test
            proxy_options = Options()
            proxy_options.add_argument("--headless")
            proxy_options.add_argument("--no-sandbox")
            proxy_options.add_argument("--disable-dev-shm-usage")
            proxy_options.add_argument("--disable-gpu")

            if bridge:
                apply_proxy_to_options(proxy_options, bridge.proxy_url)
                print(f"   Using local proxy bridge at: {bridge.proxy_url}")

                try:
                    with webdriver.Chrome(options=proxy_options) as driver:
                        proxy_ip = get_ip_address(driver)
                        if proxy_ip:
                            print(f"   Proxy IP: {proxy_ip}")

                            if direct_ip and proxy_ip != direct_ip:
                                print(f"   ✅ SUCCESS: IP address changed from {direct_ip} to {proxy_ip}")
                            else:
                                print("   ⚠️  WARNING: IP address did not change (proxy may not be working)")
                        else:
                            print("   Failed to get proxy IP address")

                except Exception as e:
                    print(f"   Error with proxy connection: {e}")
                    print("   This could mean:")
                    print("   - Proxy credentials are incorrect")
                    print("   - Proxy server is not reachable")
                    print("   - Proxy server is not working properly")
            else:
                print("   Error: Failed to create proxy bridge")
    else:
        print("\n2. Skipping proxy test (missing credentials)")
        print("   Set the following environment variables to test proxy functionality:")
        print("   - PROXY_HOST")
        print("   - PROXY_PORT")
        print("   - PROXY_USERNAME")
        print("   - PROXY_PASSWORD")

    print("\n=== Example completed ===")


if __name__ == "__main__":
    main()