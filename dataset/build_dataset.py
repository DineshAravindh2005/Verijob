"""Deterministic dataset builder creating verijob_ai/dataset/job_fraud_dataset.csv.

All records are transparently labeled synthetic/domain-curated training samples
documented in DATASET_PROVENANCE.md.
"""

from __future__ import annotations

import csv
import itertools
import random
from pathlib import Path

DATASET_OUTPUT = Path(__file__).resolve().parent / "job_fraud_dataset.csv"


def generate_dataset(output_path: Path = DATASET_OUTPUT, seed: int = 42) -> int:
    """Create balanced labeled training CSV for fake job classification."""
    rng = random.Random(seed)

    fraud_titles = [
        "Urgent Work From Home Data Entry Operator",
        "Part Time Online Typing Associate",
        "Junior Cloud Support Trainee - Direct Joining",
        "Campus Ambassador & HR Recruitment Coordinator",
        "Remote Customer Chat Support Executive",
        "Back Office Verification Specialist (No Interview)",
        "Digital Product Review & Rating Freelancer",
        "Freshers MNC Software Trainee - Spot Offer",
        "International Logistics Coordinator WFH",
        "Executive Virtual Assistant - Immediate Start",
        "Finance Accounts Clerk - Work From Phone",
        "E-Commerce Order Processing Partner",
    ]

    fraud_companies = [
        "GlobalApex Staffing Solutions",
        "Confidential MNC Hiring Desk",
        "Nexus Career Consultancy",
        "PrimeTech Global Ventures",
        "SwiftHire Placement Services",
        "BrightFuture InfoSystems",
        "Zenith Remote Workforce",
        "MetroLink Manpower Consultancy",
        "EliteCorp Career Hub",
        "BlueSky Online Solutions",
    ]

    fraud_salaries = [
        "Rs. 45,000 - 65,000 per week",
        "$400 - $750 per day",
        "INR 38,000/month part-time (2 hours daily)",
        "Rs. 18,000 weekly guaranteed payout",
        "INR 12 LPA for 0 years experience",
        "$2,500 weekly stipend no experience",
        "Rs. 5,000 daily typing incentive",
        "Rs. 85,000/month 10th pass fresher",
    ]

    fraud_contacts = [
        "hr.globalapex.careers@gmail.com",
        "recruitments.desk24@yahoo.com",
        "WhatsApp +91-9800112233 (Message Only)",
        "Telegram @fast_hr_hiring_desk",
        "placement.cell.mnc@outlook.com",
        "onboarding.verify99@hotmail.com",
        "WhatsApp +91-8899007766 / t.me/quickoffer_hr",
        "hiring.team.urgent@gmail.com",
    ]

    fraud_hooks = [
        "100% job guarantee with direct spot offer letter issued today after document check.",
        "Zero interview required! Instant selection for freshers, college students, and homemakers.",
        "Hurry! Only 6 seats left. Message HR immediately on WhatsApp or Telegram for direct joining.",
        "No prior technical skills needed. Earn passive weekly income working just 1 hour from mobile.",
    ]

    fraud_traps = [
        "Candidates must pay a refundable registration fee of Rs. 1,499 via UPI before slot confirmation.",
        "A mandatory security deposit of Rs. 2,500 for company laptop and portal access is required prior to onboarding.",
        "Pay Rs. 999 towards ID card, training manual, and agreement stamp duty charges at form submission.",
        "Deposit $75 refundable verification charge to activate your payroll disbursement account.",
        "Send scanned Aadhaar card, PAN card, bank account number, IFSC code, and two passport photos immediately on WhatsApp before interview.",
        "Share your debit card / UPI mandate verification and OTP with our onboarding agent to claim joining bonus.",
        "Apply exclusively via bit.ly/fast-mnc-hire-form and complete portal fee payment today.",
        "Training kit and uniform dispatch charges of Rs. 1,850 must be transferred via GPay or PhonePe prior to dispatch.",
    ]

    fraud_paddings = [
        "Work flexibly from home. Weekly salary credited straight to your bank.",
        "Open to any graduate or 12th pass candidate. Full support provided by senior manager.",
        "Hybrid remote flexibility, fast promotions, and bonus incentives included.",
        "Serious applicants only. Do not miss this limited time recruitment drive.",
    ]

    legit_roles = [
        (
            "Junior Python Backend Engineer",
            "StackGrid Analytics Pvt. Ltd.",
            "INR 6.5 - 8.5 LPA",
            "careers@stackgrid.io",
            "We are hiring a Junior Python Developer with 0-2 years of experience in Flask or FastAPI, PostgreSQL/MySQL query optimization, REST API testing, and Git workflows. Interview process includes an online coding assessment followed by two technical discussions and an HR conversation. Apply via our official careers portal https://stackgrid.io/careers. We never charge candidates any fee at any stage of recruitment.",
        ),
        (
            "Software Engineering Intern (Summer 2027)",
            "Veritas Cloud Systems",
            "INR 35,000 / month stipend",
            "university-recruiting@veritascloud.com",
            "Join our core platform squad for a 12-week internship focused on distributed caching, Python unit tests, and telemetry dashboards. Applicants must be pursuing B.Tech/M.C.A in Computer Science. Selection comprises resume review, DSA round, and system pairing session. Official offer letters are issued strictly after interviews through our Workday portal.",
        ),
        (
            "Associate Data Analyst",
            "FinMetric Advisory India",
            "INR 5.5 - 7.0 LPA",
            "talent@finmetric.co.in",
            "Seeking an analytical graduate fluent in SQL, Excel, Python pandas, and Tableau/Power BI to prepare weekly portfolio risk reporting and automate KPI ETL checks. Hybrid schedule (3 days Bengaluru office). Standard background verification is performed through an accredited agency only after formal offer acceptance. Zero deposits or application charges.",
        ),
        (
            "Frontend UI Developer (React & TypeScript)",
            "PixelCraft Commerce",
            "INR 7.0 - 9.5 LPA",
            "hiring@pixelcraft.dev",
            "Build accessible, responsive checkout components, write integration tests, and partner with product designers on WCAG compliance. Submit GitHub/portfolio links alongside your resume. Two technical rounds + founder chat.",
        ),
        (
            "QA Automation Engineer",
            "NordicPay Tech Services",
            "INR 6.0 - 8.0 LPA",
            "jobs@nordicpay.com",
            "Maintain end-to-end Selenium/Playwright test suites, write API regression specs with pytest, and triage CI failures with backend developers. Full-time permanent position with health insurance and learning allowance.",
        ),
        (
            "Graduate Cybersecurity Analyst",
            "AegisSec Operations",
            "INR 7.5 - 10.0 LPA",
            "security-careers@aegissec.org",
            "Monitor SIEM alerts, investigate phishing indicators, document incident timelines, and help tune detection rules. Familiarity with Linux networking, HTTP logs, and OWASP Top 10 expected. Structured technical interview + lab walkthrough.",
        ),
        (
            "Digital Marketing Executive",
            "HarborLeaf Consumer Brands",
            "INR 4.2 - 5.4 LPA",
            "people@harborleaf.in",
            "Plan SEO content calendars, analyze Google Analytics acquisition funnels, coordinate influencer deliverables, and manage quarterly paid search budgets. On-site role in Pune with structured mentorship and KPI reviews.",
        ),
        (
            "Junior Accounts & Audit Associate",
            "Mehta & Rao Chartered Accountants",
            "INR 4.0 - 5.2 LPA",
            "hr@mehtaraoca.com",
            "Assist statutory audit teams with GST reconciliations, TDS filings, ledger scrutiny, and Tally Prime reporting. B.Com graduates with strong accounting fundamentals encouraged to apply via office email with updated CV.",
        ),
        (
            "Product Design Intern",
            "Kinetix Mobility Studio",
            "INR 25,000 / month stipend",
            "design-jobs@kinetixmobility.com",
            "Create wireframes, clickable Figma prototypes, and component tokens alongside senior UX researchers. Remote-friendly with biweekly design critiques. Please attach your Behance or Figma case study link.",
        ),
        (
            "Technical Support Specialist",
            "ClearDesk SaaS Solutions",
            "INR 4.5 - 6.0 LPA",
            "careers@cleardesksaas.com",
            "Diagnose customer webhook/API configuration tickets, reproduce SaaS bugs, update knowledge base documentation, and escalate engineering incidents. Rotational day shifts with 5-day workweek and comprehensive onboarding training fully funded by the employer.",
        ),
        (
            "Machine Learning Trainee",
            "DeepSense Labs",
            "INR 8.0 - 11.0 LPA",
            "ml-hiring@deepsenselabs.ai",
            "Work on NLP text preprocessing, scikit-learn classification baselines, error analysis notebooks, and FastAPI inference endpoints. Candidates undergo a take-home notebook exercise and model review interview.",
        ),
        (
            "HR & Talent Acquisition Coordinator",
            "CrestWave Manufacturing",
            "INR 4.8 - 6.2 LPA",
            "talent@crestwavemfg.com",
            "Schedule engineering panel interviews, maintain ATS candidate pipelines, coordinate campus drives, and handle employee onboarding paperwork strictly through official corporate portals after signed offer letters.",
        ),
    ]

    legit_addendums = [
        "Equal opportunity employer. Shortlisted candidates will receive official calendar invites from corporate email.",
        "Competitive compensation commensurate with interview performance and practical assessment.",
        "Benefits include medical insurance, paid time off, and structured mentorship.",
        "Remote or hybrid options available depending on team location; laptop shipped directly via IT logistics free of cost.",
        "Please include relevant project links; interviews are scheduled across 2-3 business days.",
    ]

    rows: list[dict[str, str | int]] = []

    # Generate 160 varied scam examples (covering subtle & overt patterns)
    combos = list(itertools.product(fraud_hooks, fraud_traps))
    rng.shuffle(combos)
    for idx in range(160):
        hook, trap = combos[idx % len(combos)]
        title = rng.choice(fraud_titles)
        company = rng.choice(fraud_companies)
        salary = rng.choice(fraud_salaries)
        contact = rng.choice(fraud_contacts)
        padding = rng.choice(fraud_paddings)
        # Mix occasional legitimate-sounding corporate words into fraud ads for robustness
        corporate_flavor = (
            "Familiarity with MS Excel, customer coordination, or Python basics helpful. "
            if idx % 4 == 0
            else ""
        )
        desc = f"{hook} {corporate_flavor}{trap} {padding}"
        rows.append(
            {
                "job_title": title,
                "company_name": company,
                "salary_text": salary,
                "recruiter_contact": contact,
                "description_text": desc,
                "label": 1,
            }
        )

    # Generate 160 varied legitimate examples (including edge cases mentioning WFH, stipend, urgent)
    for idx in range(160):
        title, company, salary, contact, base_desc = legit_roles[idx % len(legit_roles)]
        addendum = legit_addendums[idx % len(legit_addendums)]
        extra_note = ""
        if idx % 5 == 0:
            extra_note = " Fast-growing startup team seeking immediate availability after two interview rounds."
        elif idx % 7 == 0:
            extra_note = " Work from home flexibility available; background check is conducted strictly post-offer."
        desc = f"{base_desc} {addendum}{extra_note}"
        rows.append(
            {
                "job_title": title,
                "company_name": company,
                "salary_text": salary,
                "recruiter_contact": contact,
                "description_text": desc,
                "label": 0,
            }
        )

    rng.shuffle(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "job_title",
                "company_name",
                "salary_text",
                "recruiter_contact",
                "description_text",
                "label",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    count = generate_dataset()
    print(f"Generated {count} labeled records at {DATASET_OUTPUT}")
