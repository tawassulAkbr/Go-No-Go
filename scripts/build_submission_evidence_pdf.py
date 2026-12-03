"""Attach real, captioned screenshots and a measured update to the report draft."""

from pathlib import Path

import fitz


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs/Submission_Report_Draft.pdf"
OUT = ROOT / "docs/Submission_Report_With_Evidence.pdf"
IMAGES = ROOT / "docs/screenshots"

CAPTIONS = [
    ("01-kubernetes-ui.png", "Kubernetes ingress sign-in page; this is the unauthenticated starting screen."),
    ("02-jenkins-login.png", "Jenkins first-time unlock screen captured before the local bootstrap; it is historical setup evidence."),
    ("03-agentops-dashboard.png", "Live AgenticOps dashboard with observed metrics and drift fields."),
    ("04-pods-status.png", "Diagnostic pod listing with a stale pod; this image does not prove all pods were healthy."),
    ("05-merged-pr.png", "PR #27 merged into dev with 16 commits shown on GitHub."),
    ("06-pr-checks.png", "Green GitHub Actions checks on PR #27."),
    ("07-workloads-ready.png", "Command-output capture of 14 Deployments and three StatefulSets Ready at the recorded time."),
    ("08-networkpolicy.png", "Live NetworkPolicy verifier: ordinary pod blocked, M5-labelled pod allowed."),
    ("09-ui-overview.png", "Authenticated Overview page from the deployed UI with a disposable account."),
    ("10-ui-profile.png", "Profile page showing saved skills and feasibility inputs."),
    ("11-ui-discover.png", "Discover page before search, including the model-call budget control."),
    ("12-ui-discover-results.png", "Discover search for study returned six linked snapshot records, not validated generated ideas."),
    ("13-ui-validate.png", "Validate input page before submitting an idea."),
    ("14-ui-history.png", "History page with two saved records and no scored verdict for those records."),
    ("15-ui-compare.png", "Compare page for two saved records; empty scores reflect the absence of a validation run."),
    ("19-jenkins-dev-job.png", "Live Jenkins dev job page after Build #17; its build history is visible."),
    ("20-jenkins-job-success.png", "Live Jenkins job page after Build #6 passed; earlier failing runs are also visible."),
    ("21-jenkins-build6-success.png", "Authenticated Jenkins Build #6 page showing the successful PR-branch revision."),
    ("22-jenkins-build6-console.png", "Live console ending with gateway Smoke passed, delivery-state created and Finished: SUCCESS."),
    ("23-jenkins-build5-failure.png", "Authenticated Jenkins Build #5 page with a red failure for PR revision 038e337."),
    ("24-jenkins-build5-rollback.png", "Build #5 console showing rollback of all 14 application Deployments and Finished: FAILURE."),
    ("25-jenkins-build8-success.png", "Jenkins Build #8 succeeded on a merged dev revision."),
    ("26-jenkins-build8-console.png", "Build #8 console records the successful gateway smoke and release marker."),
    ("27-jenkins-build10-success.png", "Jenkins Build #10 succeeded on merged dev revision 678e710."),
    ("28-jenkins-build10-console.png", "Build #10 console records the completed delivery stages and successful smoke check."),
    ("29-jenkins-build12-success.png", "Jenkins Build #12 succeeded on merged dev revision 6ab3dfe."),
    ("30-jenkins-build12-console.png", "Build #12 console records gateway and Phase 2 smoke success, release marker 6ab3dfe, and Finished: SUCCESS. The nightly evaluation stage was skipped."),
    ("31-jenkins-build13-success.png", "Jenkins Build #13 succeeded on merged dev revision 86dd4f8."),
    ("32-jenkins-build13-console.png", "Build #13 console records gateway and Phase 2 smoke success, release marker 86dd4f8, and Finished: SUCCESS. Nightly evaluation was skipped by its condition."),
    ("33-jenkins-build15-success.png", "Jenkins Build #15 succeeded on merged PR #33 and dev revision 8f990bc."),
    ("34-jenkins-build15-console.png", "Build #15 console records gateway and Phase 2 smoke success, release marker 8f990bc, and Finished: SUCCESS. Nightly evaluation was skipped by its condition."),
    ("16-jenkins-build-success.png", "Jenkins Build #16 succeeded on merged dev revision cbcffba, including PR #34."),
    ("16-jenkins-build-console.png", "Build #16 console shows gateway and Phase 2 smoke passed, release marker cbcffba, and Finished: SUCCESS."),
    ("17-jenkins-build-success.png", "Jenkins Build #17 succeeded on merged dev revision 6766ae7, including PR #35."),
    ("17-jenkins-build-console.png", "Build #17 console shows gateway and Phase 2 smoke passed, release marker 6766ae7, and Finished: SUCCESS."),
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
        raise ValueError(f"Core report has {len(report)} pages; the brief allows at most 10")
    page = report.new_page(width=595, height=842)
    write_line(page, "Acceptance update - 3 December 2026", 52, 17)
    updates = [
        "The local k3d deployment has 14 Ready application Deployments and three",
        "Ready data StatefulSets. UI, gateway, Redis, PostgreSQL, Qdrant, scorer,",
        "model tools, registry and Jenkins responded to live checks on 3 December.",
        "",
        "Jenkins Build #17 delivered merged dev revision 6766ae7. Build #14",
        "failed at checkout during a temporary DNS error; Build #5 rolled back",
        "all 14 Deployments on failure. Last two screenshots show Build #17.",
        "PR #34 merged its scorer, Critic and PostgreSQL fixes into dev;",
        "Build #17 delivered the later report PR and passed both smoke gates.",
        "",
        "A measured ten-minute gateway load run had 60 resource readings, 361",
        "successful k6 checks and zero failed checks; p95 was 92.09 ms. This",
        "covers gateway/profile/market traffic, not heavy full Validate scoring.",
        "The gateway HPA scaled from one to four replicas during this run.",
        "Full Validate had six valid resource samples before Metrics Server",
        "stopped reporting one pod; this is not a complete 50-call study.",
        "A later full Validate stress attempt overloaded the single node;",
        "after restart, all workloads were Ready and gateway smoke passed.",
        "",
        "The latest combined Validate retry reached CARD with six preliminary",
        "scores and six Critic judgments, all not supported by source quotes.",
        "The verdict correctly remained INSUFFICIENT_EVIDENCE.",
        "The brief's six cited and supported scores are still unproven.",
        "",
        "The database held 2,393 cards across RubyGems, Hacker News, crates.io",
        "and GitHub after another public issue ingestion. Analyst /gaps returned",
        "zero cited gaps, so ranked validated Discover ideas remain unproven.",
        "",
        "Python CI tests: 290 passed, five skipped, with 100% verdict coverage;",
        "the reviewed retrieval gate awaits labels and baseline. UI: 14",
        "tests passed, plus lint, type-check and build. The fine-tuned model",
        "comparison, independent labels and nightly evaluation remain open.",
        "",
        "This is an AI-assisted evidence draft. Both students must review its",
        "wording, fill actual human results, contribution signatures and submit.",
    ]
    y = 85
    for line in updates:
        if line:
            write_line(page, line, y, 10)
        y += 17
    write_line(page, "Evidence appendix: screenshots are separate from the core report page limit.", 765, 9)
    write_line(page, "This AI-assisted draft requires the two students to verify, edit and sign it.", 784, 9)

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
        appendix.insert_image(image_rect, filename=str(image_path), keep_proportion=True)
        write_line(appendix, "Captured from actual local services or GitHub; see captions.md for context.", 820, 8)

    report.set_metadata({"title": "Go / No-Go submission report and evidence draft", "author": "Project team - AI-assisted draft"})
    report.save(OUT, garbage=4, deflate=True)
    report.close()
    check = fitz.open(OUT)
    print(f"{OUT}: {len(check)} pages ({len(check) - len(CAPTIONS)} core pages, {len(CAPTIONS)} screenshots)")
    check.close()


if __name__ == "__main__":
    build()
