"""Check the browser endpoint without starting another application.

Usage (inside the codespace): python3 .devcontainer/browser/check.py
"""
import json
import time
import urllib.error
import urllib.request


def check():
    for attempt in range(30):
        try:
            with urllib.request.urlopen('http://127.0.0.1:3000/', timeout=3) as response:
                body = response.read(1024 * 1024)
                if response.status == 200 and b'<html' in body.lower():
                    print(json.dumps({'browser_http': response.status,
                                      'url': 'http://localhost:3000',
                                      'scope': 'HTTP only; test editing and saving in the browser'}))
                    return
        except (OSError, urllib.error.URLError):
            pass
        if attempt < 29:
            time.sleep(2)
    raise SystemExit('Browser endpoint not ready after 30 attempts. Check docker compose logs desktop.')


if __name__ == '__main__':
    check()
