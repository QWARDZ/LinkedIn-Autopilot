import asyncio

from playwright.async_api import FilePayload

from src.logging_setup import log


class FormInteractionMixin:
    async def _scroll_modal_bottom(self) -> None:
        await self.page.evaluate(
            """
            () => {
                const modal = document.querySelector('.artdeco-modal.jobs-easy-apply-modal');
                if (!modal) return;
                const walker = document.createTreeWalker(modal, NodeFilter.SHOW_ELEMENT);
                let box = null;
                while (walker.nextNode()) {
                    const el = walker.currentNode;
                    const st = getComputedStyle(el);
                    if ((st.overflowY === 'auto' || st.overflowY === 'scroll') &&
                        el.scrollHeight > el.clientHeight + 4) {
                        box = el;
                    }
                }
                (box || modal).scrollTop = (box || modal).scrollHeight;
            }
            """
        )
        await asyncio.sleep(0.4)

    async def _handle_location_autocomplete(self, input_element, location_text: str) -> bool:
        try:
            await input_element.click()
            await asyncio.sleep(0.2)

            for _ in range(3):
                await input_element.press("Control+A")
                await asyncio.sleep(0.1)
                await input_element.press("Delete")
                await asyncio.sleep(0.1)
                await input_element.press("Backspace")
                await asyncio.sleep(0.1)

            current_val = await input_element.input_value()
            if current_val.strip():
                log.info(f"Field still has content: '{current_val}', force clearing...")
                await input_element.fill("")
                await asyncio.sleep(0.2)

            city_only = location_text.split(",")[0].strip()
            log.info(f"Typing city: {city_only}")

            await input_element.press("Control+A")
            await asyncio.sleep(0.1)
            await input_element.press("Delete")
            await asyncio.sleep(0.1)
            await input_element.press("Backspace")
            await asyncio.sleep(0.1)

            for char in city_only:
                await input_element.type(char, delay=100)

            await asyncio.sleep(0.5)

            suggestion_selectors = [
                ".basic-typeahead__triggered-content li",
                ".typeahead-results li",
                ".typeahead-dropdown li",
                '[role="listbox"] li',
                '[role="option"]',
                ".dropdown-menu li",
                ".suggestions li",
                ".autocomplete-results li",
            ]

            suggestion_found = False
            for selector in suggestion_selectors:
                try:
                    await self.page.wait_for_selector(selector, timeout=3000)
                    suggestions = await self.page.locator(selector).all()

                    if suggestions:
                        log.info(f"Found {len(suggestions)} location suggestions")
                        first_suggestion = suggestions[0]
                        suggestion_text = await first_suggestion.text_content()
                        log.info(f"Auto-selecting first suggestion: {suggestion_text}")

                        await first_suggestion.scroll_into_view_if_needed()
                        await first_suggestion.click()
                        await asyncio.sleep(1.0)

                        final_value = await input_element.input_value()
                        log.info(f"Location selected: {final_value}")

                        suggestion_found = True
                        break

                except Exception:
                    continue

            if not suggestion_found:
                log.info("No suggestions dropdown found, pressing Tab to continue")
                await self.page.keyboard.press("Tab")
                await asyncio.sleep(0.5)

            return True

        except Exception as exc:
            log.debug(f"Location autocomplete error: {exc}")
            return False

    async def _force_upload_resume(self, payload: FilePayload) -> None:
        if self._resume_uploaded:
            return

        log.info("Searching for resume upload...")

        try:
            all_file_inputs = await self.page.locator("input[type='file']").all()
            log.info(f"Found {len(all_file_inputs)} file inputs total")

            for file_input in all_file_inputs:
                try:
                    is_visible = await file_input.is_visible()
                    input_id = await file_input.get_attribute("id") or ""
                    input_name = await file_input.get_attribute("name") or ""

                    log.info(f"File input: visible={is_visible}, id='{input_id}', name='{input_name}'")

                    if any(word in (input_id + input_name).lower() for word in ["cover", "letter"]):
                        log.info("Skipping cover letter input")
                        continue

                    await file_input.set_input_files(payload, timeout=3000)
                    log.info("Resume uploaded successfully")
                    self._resume_uploaded = True
                    return

                except Exception as exc:
                    log.debug(f"File input attempt failed: {exc}")
                    continue

        except Exception as exc:
            log.debug(f"File input search failed: {exc}")

        upload_buttons = [
            "button:has-text('Upload')",
            "button:has-text('Browse')",
            "label:has-text('Upload')",
            "[aria-label*='upload']",
            "[aria-label*='Upload']",
        ]

        for selector in upload_buttons:
            try:
                buttons = await self.page.locator(selector).all()
                for button in buttons:
                    if not await button.is_visible():
                        continue

                    button_text = await button.text_content() or ""
                    if "cover" in button_text.lower():
                        continue

                    log.info(f"Trying upload button: {button_text}")

                    try:
                        async with self.page.expect_file_chooser(timeout=3000) as chooser_info:
                            await button.click()

                        file_chooser = await chooser_info.value
                        await file_chooser.set_files(payload)
                        log.info("Resume uploaded via file chooser")
                        self._resume_uploaded = True
                        return

                    except Exception as exc:
                        log.debug(f"Upload button failed: {exc}")
                        continue
            except Exception:
                continue

        log.debug("No resume upload found this step - will try next step")

    async def _get_question_text(self, element) -> str:
        try:
            methods = [
                lambda: element.get_attribute("aria-label"),
                lambda: element.get_attribute("placeholder"),
                lambda: self._get_label_text(element),
                lambda: self._get_parent_text(element),
            ]

            for method in methods:
                try:
                    text = await method()
                    if text and text.strip():
                        return text.strip()
                except Exception:
                    continue

        except Exception:
            pass

        return "Unknown question"

    async def _get_label_text(self, element) -> str:
        element_id = await element.get_attribute("id")
        if element_id:
            label_elem = self.page.locator(f'label[for="{element_id}"]').first
            if await label_elem.is_visible():
                return await label_elem.text_content()
        return ""

    async def _get_parent_text(self, element) -> str:
        return await element.evaluate(
            """
            el => {
                let parent = el.parentElement;
                while (parent && parent !== document.body) {
                    const text = parent.textContent;
                    if (text && text.trim().length > 10) {
                        const lines = text.trim().split('\\n').map(l => l.trim()).filter(l => l);
                        for (let line of lines) {
                            if (line.includes('?') || line.length > 15) {
                                return line.substring(0, 200);
                            }
                        }
                    }
                    parent = parent.parentElement;
                }
                return '';
            }
            """
        )

    async def _handle_save_dialog(self) -> bool:
        try:
            dialog_selectors = [
                'div:has-text("Save this application?")',
                '[role="dialog"]:has-text("Save this application")',
                '.artdeco-modal:has-text("Save this application")',
            ]

            for selector in dialog_selectors:
                try:
                    if await self.page.locator(selector).is_visible():
                        log.info("Save dialog detected - clicking Discard")
                        discard_btn = self.page.locator('button:has-text("Discard")').first
                        if await discard_btn.is_visible():
                            await discard_btn.click()
                            await asyncio.sleep(1)
                            log.info("Clicked Discard on save dialog")
                            return True
                        break
                except Exception:
                    continue

        except Exception as exc:
            log.debug(f"Error handling save dialog: {exc}")

        return False