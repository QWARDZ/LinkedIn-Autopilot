import re

from src.config import (
    ABOUT_ME,
    ADDITIONAL_DATA,
    AVAILABLE_TO_START,
    CERTIFICATIONS,
    CLEARANCE_STATUS,
    DESIRED_ROLES,
    DISABILITY_STATUS,
    EDUCATION,
    ETHNICITY,
    FIRST_NAME,
    GENDER,
    INDUSTRY_EXPERIENCE_YEARS,
    KNOWN_TECHNOLOGIES,
    LAST_NAME,
    LINKEDIN_URL,
    MY_CURRENT_CITY,
    MY_CURRENT_COUNTRY,
    MY_CURRENT_CTC,
    MY_CURRENT_STATE,
    MY_EXPECTED_CTC,
    MY_FULL_LOCATION,
    MY_GENERAL_EXPERIENCE,
    MY_KNOWN_TECH_EXPERIENCE,
    MY_NOTICE_PERIOD,
    MY_UNKNOWN_TECH_EXPERIENCE,
    PORTFOLIO_URL,
    PREFERRED_WORK_MODEL,
    PREVIOUS_ROLES_DETAILED,
    PROJECTS,
    REQUIRES_VISA,
    SOFT_SKILLS,
    TECHNICAL_SKILLS_YEARS,
    TECHNICAL_SKILLS_YEARS_MAP,
    VETERAN_STATUS,
    WILLING_TO_COMMUTE,
    WILLING_TO_RELOCATE,
    WILLING_TO_WORK_ONSITE,
)
from src.logging_setup import console, log


