"""2Captcha integration for solving Cloudflare Turnstile challenges."""

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)

TWOCAPTCHA_IN = "https://2captcha.com/in.php"
TWOCAPTCHA_RES = "https://2captcha.com/res.php"


class CaptchaSolver:
    """Solve Cloudflare Turnstile CAPTCHAs via the 2Captcha API."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    async def solve_turnstile(self, sitekey: str, page_url: str) -> str | None:
        """Submit a Turnstile challenge and poll for the solution token.

        Returns the token string, or None on failure.
        """
        logger.info("Solving Turnstile captcha for %s (sitekey=%s...)", page_url, sitekey[:12])

        async with httpx.AsyncClient(timeout=30) as client:
            # Submit the captcha
            resp = await client.post(TWOCAPTCHA_IN, data={
                "key": self._api_key,
                "method": "turnstile",
                "sitekey": sitekey,
                "pageurl": page_url,
                "json": "1",
            })
            result = resp.json()

            if result.get("status") != 1:
                logger.error("2Captcha submit failed: %s", result.get("request"))
                return None

            captcha_id = result["request"]
            logger.info("2Captcha task created: %s", captcha_id)

            # Poll for result (max ~3 minutes)
            for attempt in range(36):
                await asyncio.sleep(5)
                resp = await client.get(TWOCAPTCHA_RES, params={
                    "key": self._api_key,
                    "action": "get",
                    "id": captcha_id,
                    "json": "1",
                })
                result = resp.json()

                if result.get("status") == 1:
                    token = result["request"]
                    logger.info("2Captcha solved successfully")
                    return token

                if result.get("request") != "CAPCHA_NOT_READY":
                    logger.error("2Captcha error: %s", result.get("request"))
                    return None

            logger.error("2Captcha timed out after 3 minutes")
            return None

    @staticmethod
    async def detect_turnstile(page) -> str | None:
        """Detect a Cloudflare Turnstile challenge on the page.

        Returns the sitekey if found, None otherwise.
        """
        # Check for Turnstile widget
        selectors = [
            "div.cf-turnstile[data-sitekey]",
            "div[data-sitekey]",
            "iframe[src*='challenges.cloudflare.com']",
        ]
        for sel in selectors:
            locator = page.locator(sel)
            if await locator.count() > 0:
                sitekey = await locator.first.get_attribute("data-sitekey")
                if sitekey:
                    logger.info("Turnstile detected with sitekey: %s...", sitekey[:12])
                    return sitekey

        # Check for Turnstile in iframe
        frames = page.frames
        for frame in frames:
            if "challenges.cloudflare.com" in (frame.url or ""):
                # Try to get sitekey from parent page
                sitekey = await page.evaluate(
                    "() => document.querySelector('[data-sitekey]')?.dataset?.sitekey"
                )
                if sitekey:
                    logger.info("Turnstile detected via iframe, sitekey: %s...", sitekey[:12])
                    return sitekey

        return None

    @staticmethod
    async def inject_token(page, token: str) -> bool:
        """Inject the solved token into the Turnstile response field and submit."""
        try:
            await page.evaluate(f"""() => {{
                // Set the hidden response input
                const input = document.querySelector('[name="cf-turnstile-response"]')
                    || document.querySelector('input[name="cf-turnstile-response"]');
                if (input) {{
                    input.value = '{token}';
                }}

                // Try to trigger the Turnstile callback
                if (window.turnstile) {{
                    // Find the widget ID and call the callback
                    const widgets = document.querySelectorAll('.cf-turnstile');
                    widgets.forEach(w => {{
                        const cb = w.dataset.callback;
                        if (cb && typeof window[cb] === 'function') {{
                            window[cb]('{token}');
                        }}
                    }});
                }}

                // Also try submitting the form
                const form = document.querySelector('form');
                if (form) {{
                    form.submit();
                }}
            }}""")
            logger.info("Turnstile token injected")
            return True
        except Exception as e:
            logger.warning("Failed to inject Turnstile token: %s", e)
            return False
