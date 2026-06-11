import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
CONFIG_FILE = CONFIG_DIR / "data.json"
LEGACY_CONFIG_FILE = ROOT_DIR / "data.json"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except Exception:
        return default


def _load_user_config() -> dict[str, Any]:
    if CONFIG_FILE.exists():
        return _load_json(CONFIG_FILE, {})
    return _load_json(LEGACY_CONFIG_FILE, {})


user_config = _load_user_config()

app_settings = user_config.get("application_settings", {})
job_pref = user_config.get("job_preferences", {})
demo = user_config.get("demographics_and_compliance", {})
exp_metrics = user_config.get("experience_metrics", {})

contact = user_config.get("1_contact_information", {})
prof_summary = user_config.get("2_professional_summary", "")
skills_dict = user_config.get("3_skills", {})
work_exp = user_config.get("4_work_experience", [])
education_arr = user_config.get("5_education", [])
projects_arr = user_config.get("6_projects", [])
certs_arr = user_config.get("7_certifications", [])
additional = user_config.get("8_additional", {})

RESUME_MIMETYPE = "application/pdf"

FIRST_NAME = contact.get("first_name", "")
LAST_NAME = contact.get("last_name", "")
EMAIL = contact.get("professional_email", "")
PHONE = contact.get("phone_number", "")
MY_CURRENT_CITY = contact.get("city", "")
MY_CURRENT_STATE = contact.get("state", "")
MY_CURRENT_COUNTRY = contact.get("country", "")
MY_FULL_LOCATION = f"{MY_CURRENT_CITY}, {MY_CURRENT_COUNTRY}"

PORTFOLIO_URL = contact.get("portfolio_url", "")
LINKEDIN_URL = contact.get("linkedin_url", "")

ABOUT_ME = prof_summary
KNOWN_TECHNOLOGIES = skills_dict.get("hard_skills", [])
SOFT_SKILLS = skills_dict.get("soft_skills", [])

MY_GENERAL_EXPERIENCE = exp_metrics.get("general_experience_years", "")
MY_KNOWN_TECH_EXPERIENCE = exp_metrics.get("known_tech_experience_years", "")
MY_UNKNOWN_TECH_EXPERIENCE = exp_metrics.get("unknown_tech_experience_years", "0")
TECHNICAL_SKILLS_YEARS = json.dumps(exp_metrics.get("technical_skills_years", {}))
INDUSTRY_EXPERIENCE_YEARS = json.dumps(exp_metrics.get("industry_experience_years", {}))
TECHNICAL_SKILLS_YEARS_MAP = exp_metrics.get("technical_skills_years", {})
if not isinstance(TECHNICAL_SKILLS_YEARS_MAP, dict):
    TECHNICAL_SKILLS_YEARS_MAP = {}

MY_CURRENT_CTC = job_pref.get("current_ctc", "")
MY_EXPECTED_CTC = job_pref.get("expected_ctc", "")
MY_NOTICE_PERIOD = job_pref.get("notice_period", "")
AVAILABLE_TO_START = job_pref.get("available_to_start", "")
PREFERRED_WORK_MODEL = job_pref.get("preferred_work_model", "")
WILLING_TO_RELOCATE = job_pref.get("willing_to_relocate", "")
WILLING_TO_COMMUTE = job_pref.get("willing_to_commute", "Yes")
WILLING_TO_WORK_ONSITE = job_pref.get("willing_to_work_onsite", "Yes")
REQUIRES_VISA = job_pref.get("requires_visa_sponsorship", "")
if isinstance(job_pref.get("desired_roles", []), list):
    DESIRED_ROLES = ", ".join(job_pref.get("desired_roles", []))
else:
    DESIRED_ROLES = job_pref.get("desired_roles", "")

GENDER = demo.get("gender", "")
ETHNICITY = demo.get("ethnicity_or_race", "")
VETERAN_STATUS = demo.get("veteran_status", "")
DISABILITY_STATUS = demo.get("disability_status", "")
CLEARANCE_STATUS = demo.get("clearance_status", "")

EDUCATION = json.dumps(education_arr)
PROJECTS = json.dumps(projects_arr)
PREVIOUS_ROLES_DETAILED = json.dumps(work_exp)
CERTIFICATIONS = ", ".join(certs_arr) if isinstance(certs_arr, list) else certs_arr
ADDITIONAL_DATA = json.dumps(additional)

LINKEDIN_LOGIN_URL = "https://www.linkedin.com/login"
