"""Attach real, captioned screenshots and a measured update to the report draft."""

from pathlib import Path

import fitz


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs/Submission_Report_Draft.pdf"
OUT = ROOT / "docs/Submission_Report_With_Evidence.pdf"
IMAGES = ROOT / "docs/screenshots"

CAPTIONS = [
    (
        "01-kubernetes-ui.png",
        "Kubernetes ingress sign-in page; this is the unauthenticated starting screen.",
    ),
    (
        "02-jenkins-login.png",
        "Jenkins first-time unlock screen captured before the local bootstrap; it is historical setup evidence.",
    ),
    (
        "03-agentops-dashboard.png",
        "Live AgenticOps dashboard with observed metrics and drift fields.",
    ),
    (
        "04-pods-status.png",
        "Diagnostic pod listing with a stale pod; this image does not prove all pods were healthy.",
    ),
    ("05-merged-pr.png", "PR #27 merged into dev with 16 commits shown on GitHub."),
    ("06-pr-checks.png", "Green GitHub Actions checks on PR #27."),
    (
        "07-workloads-ready.png",
        "Command-output capture of 14 Deployments and three StatefulSets Ready at the recorded time.",
    ),
    (
        "08-networkpolicy.png",
        "Live NetworkPolicy verifier: ordinary pod blocked, M5-labelled pod allowed.",
    ),
    (
        "09-ui-overview.png",
        "Authenticated Overview page from the deployed UI with a disposable account.",
    ),
    ("10-ui-profile.png", "Profile page showing saved skills and feasibility inputs."),
    (
        "11-ui-discover.png",
        "Discover page before search, including the model-call budget control.",
    ),
    (
        "12-ui-discover-results.png",
        "Discover search for study returned six linked snapshot records, not validated generated ideas.",
    ),
    ("13-ui-validate.png", "Validate input page before submitting an idea."),
    (
        "14-ui-history.png",
        "History page with two saved records and no scored verdict for those records.",
    ),
    (
        "15-ui-compare.png",
        "Compare page for two saved records; empty scores reflect the absence of a validation run.",
    ),
    (
        "19-jenkins-dev-job.png",
        "Live Jenkins dev job page after Build #17; its build history is visible.",
    ),
    (
        "20-jenkins-job-success.png",
        "Live Jenkins job page after Build #6 passed; earlier failing runs are also visible.",
    ),
    (
        "21-jenkins-build6-success.png",
        "Authenticated Jenkins Build #6 page showing the successful PR-branch revision.",
    ),
    (
        "22-jenkins-build6-console.png",
        "Live console ending with gateway Smoke passed, delivery-state created and Finished: SUCCESS.",
    ),
    (
        "23-jenkins-build5-failure.png",
        "Authenticated Jenkins Build #5 page with a red failure for PR revision 038e337.",
    ),
    (
        "24-jenkins-build5-rollback.png",
        "Build #5 console showing rollback of all 14 application Deployments and Finished: FAILURE.",
    ),
    (
        "25-jenkins-build8-success.png",
        "Jenkins Build #8 succeeded on a merged dev revision.",
    ),
    (
        "26-jenkins-build8-console.png",
        "Build #8 console records the successful gateway smoke and release marker.",
    ),
    (
        "27-jenkins-build10-success.png",
        "Jenkins Build #10 succeeded on merged dev revision 678e710.",
    ),
    (
        "28-jenkins-build10-console.png",
        "Build #10 console records the completed delivery stages and successful smoke check.",
    ),
    (
        "29-jenkins-build12-success.png",
        "Jenkins Build #12 succeeded on merged dev revision 6ab3dfe.",
    ),
    (
        "30-jenkins-build12-console.png",
        "Build #12 console records gateway and Phase 2 smoke success, release marker 6ab3dfe, and Finished: SUCCESS. The nightly evaluation stage was skipped.",
    ),
    (
        "31-jenkins-build13-success.png",
        "Jenkins Build #13 succeeded on merged dev revision 86dd4f8.",
    ),
    (
        "32-jenkins-build13-console.png",
        "Build #13 console records gateway and Phase 2 smoke success, release marker 86dd4f8, and Finished: SUCCESS. Nightly evaluation was skipped by its condition.",
    ),
    (
        "33-jenkins-build15-success.png",
        "Jenkins Build #15 succeeded on merged PR #33 and dev revision 8f990bc.",
    ),
    (
        "34-jenkins-build15-console.png",
        "Build #15 console records gateway and Phase 2 smoke success, release marker 8f990bc, and Finished: SUCCESS. Nightly evaluation was skipped by its condition.",
    ),
    (
        "16-jenkins-build-success.png",
        "Jenkins Build #16 succeeded on merged dev revision cbcffba, including PR #34.",
    ),
    (
        "16-jenkins-build-console.png",
        "Build #16 console shows gateway and Phase 2 smoke passed, release marker cbcffba, and Finished: SUCCESS.",
    ),
    (
        "17-jenkins-build-success.png",
        "Jenkins Build #17 succeeded on merged dev revision 6766ae7, including PR #35.",
    ),
    (
        "17-jenkins-build-console.png",
        "Build #17 console shows gateway and Phase 2 smoke passed, release marker 6766ae7, and Finished: SUCCESS.",
    ),
    (
        "35-ui-login-refresh.png",
        "6 December local UI login screen captured against the running gateway.",
    ),
    (
        "36-ui-overview-refresh.png",
        "6 December authenticated local Overview screen with the redesigned layout.",
    ),
    (
        "37-ui-profile-refresh.png",
        "6 December local Profile screen with editable student constraints.",
    ),
    (
        "38-ui-discover-refresh.png",
        "6 December local Discover screen before a snapshot search.",
    ),
    (
        "39-ui-search-refresh.png",
        "6 December local Discover search results; these are linked snapshot records, not validated generated ideas.",
    ),
    (
        "40-ui-validate-refresh.png",
        "6 December local Validate input screen; this image does not claim a completed verdict.",
    ),
    (
        "41-ui-discover-mobile-refresh.png",
        "6 December Discover page at 375 pixels in the light theme.",
    ),
    (
        "42-ui-discover-mobile-dark-refresh.png",
        "6 December Discover page at 375 pixels in the dark theme.",
    ),
]


