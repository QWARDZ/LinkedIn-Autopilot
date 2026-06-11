import asyncio
import base64
import datetime
import os
import random
import urllib.parse
import webbrowser

from dotenv import load_dotenv
from playwright.async_api import async_playwright
from playwright_stealth.stealth import Stealth
from rich.live import Live
from rich.panel import Panel

from src.automation.easy_apply_agent import EasyApplyAgent, make_resume_payload
from src.config import EMAIL, FIRST_NAME, LAST_NAME, PHONE, app_settings
from src.logging_setup import console, log
from src.models import JobRecord, SessionStats
from src.services.ai import generate_cover_letter, generate_search_keywords, pre_screen_job_fit
from src.services.linkedin import login, safe_goto
from src.services.reporting import generate_html_report
from src.storage.json_store import (
    load_application_history,
    load_daily_stats,
    load_job_queue,
    resolve_workspace_path,
    save_application_history,
    save_daily_stats,
    save_job_queue,
)
from src.ui.dashboard import DashboardManager

STATE_FILE = "runtime/linkedin_state.json"
HISTORY_FILE = "runtime/application_history.json"
DAILY_STATS_FILE = "runtime/daily_stats.json"
QUEUE_FILE = "runtime/job_queue.json"


def _safe_int(value: object, default: int) -> int:
    try:
        return int(value)
    except Exception:
        return default


async def _collect_job_urls(
    page,
    search_keywords: str,
    search_location: str,
    max_applications: int,
    applied_jobs: list[str],
) -> list[list[str]]:
    keywords_encoded = urllib.parse.quote(search_keywords)
    location_encoded = urllib.parse.quote(search_location)
    start_index = 0
    job_urls: list[list[str]] = []

    console.print("[dim]Collecting fresh job listings...[/dim]")
    # We gather more than the daily target so prescreen skips/failures still leave enough candidates to process.
    while len(job_urls) < max_applications * 2:
        search_url = (
            "https://www.linkedin.com/jobs/search/?f_AL=true"
            f"&keywords={keywords_encoded}&location={location_encoded}"
            f"&sortBy=DD&start={start_index}"
        )
        if not await safe_goto(page, search_url):
            break

        await asyncio.sleep(3)
        await page.evaluate(
            """
            () => {
                const pane = document.querySelector('.jobs-search-results-list');
                if (pane) pane.scrollTop = pane.scrollHeight;
            }
            """
        )
        await asyncio.sleep(2)

        job_links = await page.locator("a.job-card-container__link").all()
        if not job_links:
            break

        new_jobs = 0
        for link in job_links:
            href = await link.get_attribute("href")
            if not href or "/jobs/view/" not in href:
                continue

            full_url = "https://www.linkedin.com" + href.split("?")[0]
            job_id = full_url.split("/view/")[1].split("/")[0] if "/view/" in full_url else full_url
            if job_id in applied_jobs or any(existing_id == job_id for _, existing_id in job_urls):
                continue

            job_urls.append([full_url, job_id])
            new_jobs += 1

        if new_jobs == 0:
            break
        start_index += 25

    return job_urls