class AnsweringMixin:
    def _extract_first_int(self, value: str | None) -> int | None:
        if value is None:
            return None
        match = re.search(r"-?\d+", str(value).replace(",", ""))
        if not match:
            return None
        return int(match.group(0))

    def _to_non_negative_int_str(self, value: str | int | float | None, default: int = 0) -> str:
        parsed = self._extract_first_int(str(value) if value is not None else None)
        if parsed is None:
            parsed = default
        return str(max(parsed, 0))

    def _is_numeric_question(self, question_text: str, field_type: str = "text") -> bool:
        q = question_text.lower()
        if field_type == "number":
            return True
        numeric_keywords = [
            "how many",
            "years",
            "experience",
            "ctc",
            "salary",
            "compensation",
            "notice",
            "package",
            "pay",
            "month",
            "months",
        ]
        return any(keyword in q for keyword in numeric_keywords)

    def _extract_min_required_years(self, question_text: str) -> int | None:
        q = question_text.lower()
        patterns = [
            r"less\s+th(?:a|e)n\s*(\d+)\s*years?",
            r"at\s+least\s*(\d+)\s*years?",
            r"minimum\s*(?:of\s*)?(\d+)\s*years?",
            r"(?:>=|greater than or equal to)\s*(\d+)\s*years?",
        ]
        for pattern in patterns:
            match = re.search(pattern, q)
            if match:
                return int(match.group(1))
        return None

    def _is_technology_specific_question(self, question_text: str) -> bool:
        q = question_text.lower()

        for skill in TECHNICAL_SKILLS_YEARS_MAP.keys():
            skill_text = str(skill).strip().lower()
            if skill_text and re.search(rf"(?<!\w){re.escape(skill_text)}(?!\w)", q):
                return True

        for tech in KNOWN_TECHNOLOGIES:
            tech_text = str(tech).strip().lower()
            if tech_text and re.search(rf"(?<!\w){re.escape(tech_text)}(?!\w)", q):
                return True

        return False

    def _mark_skip_due_to_requirement(self, question_text: str, candidate_exp: int, min_required: int) -> None:
        self._skip_current_job = True
        self._skip_reason = (
            f"Experience requirement not met ({candidate_exp} < {min_required} years). "
            f"Question: {question_text[:90]}"
        )
        log.warning(self._skip_reason)

    def _deterministic_numeric_answer(self, question_text: str) -> str:
        q = question_text.lower()
        general_exp = max(self._extract_first_int(str(MY_GENERAL_EXPERIENCE)) or 0, 0)
        current_ctc = max(self._extract_first_int(str(MY_CURRENT_CTC)) or 0, 0)
        expected_ctc_raw = self._extract_first_int(str(MY_EXPECTED_CTC))
        expected_ctc = max(expected_ctc_raw if expected_ctc_raw is not None else current_ctc, 0)
        notice_period = max(self._extract_first_int(str(MY_NOTICE_PERIOD)) or 0, 0)

        if any(word in q for word in ["experience", "years", "how many"]):
            min_required = self._extract_min_required_years(question_text)
            tech_exp = self._extract_first_int(self._get_tech_experience(question_text))
            is_tech_specific = self._is_technology_specific_question(question_text)

            if is_tech_specific:
                candidate_exp = max(tech_exp if tech_exp is not None else 0, 0)
            else:
                candidate_exp = general_exp

            if min_required is not None and candidate_exp < min_required:
                self._mark_skip_due_to_requirement(question_text, candidate_exp, min_required)
            return str(candidate_exp)

        if any(word in q for word in ["salary", "ctc", "compensation", "package", "pay"]):
            if any(word in q for word in ["expected", "expect", "desired", "target"]):
                return str(expected_ctc if expected_ctc > 0 else max(current_ctc, 1))
            if any(word in q for word in ["current", "present", "existing"]):
                return str(current_ctc)
            return str(expected_ctc if expected_ctc > 0 else current_ctc)

        if any(word in q for word in ["notice", "joining", "start date"]):
            return str(notice_period)

        return str(general_exp)

    def _get_tech_experience(self, question_text: str) -> str:
        q = question_text.lower()

        for skill, years in TECHNICAL_SKILLS_YEARS_MAP.items():
            skill_text = str(skill).strip().lower()
            if not skill_text:
                continue
            if re.search(rf"(?<!\w){re.escape(skill_text)}(?!\w)", q):
                years_str = self._to_non_negative_int_str(
                    years,
                    default=self._extract_first_int(str(MY_KNOWN_TECH_EXPERIENCE)) or 0,
                )
                log.info(f"Matched technology '{skill}' with {years_str} year(s)")
                return years_str

        for tech in KNOWN_TECHNOLOGIES:
            tech_text = str(tech).strip().lower()
            if not tech_text:
                continue
            if re.search(rf"(?<!\w){re.escape(tech_text)}(?!\w)", q):
                known_years = self._to_non_negative_int_str(
                    MY_KNOWN_TECH_EXPERIENCE,
                    default=self._extract_first_int(str(MY_GENERAL_EXPERIENCE)) or 0,
                )
                log.info(f"Matched known technology '{tech}' -> {known_years} year(s)")
                return known_years

        unknown_years = self._to_non_negative_int_str(MY_UNKNOWN_TECH_EXPERIENCE, default=0)
        log.info(f"No direct technology match found. Using fallback {unknown_years} year(s)")
        return unknown_years

    def _get_smart_answer(self, question_text: str, field_type: str = "text", error_message: str | None = None) -> str:
        q = question_text.lower()
        # Keep a concise trace here because this method decides both AI and deterministic fallback answers.
        if error_message:
            log.info(f"Retrying AI answer for '{q}' after validation error: '{error_message}'")
        else:
            log.info(f"Question: '{q}'")

        prompt = f"""
        Prompt Info:
        You are an expert ATS autofill assistant.

        Candidate Context:
        Name: {FIRST_NAME} {LAST_NAME}
        Professional Summary: {ABOUT_ME}
        Location: {MY_FULL_LOCATION}
        General Experience: {MY_GENERAL_EXPERIENCE} years
        Tech Experience: {MY_KNOWN_TECH_EXPERIENCE} years (for specific technologies)
        Detailed Technical Skills Years: {TECHNICAL_SKILLS_YEARS}
        Detailed Industry Experience Years: {INDUSTRY_EXPERIENCE_YEARS}
        Expected CTC: {MY_EXPECTED_CTC}
        Notice Period: {MY_NOTICE_PERIOD}

        Hard Skills: {KNOWN_TECHNOLOGIES}
        Soft Skills: {SOFT_SKILLS}

        Education: {EDUCATION}
        Certifications: {CERTIFICATIONS}

        Links - Portfolio: {PORTFOLIO_URL}, LinkedIn: {LINKEDIN_URL}
        Require Visa Sponsorship: {REQUIRES_VISA}
        Willing to Relocate: {WILLING_TO_RELOCATE}
        Willing to Commute: {WILLING_TO_COMMUTE}
        Willing to Work Onsite: {WILLING_TO_WORK_ONSITE}

        Demographics & Compliance:
        Gender: {GENDER}
        Ethnicity/Race: {ETHNICITY}
        Veteran Status: {VETERAN_STATUS}
        Disability Status: {DISABILITY_STATUS}
        Security Clearance: {CLEARANCE_STATUS}

        Job Preferences:
        Availability to Start: {AVAILABLE_TO_START}
        Preferred Work Model: {PREFERRED_WORK_MODEL} (Remote/Hybrid/Onsite)
        Desired Roles: {DESIRED_ROLES}

        Work & Projects:
        Detailed Work Experience: {PREVIOUS_ROLES_DETAILED}
        Personal Projects: {PROJECTS}

        Additional Details (Languages/Volunteer/Awards): {ADDITIONAL_DATA}

        Question asked on form: "{question_text}"
        Form field type: "{field_type}"
        """

        if error_message:
            prompt += f'\n        WARNING: Your previous answer was rejected by the form with this error message: "{error_message}"\n        Please provide a new corrected answer that strictly satisfies this error constraint.'

        prompt += """
        Rules & Guidelines for answering:
        1. Constraints: You MUST output ONLY the exact string to type into the box or select from the dropdown. Do not wrap your answer in quotes. Do not include any explanations, greetings, or markdown formatting.
        2. Years of Experience (Strict): If asked for "how many years of work experience do you have with [technology]?", return an EXACT WHOLE INTEGER ONLY (e.g., 0, 1, 2). Never return decimals (e.g., 0.6) or strings (e.g., "1 year"). If the specific technology is not listed in Tech Experience or Detailed Technical Skills Years, output "0".
        3. Yes/No Questions: If the field type is text or select and asks a Yes/No question (e.g., "Do you have clearance?", "Are you willing to relocate?"), strictly return "Yes" or "No" capitalized appropriately based on the candidate context.
        4. Salary/CTC: If asked about Expected salary or CTC, output ONLY the numeric value without currency symbols unless explicitly requested.
        5. Visas/Clearance: Base your answers precisely on the Demographics & Compliance section. If asked "Do you require sponsorship?", answer "No" if the data says No.
        6. Location & Commute: If asked about living in a specific city/state or willingness to commute/work on-site 3+ days, reply based on Job Preferences (Willing to Commute/Onsite = Yes) or Location data.
        7. Dropdowns: If the field_type is "select", your answer must correspond to a highly likely option text (like "Yes", "No", "Bachelor's Degree", etc.).
        """

        try:
            from google import genai
            from google.genai import types
            import os

            client = genai.Client(api_key=os.getenv("AI_API_KEY") or os.getenv("GEMINI_API_KEY"))

            sys_instruct = "You are an elite, highly professional Applicant Tracking System (ATS) autofill assistant. Your sole purpose is to analyze a candidate's background and output strictly formatted, short, perfect answers for job application form fields. You are known for precise numerical answers and flawless adherence to constraints."

            response = client.models.generate_content(
                model="gemini-3-flash-preview",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=sys_instruct,
                    temperature=0.0,
                ),
            )

            if response and response.text:
                answer = response.text.strip()
            else:
                raise ValueError("Empty response received from AI")

            if answer.startswith('"') and answer.endswith('"'):
                answer = answer[1:-1]

            if self._is_numeric_question(question_text, field_type):
                parsed = self._extract_first_int(answer)
                answer = str(max(parsed, 0)) if parsed is not None else self._deterministic_numeric_answer(question_text)

            console.print(f"  [bold green]AI Answer:[/bold green] [white]{answer}[/white]")
            return answer
        except Exception as exc:
            if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                console.print("  [bold yellow]AI quota reached. Silently using fallback rules...[/bold yellow]")
            else:
                console.print(f"  [bold red]Warning: AI failed ({exc}), using fallback rules...[/bold red]")

        # Fallback path must remain deterministic so repeated retries do not oscillate answers.
        if self._is_numeric_question(question_text, field_type):
            return self._deterministic_numeric_answer(question_text)

        if any(
            word in q
            for word in [
                "city",
                "location",
                "where do you live",
                "current location",
                "currently reside",
                "based in",
                "located in",
                "hometown",
                "which city",
                "your location",
                "residing",
                "domicile",
            ]
        ):
            if any(word in q for word in ["city", "which city", "current city"]):
                return MY_CURRENT_CITY
            if any(word in q for word in ["state", "province"]):
                return MY_CURRENT_STATE
            return MY_FULL_LOCATION

        if any(
            word in q
            for word in [
                "country",
                "which country",
                "current country",
                "nationality",
                "citizen",
                "citizenship",
                "passport",
                "from which country",
            ]
        ):
            return MY_CURRENT_COUNTRY

        if any(
            word in q
            for word in [
                "referred",
                "referral",
                "reference",
                "recommended",
                "suggest",
                "how did you hear",
                "source",
                "came to know",
            ]
        ):
            return "No" if field_type in ["radio", "select"] else "Online"

        if any(
            word in q
            for word in [
                "experience",
                "years",
                "work experience",
                "total experience",
                "years of experience",
                "how many years",
                "experience do you have",
                "years have you worked",
                "years working",
                "programming experience",
                "development experience",
                "software experience",
                "coding experience",
            ]
        ):
            tech_experience = self._get_tech_experience(question_text)
            if tech_experience != MY_UNKNOWN_TECH_EXPERIENCE:
                return tech_experience
            if any(word in q for word in ["total", "overall", "general", "programming", "development", "software"]):
                return str(MY_GENERAL_EXPERIENCE)
            return tech_experience

        if any(
            word in q
            for word in [
                "salary",
                "ctc",
                "current ctc",
                "expected ctc",
                "compensation",
                "package",
                "current salary",
                "expected salary",
                "pay",
                "wage",
                "expectations",
                "expectation",
            ]
        ):
            if any(word in q for word in ["current", "present", "existing"]):
                return str(MY_CURRENT_CTC)
            if any(word in q for word in ["expected", "expect", "desired", "target"]):
                return str(MY_EXPECTED_CTC)
            return str(MY_CURRENT_CTC)

        if any(
            word in q
            for word in [
                "notice",
                "notice period",
                "joining",
                "available",
                "availability",
                "when can you join",
                "start date",
                "how soon",
            ]
        ):
            return str(MY_NOTICE_PERIOD)

        if any(
            word in q
            for word in [
                "authorized",
                "authorised",
                "visa",
                "permit",
                "eligibility",
                "eligible",
                "legal",
                "legally",
                "work authorization",
                "work permit",
                "right to work",
                "sponsor",
                "sponsorship",
            ]
        ):
            requires_visa = str(REQUIRES_VISA).strip().lower() in {"yes", "y", "true", "1"}
            if any(word in q for word in ["sponsor", "sponsorship", "visa"]):
                return "Yes" if requires_visa else "No"
            return "No" if requires_visa else "Yes"

        if any(
            word in q
            for word in [
                "relocate",
                "relocation",
                "willing to relocate",
                "move",
                "willing to move",
                "open to relocation",
                "comfortable relocating",
            ]
        ):
            return "Yes" if str(WILLING_TO_RELOCATE).strip().lower() in {"yes", "y", "true", "1"} else "No"

        if any(
            word in q
            for word in [
                "degree",
                "graduation",
                "education",
                "university",
                "college",
                "graduate",
                "bachelor",
                "master",
                "qualification",
                "educational background",
            ]
        ):
            if field_type in ["radio", "select"]:
                return "Bachelor's Degree"
            return "Bachelor's Degree in Computer Science"

        if any(
            word in q
            for word in [
                "certification",
                "certified",
                "certificate",
                "skills",
                "skill",
                "proficient",
                "familiar",
                "knowledge",
            ]
        ):
            return "Yes"

        if any(word in q for word in ["available", "availability", "free", "can you", "able to", "willing", "ready", "open to", "interested"]):
            return "Yes"

        if any(word in q for word in ["travel", "travelling", "business travel", "willing to travel", "comfortable with travel"]):
            return "Yes"

        if any(word in q for word in ["remote", "work from home", "wfh", "telecommute", "virtual"]):
            return "Yes"

        if any(
            word in q
            for word in [
                "cover letter",
                "additional",
                "why",
                "motivation",
                "tell us",
                "describe",
                "explain",
                "reason",
                "additional information",
            ]
        ):
            return "I am a recent Computer Science graduate with 1 year of hands-on project experience, eager to contribute to your team and grow my career."

        if field_type == "text":
            if any(word in q for word in ["how many", "number", "count"]):
                return self._get_tech_experience(question_text)
            return "Yes"
        return "Yes"
