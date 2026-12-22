# Suggested fix for bug #8: Page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:8001/

**Affected file:** `demo-app/index.html`

## Explanation

The test script is trying to open a page at http://127.0.0.1:8001/, but nothing is listening on that address/port, so the browser receives a connection‑refused error. This usually happens when the local development server hasn’t been started, has crashed, or is configured to use a different port.

## Suggested code fix

```
```python
# tester.py – ensure the local server is running before navigating
import subprocess
import time
from playwright.sync_api import sync_playwright

# Start a simple HTTP server on port 8001 (replace with your actual app start command)
server_process = subprocess.Popen(["python", "-m", "http.server", "8001"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

# Give the server a moment to start
time.sleep(1)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    try:
        page.goto("http://127.0.0.1:8001/", wait_until="domcontentloaded")
        # ... your test logic here ...
    finally:
        browser.close()
        server_process.terminate()
        server_process.wait()
```
```
