import asyncio
import base64

from playwright.async_api import FilePayload, Page

from src.automation.answering_mixin import AnsweringMixin
from src.automation.form_interaction_mixin import FormInteractionMixin
from src.automation.modal_submit_mixin import ModalSubmitMixin
from src.config import RESUME_MIMETYPE
from src.logging_setup import log


class EasyApplyAgent(ModalSubmitMixin, FormInteractionMixin, AnsweringMixin):
    def __init__(self, page: Page):
        self.page = page
        self.collected_questions: list[dict] = []
        self._resume_uploaded = False
        self._country_not_in_list = False
        self._phone_filled = False
        self._location_filled = False
        self._skip_current_job = False
        self._skip_reason = ""

    async def find_and_click_easy_apply(self) -> bool:
        await self.page.wait_for_load_state("domcontentloaded")
        await asyncio.sleep(1)

        selectors = [
            'button:has-text("Easy Apply")',
            'button[aria-label*="Easy Apply"]',
            'a:has-text("Easy Apply")',
            '.jobs-apply-button--top-card button:has-text("Apply")',
            '.jobs-s-apply button:has-text("Apply")',
            "button.jobs-apply-button",
            'button:has-text("Apply")',
        ]
        combined_selector = ", ".join(selectors)

        try:
            log.info("Scanning for Easy Apply buttons...")
            await self.page.wait_for_selector(combined_selector, timeout=4000)
            buttons = await self.page.locator(combined_selector).all()

            for button in buttons:
                if not await button.is_visible() or not await button.is_enabled():
                    continue

                text_content = (await button.text_content() or "").strip().lower()
                if "easy apply" in text_content or "apply" in text_content:
                    log.info(f"Clicking Easy Apply button: '{text_content}'")
                    await button.scroll_into_view_if_needed()
                    await asyncio.sleep(0.3)

                    click_success = False
                    try:
                        await button.click(delay=50, no_wait_after=True, timeout=2000)
                        click_success = True
                    except Exception:
                        try:
                            await self.page.evaluate("(b)=>b.click()", button)
                            click_success = True
                        except Exception:
                            pass

                    if not click_success:
                        continue

                    log.info("Waiting for Easy Apply modal to appear...")
                    await asyncio.sleep(1)

                    modal_selectors = [
                        ".artdeco-modal.jobs-easy-apply-modal",
                        "div[role='dialog'].jobs-easy-apply-modal",
                        ".artdeco-modal-overlay.artdeco-modal-overlay--layer-default",
                        "div.artdeco-modal",
                    ]
                    combined_modal = ", ".join(modal_selectors)

                    try:
                        modal = await self.page.wait_for_selector(combined_modal, timeout=7000)
                        if modal and await modal.is_visible():
                            log.info("Easy Apply modal opened successfully")
                            return True
                    except Exception:
                        pass

        except Exception:
            pass

        log.warning("No functioning Easy Apply button detected, or modal failed to open.")
        return False

    async def _abort_easy_apply_modal(self) -> None:
        close_selectors = [
            ".artdeco-modal button[aria-label='Dismiss']",
            ".artdeco-modal button[aria-label='Dismiss dialog']",
            ".artdeco-modal button[aria-label='Close']",
            ".artdeco-modal .artdeco-modal__dismiss",
            ".artdeco-modal button:has-text('Cancel')",
        ]

        for selector in close_selectors:
            try:
                button = self.page.locator(selector).first
                if await button.count() and await button.is_visible():
                    await button.click(timeout=2000)
                    await asyncio.sleep(0.5)
                    break
            except Exception:
                continue

        try:
            await self.page.keyboard.press("Escape")
            await asyncio.sleep(0.3)
        except Exception:
            pass

        await self._handle_save_dialog()

    def consume_skip_reason(self) -> str:
        reason = self._skip_reason.strip()
        self._skip_current_job = False
        self._skip_reason = ""
        return reason

    def reset_for_new_job(self) -> None:
        self.collected_questions.clear()
        self._resume_uploaded = False
        self._country_not_in_list = False
        self._phone_filled = False
        self._location_filled = False
        self._skip_current_job = False
        self._skip_reason = ""
        log.info("Agent state reset for new job")


def make_resume_payload(b64: str, resume_filename: str) -> FilePayload:
    return FilePayload(
        name=resume_filename,
        mimeType=RESUME_MIMETYPE,
        buffer=base64.b64decode(b64),
    )