async def _extract_job_metadata(page, index: int) -> tuple[str, str, str]:
    job_title = ""
    company_name = ""
    job_description = ""

    title_selectors = [
        ".job-details-jobs-unified-top-card__job-title h1",
        ".job-details-jobs-unified-top-card__job-title",
        ".jobs-unified-top-card__job-title h1",
        ".jobs-unified-top-card__job-title",
        "h1.t-24",
        "h1[class*='job-title']",
        ".jobs-details h1",
        "h1",
    ]
    for selector in title_selectors:
        try:
            element = page.locator(selector).first
            if await element.count() > 0:
                text = (await element.text_content() or "").strip()
                if text and len(text) > 2:
                    job_title = text
                    break
        except Exception:
            continue

    company_selectors = [
        ".job-details-jobs-unified-top-card__company-name a",
        ".job-details-jobs-unified-top-card__company-name",
        ".jobs-unified-top-card__company-name a",
        ".jobs-unified-top-card__company-name",
        ".jobs-unified-top-card__subtitle-primary-grouping a",
        "[class*='company-name'] a",
        "[class*='company-name']",
    ]
    for selector in company_selectors:
        try:
            element = page.locator(selector).first
            if await element.count() > 0:
                text = (await element.text_content() or "").strip()
                if text and len(text) > 1:
                    company_name = text
                    break
        except Exception:
            continue

    if not job_title or not company_name:
        try:
            page_title = await page.title()
            for sep in [" at ", " - ", " | "]:
                if sep not in page_title:
                    continue
                parts = page_title.split(sep)
                if not job_title and parts[0].strip():
                    job_title = parts[0].strip()
                if not company_name and len(parts) > 1:
                    company_name = parts[1].split("|")[0].strip()
                break
        except Exception:
            pass

    try:
        await page.wait_for_selector(".jobs-description__content", timeout=4000)
        job_description = await page.locator(".jobs-description__content").text_content() or ""
    except Exception:
        job_description = ""

    job_title = job_title or f"Job #{index}"
    company_name = company_name or "(company unknown)"
    return job_title, company_name, job_description


