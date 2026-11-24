"""End-to-end browser checks against the disposable CKAN test server."""

from __future__ import annotations

import os
from pathlib import Path
from time import time

import pytest
from playwright.sync_api import Page, expect, sync_playwright


BASE_URL = os.environ.get("COMPOSITE_TEST_URL", "http://localhost:5001")
EDGE = Path(
    os.environ.get(
        "PLAYWRIGHT_BROWSER_PATH",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    )
)
EVIDENCE = Path(
    os.environ.get(
        "COMPOSITE_TEST_EVIDENCE",
        Path(__file__).parents[2] / "docs" / "functional-testing-evidence",
    )
)


@pytest.fixture(scope="module")
def browser_page():
    assert EDGE.exists(), f"Browser executable not found: {EDGE}"
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=str(EDGE),
            headless=True,
        )
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        yield page
        context.close()
        browser.close()


def login(page: Page) -> None:
    page.goto(f"{BASE_URL}/user/login")
    page.locator("#field-login").fill("composite_admin")
    page.locator("#field-password").fill("CompositeTestOnly123!")
    page.get_by_role("button", name="Login").click()
    if page.locator(".account.authed").count() == 0:
        raise AssertionError(
            f"Login did not persist: url={page.url!r} "
            f"cookies={page.context.cookies()!r} "
            f"flash={page.locator('.flash-messages').inner_text()!r}"
        )
    expect(page.locator(".account.authed")).to_be_visible()


def composite(page: Page, field_name: str):
    return page.locator(
        f'[data-module="auscope-composite"]'
        f'[data-module-field-name="{field_name}"]'
    )


def rows(root):
    return root.locator("[data-composite-rows] > [data-composite-row]")