def write_line(page, text, y, size=10, color=(0.12, 0.18, 0.16)):
    page.insert_text((42, y), text, fontsize=size, fontname="helv", color=color)


def build():
    if not BASE.is_file():
        raise FileNotFoundError(BASE)
    missing = [name for name, _ in CAPTIONS if not (IMAGES / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing actual screenshot files: {missing}")

    report = fitz.open(BASE)
    if len(report) > 10:
        raise ValueError(
            f"Core report has {len(report)} pages; the brief allows at most 10"
        )
    page = report.new_page(width=595, height=842)
    write_line(page, "Submission run update - 6 December 2026", 52, 17)
    updates = [
        "Docker Desktop was running. The existing k3d server recovered to 14/14",
        "Ready application Deployments and 3/3 Ready data StatefulSets.",
        "The UI service served HTML and reached gateway /ready with HTTP 200.",
        "",
        "Windows reserved host API port 58064, so the k3d load balancer could",
        "not start. Host ingress and a new Jenkins delivery were not verified.",
        "Jenkins served its login page; older delivery screenshots are historical.",
        "",
        "The scoped Python suite passed 301 tests with five skips; the absent",
        "human-reviewed retrieval baseline gate was excluded. The redesigned",
        "UI passed 24 tests, lint, TypeScript and a production build.",
        "",
        "Thirty new local UI screenshots cover light and dark themes. The",
        "responsive audit checked six screens at four widths with no measured",
        "horizontal overflow or text smaller than 12 pixels.",
        "",
        "The Compose snapshot has zero qualifying cited gaps across eight",
        "niches. A generation request returned 422, not a ranked idea list.",
        "The Kubernetes snapshot previously had two cited gaps from the same",
        "two issue cards; ranking and validation remain unproven.",
        "",
        "The Phase 12 reserved-ID list is empty; reviewed labels and a trained",
        "GGUF are absent. Fine-tuning and a three-model comparison were not run.",
        "The contribution signatures and nightly reviewed evaluation are open.",
        "",
        "This is an AI-assisted evidence draft. Both students must review its",
        "wording, fill actual human results, contribution signatures and submit.",
    ]
    y = 85
    for line in updates:
        if line:
            write_line(page, line, y, 10)
        y += 17
    write_line(
        page,
        "Evidence appendix: screenshots are separate from the core report page limit.",
        765,
        9,
    )
    write_line(
        page,
        "This AI-assisted draft requires the two students to verify, edit and sign it.",
        784,
        9,
    )

    for number, (filename, caption) in enumerate(CAPTIONS, start=1):
        image_path = IMAGES / filename
        shot = fitz.Pixmap(str(image_path))
        appendix = report.new_page(width=595, height=842)
        write_line(appendix, f"Evidence {number:02d}: {filename}", 42, 15)
        caption_rect = fitz.Rect(42, 53, 553, 90)
        appendix.insert_textbox(caption_rect, caption, fontsize=9.5, lineheight=1.2)
        available = fitz.Rect(30, 100, 565, 805)
        ratio = min(available.width / shot.width, available.height / shot.height)
        width, height = shot.width * ratio, shot.height * ratio
        image_rect = fitz.Rect(
            (595 - width) / 2,
            available.y0 + (available.height - height) / 2,
            (595 + width) / 2,
            available.y0 + (available.height + height) / 2,
        )
        appendix.insert_image(
            image_rect, filename=str(image_path), keep_proportion=True
        )
        write_line(
            appendix,
            "Captured from actual local services or GitHub; see captions.md for context.",
            820,
            8,
        )

    report.set_metadata(
        {
            "title": "Go / No-Go submission report and evidence draft",
            "author": "Project team - AI-assisted draft",
        }
    )
    report.save(OUT, garbage=4, deflate=True)
    report.close()
    check = fitz.open(OUT)
    print(
        f"{OUT}: {len(check)} pages ({len(check) - len(CAPTIONS)} core pages, {len(CAPTIONS)} screenshots)"
    )
    check.close()


if __name__ == "__main__":
    build()