async def main() -> None:
    load_dotenv()

    api_key = os.getenv("AI_API_KEY") or os.getenv("GEMINI_API_KEY")
    email = os.getenv("LINKEDIN_EMAIL")
    password = os.getenv("LINKEDIN_PASSWORD")

    if not all([api_key, email, password]):
        console.print("[bold red]Error: Please set AI_API_KEY, LINKEDIN_EMAIL, and LINKEDIN_PASSWORD in .env[/bold red]")
        return

    console.print(
        Panel.fit(
            "[bold cyan]LinkedIn Autopilot[/bold cyan]\n"
            "[green]Automating your job search with smart AI[/green]",
            border_style="blue",
        )
    )

    job_url = app_settings.get("job_url", os.getenv("JOB_URL", ""))
    search_keywords_input = app_settings.get("search_keywords", os.getenv("SEARCH_KEYWORDS", "Junior Web Developer"))
    search_location = app_settings.get("search_location", os.getenv("SEARCH_LOCATION", "Worldwide"))
    resume_path_input = app_settings.get("resume_path", os.getenv("RESUME_PATH"))

    if str(search_keywords_input).upper() == "AUTO":
        console.print("[dim]Generating smart AI search keywords based on your config/data.json...[/dim]")
        generated_keywords = generate_search_keywords(api_key)
        if generated_keywords:
            search_keywords = generated_keywords
            console.print(f"[bold green]AI Generated Keywords:[/bold green] {search_keywords}")
        else:
            search_keywords = "Software Developer"
            console.print("[yellow]AI keyword generation failed, using fallback keywords.[/yellow]")
    else:
        search_keywords = str(search_keywords_input)

    if not resume_path_input:
        console.print("[bold red]Error: Resume path was not configured in config/data.json or RESUME_PATH.[/bold red]")
        return

    resume_path = str(resolve_workspace_path(str(resume_path_input)))
    if not os.path.exists(resume_path):
        console.print(f"[bold red]Error: Resume path '{resume_path}' does not exist.[/bold red]")
        return

    if job_url:
        console.print(f"[bold yellow]Target Job:[/bold yellow] {job_url}")
    else:
        console.print(f"[bold yellow]Keywords:[/bold yellow]   {search_keywords}")
        console.print(f"[bold yellow]Location:[/bold yellow]   {search_location}")
    console.print(f"[bold yellow]Resume:[/bold yellow]     {resume_path}\n")

    with open(resume_path, "rb") as file:
        pdf_bytes = file.read()
    b64_resume = base64.b64encode(pdf_bytes).decode("utf-8")

    playwright = await async_playwright().start()
    browser = await playwright.chromium.launch(headless=False)
    context = None

    try:
        state_path = resolve_workspace_path(STATE_FILE)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        context_args = {}
        if state_path.exists():
            context_args["storage_state"] = str(state_path)
            console.print("[dim]Found existing login state, loading...[/dim]")

        context = await browser.new_context(**context_args)
        page = await context.new_page()
        await Stealth().apply_stealth_async(page)

        console.print("\n[bold cyan]Checking LinkedIn session...[/bold cyan]")
        if not await login(page, email, password):
            console.print("[bold red]Error: Login failed[/bold red]")
            return

        await context.storage_state(path=str(state_path))

        agent = EasyApplyAgent(page)
        payload = make_resume_payload(b64_resume, os.path.basename(resume_path))
        # Keep one applicant payload shape for both direct and queued flows.
        user_profile = {"first": FIRST_NAME, "last": LAST_NAME, "email": EMAIL, "phone": PHONE}

        applied_jobs = load_application_history(HISTORY_FILE)

        max_applications = _safe_int(app_settings.get("max_daily_applications", 40), 40)
        daily_stats = load_daily_stats(DAILY_STATS_FILE)
        today_str = datetime.date.today().isoformat()
        applications_today = daily_stats.get(today_str, 0)
        if applications_today > 0:
            console.print(
                f"[dim]Resuming session - already applied to {applications_today} jobs today. Limit: {max_applications}[/dim]"
            )

        if job_url:
            console.print(f"\n[bold magenta]Applying directly to:[/bold magenta] {job_url}")
            if await safe_goto(page, job_url):
                if await agent.find_and_click_easy_apply():
                    success = await agent.fill_and_submit_modal(
                        user=user_profile,
                        resume_payload=payload,
                    )
                    skip_reason = agent.consume_skip_reason()
                    if success:
                        console.print("[bold green]Auto Apply Success![/bold green]")
                    elif skip_reason:
                        console.print(f"[bold yellow]Skipped:[/bold yellow] {skip_reason}")
                    else:
                        console.print("[bold red]Error: Auto Apply failed in modal.[/bold red]")
                else:
                    console.print("[yellow]Warning: No Easy Apply button found.[/yellow]")

            return

        stats = SessionStats()
        dashboard = DashboardManager(stats, max_applications)
        layout = dashboard.make_layout()

        job_urls = load_job_queue(applied_jobs, QUEUE_FILE)
        if job_urls:
            console.print(Panel.fit(f"[bold green]Resuming session... Loaded {len(job_urls)} remaining jobs from queue.[/bold green]"))
        else:
            job_urls = await _collect_job_urls(page, search_keywords, search_location, max_applications, applied_jobs)
            save_job_queue(job_urls, QUEUE_FILE)
            console.print(Panel.fit(f"[bold green]Found {len(job_urls)} new jobs. Starting live session...[/bold green]"))

        stats.total_queued = len(job_urls)
        await asyncio.sleep(1)

        with Live(layout, refresh_per_second=4, screen=True):
            dashboard.refresh(layout)

            for index, (job_link, job_id) in enumerate(job_urls, 1):
                if applications_today >= max_applications:
                    stats.log(f"[STOP] Daily limit ({max_applications}) reached.")
                    dashboard.refresh(layout)
                    break

                stats.current_job_url = job_link
                stats.current_job_title = f"Job {index}/{len(job_urls)} - loading..."
                dashboard.refresh(layout)

                agent.reset_for_new_job()

                if not await safe_goto(page, job_link):
                    stats.failed += 1
                    stats.log(f"[FAIL] Could not load page: {job_link}")
                    failed_record = JobRecord(
                        job_id=job_id,
                        url=job_link,
                        status="failed",
                        timestamp=datetime.datetime.now().strftime("%H:%M:%S"),
                    )
                    stats.job_records.append(failed_record)
                    dashboard.refresh(layout)
                    continue

                job_title, company_name, job_description = await _extract_job_metadata(page, index)
                stats.current_job_title = f"{job_title}  |  {company_name}"
                stats.log(f"[{index}/{len(job_urls)}] {job_title} / {company_name}")
                dashboard.refresh(layout)

                record = JobRecord(
                    job_id=job_id,
                    url=job_link,
                    title=job_title,
                    company=company_name,
                    timestamp=datetime.datetime.now().strftime("%H:%M:%S"),
                )

                if job_description:
                    stats.log("Prescreening with AI...")
                    dashboard.refresh(layout)
                    decision = pre_screen_job_fit(api_key, job_description)
                    if decision is False:
                        stats.skipped += 1
                        record.status = "skipped"
                        stats.log(f"[SKIP] Bad fit: {job_title}")
                        stats.job_records.append(record)
                        applied_jobs.append(job_id)
                        save_application_history(applied_jobs, HISTORY_FILE)
                        dashboard.refresh(layout)
                        continue
                    if decision is True:
                        stats.log("[OK] Good match, proceeding")
                    else:
                        stats.log("[WARN] Prescreen skipped")

                cover_letter = ""
                if job_description:
                    stats.log("Generating cover letter...")
                    dashboard.refresh(layout)
                    cover_letter = await generate_cover_letter(api_key, job_title, company_name, job_description)
                    if cover_letter:
                        stats.log(f"[OK] Cover letter ready ({len(cover_letter)} chars)")
                    else:
                        stats.log("[WARN] Cover letter skipped")
                    dashboard.refresh(layout)

                if await agent.find_and_click_easy_apply():
                    success = await agent.fill_and_submit_modal(
                        user=user_profile,
                        resume_payload=payload,
                        cover_letter=cover_letter,
                    )
                    skip_reason = agent.consume_skip_reason()

                    if success:
                        stats.applied += 1
                        applications_today += 1
                        record.status = "applied"
                        record.cover_letter = cover_letter
                        stats.log(f"[SENT] Applied: {job_title} / {company_name}")
                        applied_jobs.append(job_id)
                        save_application_history(applied_jobs, HISTORY_FILE)

                        daily_stats[today_str] = applications_today
                        save_daily_stats(daily_stats, DAILY_STATS_FILE)
                    elif skip_reason:
                        stats.skipped += 1
                        record.status = "skipped"
                        stats.log(f"[SKIP] {skip_reason}")
                        applied_jobs.append(job_id)
                        save_application_history(applied_jobs, HISTORY_FILE)
                    else:
                        stats.failed += 1
                        record.status = "failed"
                        stats.log(f"[FAIL] Modal error: {job_title}")
                else:
                    stats.failed += 1
                    record.status = "failed"
                    stats.log(f"[SKIP] External Apply (No Modal): {job_title}")

                stats.job_records.append(record)
                dashboard.refresh(layout)

                remaining_queue = job_urls[index:]
                save_job_queue(remaining_queue, QUEUE_FILE)

                try:
                    await asyncio.sleep(random.uniform(2.5, 4.5))
                except (KeyboardInterrupt, asyncio.CancelledError):
                    stats.log("[STOP] Session interrupted. Saving progress...")
                    dashboard.refresh(layout)
                    break

        console.print(
            Panel.fit(
                f"[bold green]Session Complete![/bold green]\n"
                f"Applied: {stats.applied}  Skipped: {stats.skipped}  Failed: {stats.failed}",
                border_style="green",
            )
        )

        console.print("[dim]Generating session report...[/dim]")
        report_path = generate_html_report(stats)
        console.print(f"[bold cyan]Report saved:[/bold cyan] {report_path}")
        try:
            webbrowser.open(f"file:///{report_path.replace(os.sep, '/')}")
        except Exception:
            pass
    finally:
        # Close in order and swallow close-time errors so teardown does not hide the original failure cause.
        if context is not None:
            try:
                await context.close()
            except Exception as exc:
                log.debug(f"Context close warning: {exc}")
        try:
            await browser.close()
        except Exception as exc:
            log.debug(f"Browser close warning: {exc}")
        try:
            await playwright.stop()
        except Exception as exc:
            log.debug(f"Playwright stop warning: {exc}")


def run() -> None:
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[bold #f59e0b]Session terminated by user.[/bold #f59e0b]")
    except Exception as exc:
        err_type = type(exc).__name__
        err_message = str(exc).strip() or "Unknown runtime error"
        console.print(
            Panel.fit(
                f"[bold red]Application Stopped[/bold red]\n"
                f"{err_type}: {err_message}\n"
                "Check credentials/network and retry.",
                border_style="red",
            )
        )
        log.error(f"Fatal runtime error ({err_type}): {err_message}")
        raise SystemExit(1)
