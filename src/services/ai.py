from src.config import (
    ABOUT_ME,
    DESIRED_ROLES,
    FIRST_NAME,
    KNOWN_TECHNOLOGIES,
    LAST_NAME,
    MY_FULL_LOCATION,
    MY_GENERAL_EXPERIENCE,
    PORTFOLIO_URL,
    PREVIOUS_ROLES_DETAILED,
)
from src.logging_setup import log


def generate_search_keywords(api_key: str) -> str | None:
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        prompt = f"""
        Analyze this candidate profile:
        Desired Roles: {DESIRED_ROLES}
        Top Skills: {KNOWN_TECHNOLOGIES}
        Experience Level: {MY_GENERAL_EXPERIENCE} years
        Past Roles: {PREVIOUS_ROLES_DETAILED}

        Synthesize this into a single, highly effective job search string (maximum 3-5 words) to use in a LinkedIn job search.
        (For example: \"React Frontend Engineer\" or \"Junior Python Developer\" or \"Full Stack Developer\").
        Return ONLY the exact search string, nothing else. No quotes, no markdown, no explanations.
        """
        response = client.models.generate_content(
            model="gemini-3-flash-preview",
            contents=prompt,
        )
        if response and response.text:
            return str(response.text).strip().replace('"', "")
    except Exception as exc:
        log.warning(f"AI keyword generation failed: {exc}")
    return None


def pre_screen_job_fit(api_key: str, job_description: str) -> bool | None:
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        prompt = f"""
        Evaluate if this candidate is a good match for the job.
        Candidate: {MY_GENERAL_EXPERIENCE} yrs exp, Skills: {KNOWN_TECHNOLOGIES}, Roles: {DESIRED_ROLES}
        Job Description: {job_description[:3000]}
        Answer ONLY YES or NO. If the job requires 5+ years and candidate has {MY_GENERAL_EXPERIENCE}, answer NO.
        """
        response = client.models.generate_content(model="gemini-3-flash-preview", contents=prompt)
        decision = str(response.text).strip().upper() if response and response.text else ""
        if "NO" in decision:
            return False
        if "YES" in decision:
            return True
    except Exception as exc:
        log.warning(f"Prescreen skipped: {exc}")
    return None


async def generate_cover_letter(
    api_key: str,
    job_title: str,
    company_name: str,
    job_description: str,
) -> str:
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        skills_str = ", ".join(KNOWN_TECHNOLOGIES[:8]) if isinstance(KNOWN_TECHNOLOGIES, list) else str(KNOWN_TECHNOLOGIES)
        prompt = f"""Write a compelling, professional cover letter for this job application.

Job Title: {job_title}
Company: {company_name}
Job Description (excerpt):
{job_description[:2500]}

Candidate Profile:
Name: {FIRST_NAME} {LAST_NAME}
Summary: {ABOUT_ME}
Key Skills: {skills_str}
Experience: {MY_GENERAL_EXPERIENCE} years
Location: {MY_FULL_LOCATION}
Portfolio: {PORTFOLIO_URL}

Write a 3-paragraph cover letter that:
1. Opening: Genuine enthusiasm for this specific role and company, references something concrete from the job description.
2. Middle: Connects the candidate's most relevant skills/experience to the role's top requirements. Use specific numbers or achievements where possible.
3. Closing: Expresses eagerness to discuss further, brief professional sign-off.

Tone: Professional, confident, human - NOT generic corporate filler.
Length: 200-250 words maximum.
Output ONLY the cover letter body. No subject line, no date, no address headers."""
        response = client.models.generate_content(
            model="gemini-3-flash-preview",
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction="You are an expert career coach who writes compelling, personalised cover letters that get interviews. Never write generic filler.",
                temperature=0.75,
            ),
        )
        if response and response.text:
            return response.text.strip()
    except Exception as exc:
        log.warning(f"Cover letter generation failed: {exc}")
    return ""
