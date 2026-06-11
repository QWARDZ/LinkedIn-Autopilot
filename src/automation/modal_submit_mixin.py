import asyncio

from playwright.async_api import FilePayload

from src.config import MY_CURRENT_CITY, MY_CURRENT_COUNTRY
from src.logging_setup import log


# Text values that represent an empty dropdown state across localized LinkedIn forms.
PLACEHOLDER_OPTION_TEXTS = {
    "",
    "select an option",
    "select",
    "choose",
    "please make a selection",
    "selecciona una opcion",
    "select...",
    "seleccionar",
    "wahlen",
    "selectionner",
    "seleziona",
    "selezionare",
    "choose an option",
}

COUNTRY_DROPDOWN_HINTS = (
    "country",
    "live",
    "reside",
    "where do you currently",
    "current location",
    "confirm the country",
    "which country",
    "country you currently live",
    "country in which",
    "please confirm",
    "currently reside",
)

NOT_LISTED_OPTION_HINTS = (
    "not listed",
    "not in list",
    "other",
    "others",
    "not mentioned",
    "not available",
    "unlisted",
)


class ModalSubmitMixin:
    async def fill_and_submit_modal(
        self,
        user: dict,
        resume_payload: FilePayload | None,
        max_steps: int = 15,
        cover_letter: str = "",
    ) -> bool:
        async def safe_click_modal_button() -> tuple[str, bool]:
            button_selectors = [
                "button[aria-label='Submit application']:not([disabled])",
                "button[aria-label='Review your application']:not([disabled])",
                "button[aria-label*='Continue to next step']:not([disabled])",
                "button[aria-label*='Continue applying']:not([disabled])",
                ".artdeco-modal button:has-text('Submit application'):not([disabled])",
                ".artdeco-modal button:has-text('Review'):not([disabled])",
                ".artdeco-modal button:has-text('Next'):not([disabled])",
                ".artdeco-modal button:has-text('Continue'):not([disabled])",
                ".artdeco-modal button.artdeco-button--primary:not([disabled])",
            ]

            for selector in button_selectors:
                try:
                    button = self.page.locator(selector).first

                    if not await button.count():
                        continue
                    if not await button.is_visible():
                        continue

                    label = (await button.text_content() or "").strip()
                    if len(label) > 50:
                        log.debug(f"Skipping - text too long: {label[:50]}...")
                        continue
                    if any(token in label.lower() for token in ["dialog content", "current value", "additional questions", "application powered"]):
                        log.debug("Skipping - contains dialog content")
                        continue

                    log.info(f"Found button: '{label}' with selector: {selector}")
                    await button.scroll_into_view_if_needed()
                    await asyncio.sleep(0.5)
                    log.info(f"Clicking: '{label}'")

                    try:
                        await button.click(timeout=5000)
                    except Exception:
                        await button.evaluate("el => el.click()")

                    await asyncio.sleep(2)
                    return label.lower(), True
                except Exception as exc:
                    log.debug(f"Error with selector {selector}: {exc}")
                    continue

            log.warning("Warning: No valid Next/Submit/Review button found")
            return "", False

        for step in range(max_steps):
            log.info(f"Wizard step {step + 1}")
            await self._handle_save_dialog()

            if self._skip_current_job:
                await self._abort_easy_apply_modal()
                return False

            if resume_payload and not self._resume_uploaded:
                await self._force_upload_resume(resume_payload)

            dropdown_roots = await self.page.locator(
                ".artdeco-modal.jobs-easy-apply-modal select, "
                ".artdeco-modal.jobs-easy-apply-modal [role='combobox']"
            ).all()

            for root in dropdown_roots:
                try:
                    if await root.is_hidden() or (await root.get_attribute("aria-disabled")) == "true":
                        continue

                    if await root.evaluate("el => el.tagName === 'SELECT'"):
                        current_value = await root.input_value()
                        if current_value and current_value.strip() and current_value.strip().lower() not in PLACEHOLDER_OPTION_TEXTS:
                            log.info(f"Dropdown already has real value: '{current_value}', skipping")
                            continue
                    else:
                        current_text = (await root.text_content() or "").strip().lower()
                        if current_text not in PLACEHOLDER_OPTION_TEXTS:
                            log.info(f"Combobox already has real selection: '{current_text}', skipping")
                            continue

                    question = await self._get_question_text(root)
                    options = await root.locator("option").all()
                    option_texts = []
                    for option in options:
                        text = (await option.text_content() or "").strip()
                        if text.lower() not in PLACEHOLDER_OPTION_TEXTS:
                            option_texts.append(text)

                    if option_texts:
                        question_with_opts = f"{question} (Options: {', '.join(option_texts)})"
                    else:
                        question_with_opts = question

                    self.collected_questions.append({"type": "dropdown", "text": question_with_opts})
                    smart_answer = self._get_smart_answer(question_with_opts, "select")

                    log.info(f"Processing dropdown: '{question_with_opts}...' - Answer: '{smart_answer}'")

                    options = await root.locator("option").all()
                    # Try the best match first; if we miss, choose the first non-placeholder option to keep progress.
                    match_found = False
                    for i, option in enumerate(options):
                        txt = (await option.text_content() or "").strip().lower()
                        if txt in PLACEHOLDER_OPTION_TEXTS:
                            continue

                        sa = smart_answer.lower()
                        if sa == txt or (sa in txt and len(sa) > 1) or (txt in sa and len(txt) > 1):
                            try:
                                await root.select_option(index=i)
                                log.info(f"Selected matching option '{txt}'")
                                match_found = True
                                break
                            except Exception:
                                pass

                    if not match_found and len(options) > 0:
                        for i, option in enumerate(options):
                            txt = (await option.text_content() or "").strip().lower()
                            if txt not in PLACEHOLDER_OPTION_TEXTS:
                                try:
                                    await root.select_option(index=i)
                                    log.info(f"Warning: No exact AI match '{smart_answer}' found; fallback to '{txt}'")
                                    match_found = True
                                    break
                                except Exception:
                                    pass

                        if not match_found and len(options) > 1:
                            try:
                                await root.select_option(index=1)
                            except Exception:
                                pass

                    # Country fields often chain into a second text field when the selected country is missing.
                    is_country_dropdown = any(keyword in question.lower() for keyword in COUNTRY_DROPDOWN_HINTS)

                    if is_country_dropdown:
                        log.info(f"Detected country dropdown: {question}")

                        if await root.evaluate("el => el.tagName === 'SELECT'"):
                            options = await root.locator("option").all()
                            country_found = False
                            not_listed_index = -1
                            target_country = str(MY_CURRENT_COUNTRY).strip().lower()

                            log.info(f"Found {len(options)} options in country dropdown")

                            for i, option in enumerate(options):
                                txt = (await option.text_content() or "").lower().strip()
                                val = (await option.get_attribute("value") or "").lower().strip()

                                if target_country and (target_country in txt or target_country in val):
                                    await root.select_option(index=i)
                                    log.info(f"Found and selected profile country '{MY_CURRENT_COUNTRY}': {txt}")
                                    country_found = True
                                    break

                            if not country_found:
                                log.info(f"Profile country '{MY_CURRENT_COUNTRY}' not found - searching for 'Not listed'")
                                for i, option in enumerate(options):
                                    txt = (await option.text_content() or "").lower().strip()

                                    if any(phrase in txt for phrase in NOT_LISTED_OPTION_HINTS):
                                        not_listed_index = i
                                        log.info(f"Found 'Not listed' at index {i}: '{txt}'")
                                        break

                                if not_listed_index >= 0:
                                    log.info(f"Selecting 'Not listed' at index {not_listed_index}")
                                    await root.select_option(index=not_listed_index)
                                    await asyncio.sleep(1.0)

                                    self._country_not_in_list = True
                                    log.info("Flag set: _country_not_in_list = True")
                        continue

                except Exception as exc:
                    log.debug(f"Dropdown error: {exc}")

            # Some country selectors open a follow-up free-text box; fill it only after the Not listed branch.
            if self._country_not_in_list:
                log.info("Looking for follow-up country text field...")
                await asyncio.sleep(0.5)

                all_text_inputs = await self.page.locator(
                    ".artdeco-modal.jobs-easy-apply-modal input[type='text'], "
                    ".artdeco-modal.jobs-easy-apply-modal textarea"
                ).all()

                for follow_up_input in all_text_inputs:
                    try:
                        current_value = (await follow_up_input.input_value() or "").strip()
                        if not current_value and self._country_not_in_list:
                            await follow_up_input.fill(MY_CURRENT_COUNTRY)
                            log.info(f"Filled follow-up country field: {MY_CURRENT_COUNTRY}")
                            self._country_not_in_list = False
                            break
                    except Exception as exc:
                        log.debug(f"Follow-up field error: {exc}")

            text_inputs = await self.page.locator(
                ".artdeco-modal.jobs-easy-apply-modal input[type='text'], "
                ".artdeco-modal.jobs-easy-apply-modal input[type='number'], "
                ".artdeco-modal.jobs-easy-apply-modal input[type='email'], "
                ".artdeco-modal.jobs-easy-apply-modal input[type='tel'], "
                ".artdeco-modal.jobs-easy-apply-modal input:not([type]), "
                ".artdeco-modal.jobs-easy-apply-modal textarea"
            ).all()

            for input_element in text_inputs:
                try:
                    if await input_element.is_disabled():
                        continue

                    current_value = (await input_element.input_value()).strip()
                    question = await self._get_question_text(input_element)
                    typ = (await input_element.get_attribute("type") or "").lower()
                    name = (await input_element.get_attribute("name") or "").lower()
                    placeholder = (await input_element.get_attribute("placeholder") or "").lower()
                    field_context = " ".join(part for part in [question, name, placeholder] if part).strip()
                    is_numeric_field = self._is_numeric_question(field_context or question, typ)

                    if current_value and is_numeric_field and self._extract_first_int(current_value) is None:
                        log.warning(f"Numeric field '{question}' had invalid value '{current_value}'. Replacing it.")
                        await input_element.click()
                        await input_element.press("Control+A")
                        await input_element.press("Delete")
                        await asyncio.sleep(0.2)
                        current_value = ""

                    if (
                        typ == "tel"
                        or any(phone_word in (name + placeholder + question.lower()) for phone_word in ["phone", "mobile", "contact"])
                        or "phone number" in question.lower()
                        or "mobile phone" in question.lower()
                    ):
                        if not self._phone_filled:
                            if not current_value or current_value.lower() == "yes" or not current_value.replace("+", "").replace("-", "").replace(" ", "").isdigit():
                                answer = user["phone"]
                                await input_element.click()
                                await input_element.press("Control+A")
                                await input_element.press("Delete")
                                await asyncio.sleep(0.2)
                                await input_element.fill(answer)
                                log.info(f"Filled phone: {answer}")
                                self._phone_filled = True
                        continue

                    if any(word in question.lower() for word in ["location", "city", "where do you", "live", "reside"]) and not any(word in question.lower() for word in ["country"]):
                        if not self._location_filled:
                            success = await self._handle_location_autocomplete(input_element, MY_CURRENT_CITY)
                            if success:
                                self._location_filled = True
                        continue

                    if current_value:
                        is_invalid = await input_element.get_attribute("aria-invalid")
                        if is_invalid == "true" or await input_element.evaluate("el => el.closest && el.closest('.artdeco-text-input--error') !== null"):
                            log.warning(f"Field '{question}' is filled but marked invalid; retrying.")
                            await input_element.click()
                            await input_element.press("Control+A")
                            await input_element.press("Delete")
                            await asyncio.sleep(0.2)
                        else:
                            continue

                    if typ == "email" or "email" in name:
                        await input_element.fill(user["email"])
                    elif "first" in name:
                        await input_element.fill(user["first"])
                    elif "last" in name:
                        await input_element.fill(user["last"])
                    elif self._country_not_in_list and any(token in (placeholder + question.lower()) for token in ["country", "specify", "other"]):
                        continue
                    elif cover_letter and any(
                        kw in question.lower()
                        for kw in [
                            "cover letter",
                            "covering letter",
                            "letter of motivation",
                            "motivation letter",
                            "why do you want",
                            "why are you interested",
                            "why do you wish",
                            "additional information",
                            "tell us about yourself",
                            "why should we hire",
                            "message to hiring",
                        ]
                    ):
                        await input_element.fill(cover_letter)
                        log.info(f"Injected AI cover letter into: '{question[:60]}'")
                    else:
                        answer_field_type = "number" if is_numeric_field else "text"
                        answer = self._get_smart_answer(field_context or question, answer_field_type)

                        if self._skip_current_job:
                            await self._abort_easy_apply_modal()
                            return False

                        await input_element.fill(answer)

                        await asyncio.sleep(0.5)

                        try:
                            await input_element.press("Tab")
                            await asyncio.sleep(0.5)

                            error_texts = []
                            error_locators = await self.page.locator(
                                ".artdeco-inline-feedback__message, [role='alert'], .error-message, .validation-error, form span[id*='error']"
                            ).all()

                            for error in error_locators:
                                if await error.is_visible():
                                    text = await error.text_content()
                                    if text and text.strip() and len(text.strip()) > 3:
                                        error_texts.append(text.strip())

                            if error_texts:
                                error_message = " | ".join(set(error_texts))
                                log.warning(f"Validation error detected: '{error_message}'. Asking AI for correction...")

                                new_answer = self._get_smart_answer(
                                    field_context or question,
                                    answer_field_type,
                                    error_message=error_message,
                                )

                                if self._skip_current_job:
                                    await self._abort_easy_apply_modal()
                                    return False

                                await input_element.click()
                                await input_element.press("Control+A")
                                await input_element.press("Delete")
                                await asyncio.sleep(0.2)
                                await input_element.fill(new_answer)
                                await asyncio.sleep(0.5)
                                log.info(f"Filled corrected answer: {new_answer}")

                        except Exception as exc:
                            log.debug(f"Error checking validation: {exc}")

                except Exception as exc:
                    log.debug(f"Text input error: {exc}")

            radios = await self.page.locator(".artdeco-modal.jobs-easy-apply-modal input[type='radio']").all()
            seen_groups = set()

            for radio in radios:
                try:
                    name = await radio.get_attribute("name") or ""
                    if not name or name in seen_groups:
                        continue
                    seen_groups.add(name)

                    group = self.page.locator(f'input[type="radio"][name="{name}"]')
                    group_radios = await group.all()

                    option_tuples = []
                    for entry in group_radios:
                        rid = await entry.get_attribute("id") or ""
                        label = self.page.locator(f'label[for="{rid}"]').first
                        label_text = (await label.text_content() or "").strip() if await label.count() else ""
                        value_attr = (await entry.get_attribute("value") or "").strip()
                        display = label_text or value_attr
                        option_tuples.append((entry, label, display))

                    question = await self._get_question_text(radio)
                    options_str = ", ".join([item[2] for item in option_tuples if item[2]])
                    question_with_opts = f"{question} (Options: {options_str})"

                    smart_answer = self._get_smart_answer(question_with_opts, "radio")
                    sa_lower = smart_answer.lower()
                    log.info(f"Radio group '{question}' -> AI answer: '{smart_answer}'")

                    clicked = False
                    for entry, label, display in option_tuples:
                        val = (await entry.get_attribute("value") or "").lower()
                        dis = display.lower()
                        if sa_lower in dis or dis in sa_lower or sa_lower in val or val in sa_lower:
                            if await label.count() and await label.is_visible():
                                await label.click()
                            else:
                                await entry.check()
                            log.info(f"Radio: selected '{display}'")
                            clicked = True
                            break

                    if not clicked:
                        for entry, label, display in option_tuples:
                            val = (await entry.get_attribute("value") or "").lower()
                            dis = display.lower()
                            if any(token in (val + dis) for token in ["yes", "true", "y"]):
                                if await label.count() and await label.is_visible():
                                    await label.click()
                                else:
                                    await entry.check()
                                log.info(f"Radio fallback: selected '{display}'")
                                break

                except Exception as exc:
                    log.debug(f"Radio error: {exc}")

            await self._handle_save_dialog()
            await self._scroll_modal_bottom()
            await asyncio.sleep(1)

            label, clicked = await safe_click_modal_button()

            if not clicked:
                log.warning("No Next/Submit button found")
                return False

            await self._handle_save_dialog()

            if "submit application" in label:
                log.info("Application submitted successfully")
                await asyncio.sleep(2)
                return True

            if any(token in label for token in ["finish", "done"]):
                log.info("Application completed")
                return True

        log.error("Error: Wizard limit reached without submission")
        return False
