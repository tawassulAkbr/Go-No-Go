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
    ("19-jenkins-dev-job.png", "Historical Jenkins job page immediately after bootstrap, before its first delivery build."),
    ("20-jenkins-job-success.png", "Live Jenkins job page after Build #6 passed; earlier failing runs are also visible."),
    ("21-jenkins-build6-success.png", "Authenticated Jenkins Build #6 page showing the successful PR-branch revision."),
    ("22-jenkins-build6-console.png", "Live console ending with gateway Smoke passed, delivery-state created and Finished: SUCCESS."),
    ("23-jenkins-build5-failure.png", "Authenticated Jenkins Build #5 page with a red failure for PR revision 038e337."),
    ("24-jenkins-build5-rollback.png", "Build #5 console showing rollback of all 14 application Deployments and Finished: FAILURE."),
    ("25-jenkins-build8-success.png", "Merged-dev Jenkins Build #8 status page: successful revision 0bcf437 from origin/dev."),
    ("26-jenkins-build8-console.png", "Build #8 console: gateway Smoke passed, delivery-state 0bcf437 marked, Finished: SUCCESS."),
    ("27-jenkins-build10-success.png", "Build #10 succeeded from rewritten dev SHA 678e710."),
    ("28-jenkins-build10-console.png", "Build #10 console: gateway and Phase 2 Smoke passed; 678e710 marked as last good release."),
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
    page = report.new_page(width=595, height=842)
    write_line(page, "Acceptance update - 2 December 2026", 52, 17)
    updates = [
        "Jenkins now has a go-no-go-dev job and a tested k3d credential. Builds #1-#3",
        "revealed missing Docker CLI, missing BuildKit and a Smoke wait on completed",
        "Jobs. Build #5 found a pod deletion race and triggered rollback to 3a7aacf.",
        "Build #6 on PR branch 53d35ce built/pushed 16 images, deployed, passed Smoke,",
        "and marked delivery-state=53d35ce. Merged-dev Build #8 passed at 0bcf437.",
        "After a missing-secret failure in Build #9, Build #10 completed Build,",
        "Push, Deploy and Smoke for revision 678e710.",
        "",
        "We built and pushed a corrected UI image (7330419). Kubernetes rolled it out,",
        "rolled it back to the previous image (5504e74), and restored 7330419.",
        "Both rollout status checks succeeded. The fresh attached UI screenshots are",
        "from Jenkins release 53d35ce. They show Overview, Profile, Discover,",
        "Validate, History and Compare. Six Discover records are search matches,",
        "not ranked validated ideas.",
        "",
        "During concurrent work the gateway became unavailable and ingress returned",
        "HTTP 503. Pod events showed one-second probe timeouts and repeated restarts.",
        "Stopping the duplicate Compose stack and limiting the local gateway HPA to",
        "one replica restored readiness temporarily. Probe changes merged in PR #29.",
        "HPA later scaled from one idle replica to four during a measured load run.",
        "",
        "A later sample captured all 60 readings over ten minutes. Paced k6 load",
        "sent 361 requests with zero failed checks and 92 ms p95 latency. It exercised",
        "gateway/profile/market, not the heavier full Validate workflow.",
        "",
        "The reported implementation and acceptance percentages remain estimates.",
        "A later full Validate retry reached the clarification answer but returned",
        "HTTP 503 after about 530 seconds. The orchestrator logged scorer failures",
        "and a profile connection error. After the KB memory fix, another full",
        "Validate retry ended in ECONNRESET under cluster load, with no verdict card.",
        "",
        "A fresh Validate run on an offline research notes idea reached CARD on",
        "2 December. Local model calls and the Critic completed after timeout fixes,",
        "but only one of four checked claims was supported. One of six final scores",
        "had a citation; the verdict stayed INSUFFICIENT_EVIDENCE.",
        "",
        "The live database held 2,344 cards from four sources. A targeted GitHub",
        "issue scout collected 50 records, but deduplication added only two cards.",
        "Analyst /gaps still returned zero, so ranked Discover ideas remain unproven.",
        "",
        "PR #31 targets dev; 20 checks passed on code revision 838d1dc.",
        "Human labels, real tuning comparison, nightly eval and signatures remain open.",
    ]
    y = 85
    for line in updates:
        if line:
            write_line(page, line, y, 10)
        y += 15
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