def test_complete_form_interaction_persistence_and_responsive_layout(
    browser_page: Page,
) -> None:
    page = browser_page
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    composite_assets: list[str] = []

    page.on(
        "console",
        lambda message: console_errors.append(message.text)
        if message.type == "error"
        else None,
    )
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on(
        "requestfailed",
        lambda request: failed_requests.append(
            f"{request.method} {request.url}: {request.failure}"
        ),
    )
    page.on(
        "response",
        lambda response: composite_assets.append(response.url)
        if "auscope_composite" in response.url and response.status == 200
        else None,
    )

    login(page)
    page.goto(f"{BASE_URL}/auscope-pidinst-composite-test/new")
    expect(page.locator("#field-title")).to_be_visible()
    page.locator("#field-title").fill(f"Composite Browser {int(time())}")

    model = composite(page, "model")
    alternate = composite(page, "alternate_identifier_obj")
    controls = composite(page, "interaction_controls")
    instrument_type = composite(page, "instrument_type")
    expect(model).to_have_count(1)
    expect(alternate).to_have_count(1)
    expect(controls).to_have_count(1)
    expect(instrument_type).to_have_count(1)
    expect(rows(model)).to_have_count(1)
    expect(rows(alternate)).to_have_count(1)
    expect(rows(controls)).to_have_count(1)
    expect(rows(instrument_type)).to_have_count(0)

    # Conditional visibility and accessible collapsible controls.
    alternate.locator('select[name$="-alternate_identifier_type"]').select_option(
        "Other"
    )
    conditional_name = alternate.locator(
        '[data-composite-subfield="alternate_identifier_name"]'
    )
    expect(conditional_name).to_be_visible()
    alternate.locator('select[name$="-alternate_identifier_type"]').select_option(
        "SerialNumber"
    )
    expect(conditional_name).to_be_hidden()

    toggle = rows(model).first.locator("[data-composite-toggle]")
    toggle.focus()
    page.keyboard.press("Enter")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(rows(model).first.locator("[data-composite-content]")).to_be_hidden()
    page.keyboard.press("Enter")
    expect(toggle).to_have_attribute("aria-expanded", "true")

    # Keyboard add, focus transfer, multiple rows, and middle-row reindexing.
    model.locator("[data-composite-add]").focus()
    page.keyboard.press("Enter")
    expect(rows(model)).to_have_count(2)
    expect(page.locator(":focus")).to_have_attribute("name", "model-2-model_name")
    model.locator("[data-composite-add]").click()
    expect(rows(model)).to_have_count(3)
    model.locator('input[name="model-1-model_name"]').fill("Primary model")
    model.locator('input[name="model-2-model_name"]').fill("Remove me")
    model.locator('input[name="model-3-model_name"]').fill("Reindexed model")
    rows(model).nth(1).locator("[data-composite-remove]").click()
    expect(rows(model)).to_have_count(2)
    expect(model.locator('input[name="model-2-model_name"]')).to_have_value(
        "Reindexed model"
    )
    expect(model.locator('input[name^="model-3-"]')).to_have_count(0)
    expect(page.locator(":focus")).to_have_attribute(
        "aria-controls", "auscope-composite-model-1-content"
    )
    expect(rows(alternate)).to_have_count(1)
    expect(rows(controls)).to_have_count(1)

    # Remove the second model again so the stored record has one concise row.
    rows(model).nth(1).locator("[data-composite-remove]").click()
    model.locator('input[name="model-1-model_identifier"]').fill(
        "urn:browser:model"
    )
    model.locator('input[name="model-1-model_identifier_type"]').fill("URN")

    alternate.locator(
        'select[name="alternate_identifier_obj-1-alternate_identifier_type"]'
    ).select_option("SerialNumber")
    alternate.locator(
        'input[name="alternate_identifier_obj-1-alternate_identifier"]'
    ).fill("SN-BROWSER-1")

    controls.locator('select[name="interaction_controls-1-control_kind"]').select_option(
        "Detailed"
    )
    expect(
        controls.locator('[data-composite-subfield="detail"]')
    ).to_be_visible()
    controls.locator(
        'input[name="interaction_controls-1-capabilities"][value="Remote"]'
    ).check()
    controls.locator(
        'input[name="interaction_controls-1-capabilities"][value="Automated"]'
    ).check()
    controls.locator('textarea[name="interaction_controls-1-notes"]').fill(
        "First line\nSecond line"
    )
    detail_text = "Unicode \u03a9 & <safe>"
    detail = controls.locator(
        '[data-composite-subfield="detail"] input:not([type=hidden])'
    )
    detail.fill(detail_text)
    kind = controls.get_by_label("Control Kind")
    kind.select_option("Basic")
    expect(detail).to_be_disabled()
    assert detail.evaluate("input => !input.willValidate")
    submitted = detail.evaluate("input => new FormData(input.form).get(input.name)")
    assert submitted == detail_text
    kind.select_option("Detailed")
    expect(detail).to_be_enabled()
    expect(detail).to_have_value(detail_text)
    kind.select_option("Basic")

    # Force one genuine server-side conditional-validation response.
    alternate.locator(
        'select[name="alternate_identifier_obj-1-alternate_identifier_type"]'
    ).select_option("Other")
    dataset_form = page.locator("#field-title").locator("xpath=ancestor::form[1]")
    dataset_form.evaluate("form => form.noValidate = true")
    dataset_form.locator(".form-actions button[name=save]").click()
    expect(
        composite(page, "alternate_identifier_obj").locator(
            "> .auscope-composite__errors"
        )
    ).to_contain_text("Required")
    expect(
        page.locator(
            'input[name="interaction_controls-1-capabilities"]:checked'
        )
    ).to_have_count(2)

    # Correct the error and create the dataset through the real CKAN form.
    alternate = composite(page, "alternate_identifier_obj")
    alternate.locator(
        'input[name="alternate_identifier_obj-1-alternate_identifier_name"]'
    ).fill("Legacy identifier")
    dataset_form = page.locator("#field-title").locator("xpath=ancestor::form[1]")
    dataset_form.locator(".form-actions button[name=save]").click()
    page.wait_for_load_state("networkidle")
    assert page.url.endswith("/resource/new")
    dataset_name = page.url.rstrip("/").split("/")[-3]
    page.goto(
        f"{BASE_URL}/auscope-pidinst-composite-test/{dataset_name}"
    )

    expect(page.get_by_text("Primary model", exact=True)).to_be_visible()
    expect(page.get_by_text("SN-BROWSER-1", exact=True)).to_be_visible()
    expect(page.get_by_text("Remote, Automated", exact=True)).to_be_visible()
    expect(page.get_by_text("Unicode \u03a9 & <safe>", exact=True)).to_be_visible()

    page.goto(
        f"{BASE_URL}/auscope-pidinst-composite-test/edit/{dataset_name}"
    )
    expect(
        page.locator('input[name="model-1-model_name"]')
    ).to_have_value("Primary model")
    expect(
        page.locator(
            'input[name="interaction_controls-1-capabilities"]:checked'
        )
    ).to_have_count(2)
    expect(
        page.locator('select[name="interaction_controls-1-control_kind"]')
    ).to_have_value("Basic")
    expect(detail).to_have_value(detail_text)
    expect(
        page.locator('textarea[name="interaction_controls-1-notes"]')
    ).to_have_value("First line\nSecond line")

    page.screenshot(
        path=str(EVIDENCE / "desktop-edit-form.png"), full_page=True
    )
    page.set_viewport_size({"width": 375, "height": 800})
    expect(composite(page, "model")).to_be_visible()
    composite_boxes = page.locator(
        '[data-module="auscope-composite"], '
        '[data-module="auscope-composite"] [data-composite-row]'
    ).evaluate_all(
        """elements => elements.map(element => {
          const rect = element.getBoundingClientRect();
          return {left: rect.left, right: rect.right, width: rect.width};
        })"""
    )
    assert all(
        box["left"] >= -1 and box["right"] <= 376
        for box in composite_boxes
    ), composite_boxes
    page.screenshot(path=str(EVIDENCE / "mobile-edit-form.png"), full_page=True)

    assert composite_assets, "Composite JavaScript/CSS Webassets were not loaded"
    assert not console_errors
    assert not page_errors
    assert not failed_requests


def test_data_and_sample_legacy_alias_forms(browser_page: Page) -> None:
    page = browser_page
    page.set_viewport_size({"width": 1280, "height": 900})

    page.goto(f"{BASE_URL}/auscope-data-composite-test/new")
    author = composite(page, "author")
    expect(author).to_be_visible()
    expect(rows(author)).to_have_count(1)
    expect(author.locator('input[name="author-1-author_name"]')).to_be_visible()
    author.locator("[data-composite-add]").click()
    expect(rows(author)).to_have_count(2)
    expect(author.locator('input[name="author-2-author_email"]')).to_be_visible()

    page.goto(f"{BASE_URL}/auscope-sample-composite-test/new")
    related = composite(page, "related_resource")
    project = composite(page, "project")
    expect(related).to_be_visible()
    expect(project).to_be_visible()
    expect(rows(related)).to_have_count(0)
    expect(rows(project)).to_have_count(0)
    related.locator("[data-composite-add]").click()
    expect(rows(related)).to_have_count(1)
    expect(
        related.locator('input[name="related_resource-1-related_resource_url"]')
    ).to_be_visible()
    expect(rows(project)).to_have_count(0)
    project.locator("[data-composite-add]").click()
    expect(project.locator('input[name="project-1-project_name"]')).to_be_visible()
    expect(rows(related)).to_have_count(1)
