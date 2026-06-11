import asyncio

from playwright.async_api import Page

from src.config import LINKEDIN_LOGIN_URL
from src.logging_setup import log


async def login(page: Page, user_id: str | None, password: str | None) -> bool:
    try:
        await page.goto(LINKEDIN_LOGIN_URL, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(5)

        if any(fragment in page.url for fragment in ["/feed", "/jobs", "/m/"]):
            log.info("Already logged in via saved session state!")
            return True

        log.info("Logging in using provided payload credentials...")
        if not user_id or not password:
            log.error("Error: MISSING CREDENTIALS: No saved session found and no LinkedIn credentials provided.")
            return False

        username_selectors = ["#username", "#session_key", "input[name='session_key']", "input[autocomplete='username']"]
        password_selectors = ["#password", "#session_password", "input[name='session_password']", "input[autocomplete='current-password']"]

        username_filled = False
        for selector in username_selectors:
            try:
                if await page.locator(selector).first.is_visible(timeout=3000):
                    await page.fill(selector, user_id, timeout=5000)
                    username_filled = True
                    break
            except Exception:
                continue

        if not username_filled:
            if any(fragment in page.url for fragment in ["/captcha", "/challenge", "/checkpoint", "security"]):
                log.error("Error: Hit LinkedIn Captcha/Security checkpoint before even rendering login fields.")
            else:
                log.error("Error: Could not find username input fields. The page layout may have changed.")
                await page.screenshot(path="login_error_debug.png")
            return False

        for selector in password_selectors:
            try:
                if await page.locator(selector).first.is_visible(timeout=3000):
                    await page.fill(selector, password, timeout=5000)
                    break
            except Exception:
                continue

        submit_selectors = ['button[type="submit"]', 'button[aria-label="Sign in"]', ".login__form_action_container button"]
        submitted = False
        for selector in submit_selectors:
            try:
                button = page.locator(selector).first
                if await button.is_visible(timeout=2000):
                    await button.click()
                    submitted = True
                    break
            except Exception:
                continue

        if not submitted:
            await page.keyboard.press("Enter")

        for _ in range(30):
            await asyncio.sleep(1)
            if any(fragment in page.url for fragment in ["/feed", "/jobs"]):
                log.info("Login successful")
                return True
            if any(fragment in page.url for fragment in ["/captcha", "/challenge", "/checkpoint", "security"]):
                log.error("Error: Login challenge/CAPTCHA encountered. Please log in manually through a regular browser first.")
                await asyncio.sleep(5)
                return False

        log.error("Error: Login timeout - stuck on page after clicking submit.")
        return False
    except Exception as exc:
        log.error(f"Login failed due to error: {exc}")
        return False


async def safe_goto(page: Page, url: str, retries: int = 3) -> bool:
    for attempt in range(retries):
        try:
            log.info(f"Navigating to job page (attempt {attempt + 1})")
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(2)
            return True
        except Exception as exc:
            log.warning(f"Navigation attempt {attempt + 1} failed: {exc}")
            if attempt < retries - 1:
                await asyncio.sleep(3)

    log.error(f"Error: Failed to navigate to {url}")
    return False
