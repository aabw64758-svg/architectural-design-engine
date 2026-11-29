import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import type { Run } from "../src/services/api";
import { difference, formatMeasurement } from "../src/services/measurements";

async function logIn(page: Page, username: string, password: string) {
  await page.getByLabel("اسم المستخدم", { exact: true }).fill(username);
  await page.getByLabel("كلمة المرور", { exact: true }).fill(password);
  await page.getByRole("button", { name: "دخول", exact: true }).click();
  await expect(page.getByRole("heading", { name: "مشاريعي" })).toBeVisible();
}

test("a resident registers, saves requirements, generates, pans floors and compares saved plans", async ({ page }) => {
  test.setTimeout(60_000);
  const username = `e2e.${randomUUID().slice(0, 8)}`;
  const password = `test-${randomUUID()}`;
  await page.goto("/#/register");
  await page.getByLabel("اسم المستخدم", { exact: true }).fill(username);
  await page.getByLabel("كلمة المرور", { exact: true }).fill(password);
  await page.getByLabel("تأكيد كلمة المرور").fill(password);
  await page.getByRole("button", { name: "إنشاء حساب", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("تم إنشاء حسابك");
  await page.getByRole("link", { name: "الانتقال إلى تسجيل الدخول" }).click();
  await logIn(page, username, password);
  await expect(page.getByRole("link", { name: "الإدارة", exact: true })).toHaveCount(0);

  await page.getByRole("link", { name: /مشروع جديد/ }).click();
  await page.getByLabel("اسم المشروع").fill("فيلا اختبار المتصفح");
  await page.getByLabel("عرض الأرض (م)").fill("18");
  await page.getByLabel("عمق الأرض (م)").fill("22");
  await page.getByLabel("عدد الطوابق").selectOption("2");
  await page.getByLabel("الواجهة الرئيسية").selectOption("east");
  await page.getByLabel("نوع الغرفة", { exact: true }).fill("غرفة نوم");
  await page.getByLabel("العدد", { exact: true }).fill("4");
  await page.getByLabel("المساحة الدنيا (م²)").fill("12");
  await page.getByLabel("المساحة المطلوبة (م²)").fill("16");
  await page.getByLabel("الميزانية المستهدفة").fill("1");
  const roomFloor = page.getByRole("combobox", { name: "الطابق", exact: true });
  await roomFloor.selectOption("2");
  await page.getByRole("button", { name: "حفظ المتطلبات" }).click();
  await expect(page.getByRole("alert")).toContainText("بطابق خارج عدد طوابق المبنى");
  await roomFloor.selectOption("");
  await page.getByRole("button", { name: "حفظ المتطلبات" }).click();
  await expect(page.getByRole("heading", { name: "توليد بدائل" })).toBeVisible();
  await page.getByLabel(/تكلفة المتر المربع/).fill("20");
  await page.getByLabel("مصدر معامل التكلفة").fill("معامل اختبار");
  await page.getByLabel("أولوية ترتيب العرض").selectOption("cost");
  await page.getByText("مدخلات التقييم الاختيارية").click();
  await page.getByLabel("معامل عقوبة تجاوز الميزانية").fill("2");
  const response = page.waitForResponse((response) => response.url().endsWith("/generate") && response.request().method() === "POST");
  await page.getByRole("button", { name: "توليد البدائل" }).click();
  const data = await (await response).json() as Run;
  expect(data.result.settings.budget_penalty_factor).toBe("2");
  await expect(page.getByRole("heading", { name: "البدائل المولّدة" })).toBeVisible({ timeout: 48_000 });
  const run = page.url();
  const rankedFirst = data.result.ranking!.ranked[0];
  const firstCard = page.getByRole("article").first();
  await expect(firstCard.getByRole("link", { name: "عرض المخطط" }))
    .toHaveAttribute("href", `#/alternatives/${data.alternative_ids[rankedFirst.alternative_id]}`);
  await firstCard.getByText(/درجة ترتيب العرض/).click();
  await expect(firstCard.getByText("نقطة من الدرجة", { exact: false })).toHaveCount(2);
  await expect(page.getByText("تجاوز الميزانية", { exact: true }).first()).toBeVisible();
  await page.getByRole("checkbox", { name: "اختيار البديل 1 للمقارنة" }).check();
  await page.getByRole("checkbox", { name: "اختيار البديل 2 للمقارنة" }).check();
  await page.getByRole("link", { name: /مقارنة.+بدائل/ }).click();
  await expect(page.getByRole("heading", { name: "مقارنة البدائل" })).toBeVisible();
  const comparison = page.getByRole("region", { name: "المقارنة البصرية" });
  const referencePlan = comparison.getByRole("img", { name: "مخطط المرجع للطابق الأرضي" });
  const candidatePlan = comparison.getByRole("img", { name: "مخطط المقارَن للطابق الأرضي" });
  await expect(referencePlan).toBeVisible();
  const referenceBox = await referencePlan.boundingBox();
  const candidateBox = await candidatePlan.boundingBox();
  expect(referenceBox!.width).toBeCloseTo(candidateBox!.width);
  expect(referenceBox!.y).toBeCloseTo(candidateBox!.y);
  expect(referenceBox!.x).not.toBe(candidateBox!.x);
  await expect(candidatePlan).toHaveAttribute("viewBox", (await referencePlan.getAttribute("viewBox"))!);
  const view = await referencePlan.getAttribute("viewBox");
  await comparison.getByRole("button", { name: "تكبير المخطط" }).click();
  expect(await referencePlan.getAttribute("viewBox")).not.toBe(view);
  await expect(candidatePlan).toHaveAttribute("viewBox", (await referencePlan.getAttribute("viewBox"))!);
  await comparison.getByRole("combobox", { name: "الطابق المشترك" }).selectOption("1");
  const upstairsReference = comparison.getByRole("img", { name: "مخطط المرجع للطابق الأول" });
  const upstairsCandidate = comparison.getByRole("img", { name: "مخطط المقارَن للطابق الأول" });
  await expect(upstairsReference).toBeVisible();
  await upstairsCandidate.press("ArrowRight");
  await expect(upstairsReference).toHaveAttribute("viewBox", (await upstairsCandidate.getAttribute("viewBox"))!);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);

  const ranked = data.result.ranking!.ranked;
  const [first, second] = ranked.slice(0, 2).map((entry) =>
    data.result.alternatives.find((alternative) => alternative.alternative_id === entry.alternative_id)!,
  );
  const estimated = Number(second.evaluation.estimated_cost.value) - Number(first.evaluation.estimated_cost.value);
  const [forward, reversed] = await page.evaluate((value) => {
    const format = new Intl.NumberFormat("ar", { maximumFractionDigits: 2, signDisplay: "exceptZero" });
    return [format.format(value), format.format(-value)];
  }, estimated);
  const costDelta = comparison.locator(".comparison-deltas > div").filter({ hasText: "فرق تكلفة المبنى" });
  await expect(costDelta.locator("dd")).toContainText(forward);
  await comparison.getByRole("button", { name: "تبديل المرجع والمقارَن" }).click();
  await expect(costDelta.locator("dd")).toContainText(reversed);
  await expect(comparison.getByText("نقطة مئوية", { exact: false })).toBeVisible();
  await expect(page.getByRole("table").getByRole("rowheader", { name: "التكلفة التقديرية" })).toBeVisible();
  await page.getByRole("table").getByRole("link").first().click();
  const diagram = page.getByRole("img", { name: "مخطط الطابق الأرضي" });
  await expect(diagram).toBeVisible();
  const before = await diagram.getAttribute("viewBox");
  await page.getByRole("button", { name: "تكبير المخطط" }).click();
  expect(await diagram.getAttribute("viewBox")).not.toBe(before);
  await page.getByRole("combobox", { name: "الطابق", exact: true }).selectOption("1");
  const upstairs = page.getByRole("img", { name: "مخطط الطابق الأول" });
  await expect(upstairs).toBeVisible();
  const originalPan = await upstairs.getAttribute("viewBox");
  await upstairs.press("ArrowRight");
  expect(await upstairs.getAttribute("viewBox")).not.toBe(originalPan);
  await expect(page.getByText(/التحقق القانوني/)).toContainText("غير مُقيَّم");

  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await page.getByRole("link", { name: "التقرير", exact: true }).click();
  await expect(page.getByRole("heading", { name: "ملخص البديل" })).toBeVisible();
  await expect(page.getByText(
    "هذا المخطط ناتج عن نظام توليد معماري ذكي، ويُعد تصورًا أوليًا لأغراض الدراسة والمقارنة، ولا يمثل اعتمادًا هندسيًا نهائيًا أو مخططًا صالحًا للتنفيذ قبل مراجعته واعتماده من المهندس المختص.",
    { exact: true },
  )).toBeVisible();
  await page.getByRole("button", { name: "إنشاء تقرير PDF" }).click();
  const pdfButton = page.getByRole("button", { name: "تنزيل PDF" });
  await expect(pdfButton).toBeVisible({ timeout: 15_000 });
  const downloadEvent = page.waitForEvent("download");
  await pdfButton.click();
  const download = await downloadEvent;
  expect(download.suggestedFilename()).toMatch(/\.pdf$/);
  expect((await readFile((await download.path())!)).subarray(0, 5).toString()).toBe("%PDF-");
  await page.goto(run);
  await expect(page.getByRole("heading", { name: "البدائل المولّدة" })).toBeVisible();
  await page.getByRole("button", { name: "تسجيل الخروج" }).click();
  await expect(page.getByRole("heading", { name: "تسجيل الدخول" })).toBeVisible();
  await logIn(page, username, password);
  await page.getByRole("link", { name: /فيلا اختبار المتصفح/ }).click();
  const savedBatch = page.getByRole("link", { name: /دفعة من/ });
  await expect(savedBatch).toHaveAttribute("href", new URL(run).hash);
  await savedBatch.click();
  await expect(page.getByRole("heading", { name: "البدائل المولّدة" })).toBeVisible();
});

test("the residential example generates plans and explains an infeasible budget cap", async ({ page }) => {
  test.setTimeout(95_000);
  const username = `e2e.demo.${randomUUID().slice(0, 8)}`;
  const password = `test-${randomUUID()}`;
  await page.goto("/#/register");
  await page.getByLabel("اسم المستخدم", { exact: true }).fill(username);
  await page.getByLabel("كلمة المرور", { exact: true }).fill(password);
  await page.getByLabel("تأكيد كلمة المرور").fill(password);
  await page.getByRole("button", { name: "إنشاء حساب", exact: true }).click();
  await page.getByRole("link", { name: "الانتقال إلى تسجيل الدخول" }).click();
  await logIn(page, username, password);

  await page.getByRole("link", { name: /مشروع جديد/ }).click();
  const projectName = page.getByLabel("اسم المشروع");
  const loadExample = page.getByRole("button", { name: "تحميل مثال سكني" });
  await projectName.fill("مدخلات لم تُحفظ");
  page.once("dialog", (dialog) => dialog.dismiss());
  await loadExample.click();
  await expect(projectName).toHaveValue("مدخلات لم تُحفظ");
  page.once("dialog", (dialog) => dialog.accept());
  await loadExample.click();
  await expect(projectName).toHaveValue("فيلا تعليمية");
  await expect(page.getByLabel("عرض الأرض (م)")).toHaveValue("18");
  await expect(page.getByLabel("عمق الأرض (م)")).toHaveValue("22");
  await expect(page.getByLabel("عدد الطوابق")).toHaveValue("3");
  await expect(page.getByLabel("الواجهة الرئيسية")).toHaveValue("east");
  await expect(page.getByLabel("نوع الغرفة", { exact: true })).toHaveCount(5);

  await page.getByRole("button", { name: "حفظ المتطلبات" }).click();
  await expect(page.getByLabel(/تكلفة المتر المربع/)).toHaveValue("95000");
  await expect(page.getByLabel("مصدر معامل التكلفة")).toHaveValue("معامل تجريبي للمثال السكني");
  await page.getByRole("button", { name: "توليد البدائل" }).click();
  await expect(page.getByRole("link", { name: "عرض المخطط" }).first()).toBeVisible({ timeout: 48_000 });

  await page.getByRole("link", { name: "متطلبات المشروع", exact: true }).click();
  await page.getByLabel("الميزانية المستهدفة").fill("1");
  await page.getByRole("button", { name: "حفظ المتطلبات" }).click();
  await expect(page.getByText("تم حفظ متطلبات المشروع.")).toBeVisible();
  await page.getByLabel("سياسة الميزانية").selectOption("hard");
  const response = page.waitForResponse((result) => result.url().endsWith("/generate") && result.request().method() === "POST",
    { timeout: 48_000 });
  await page.getByRole("button", { name: "توليد البدائل" }).click();
  const run = await (await response).json() as Run;
  expect(run.result.geometry_settings.requested).toBe(5);
  expect(run.alternative_count).toBe(0);
  expect(run.result.issue?.code).toBe("no_feasible_alternatives");
  expect(run.result.hard_rejections).toBeGreaterThan(0);

  const counts = await page.evaluate(() => [5, 0].map((value) => new Intl.NumberFormat("ar").format(value)));
  await expect(page.getByText(`المطلوب ${counts[0]} · المحفوظ ${counts[1]}`, { exact: true })).toBeVisible();
  const feedback = page.getByRole("region", { name: "نتيجة البحث عن البدائل" });
  await expect(feedback).toContainText(run.result.issue!.message);
  await expect(feedback).toContainText("كان سقف الميزانية الإلزامي مفعّلًا");
  await expect(feedback).toContainText("رُفضت بسبب قيود إلزامية");
  await feedback.getByRole("link", { name: "مراجعة المتطلبات وإعدادات التوليد" }).click();
  await expect(page.getByLabel("الميزانية المستهدفة")).toHaveValue("1");
});

test("differences preserve small changes between large decimal amounts", () => {
  expect(difference("10000000000000000001.15", "10000000000000000000.9")).toBe("0.25");
  expect(difference("5E-3", "0.015")).toBe("-0.010");
  expect(difference("5E+2", "500")).toBe("0");
  expect(formatMeasurement("10000000000000000000.15", 2))
    .not.toBe(formatMeasurement("10000000000000000000", 2));
});

test("an administrator can create, rename and deactivate a user", async ({ page }) => {
  const admin = process.env.E2E_ADMIN_USERNAME;
  const secret = process.env.E2E_ADMIN_PASSWORD;
  test.skip(!admin || !secret, "Set admin credentials for an isolated test database");
  await page.goto("/#/login");
  await logIn(page, admin!, secret!);
  await page.getByRole("link", { name: "الإدارة", exact: true }).click();
  await expect(page.getByRole("heading", { name: "إدارة الحسابات" })).toBeVisible();
  const username = `e2e.admin.${randomUUID().slice(0, 8)}`;
  await page.getByLabel("اسم المستخدم", { exact: true }).fill(username);
  await page.getByLabel("كلمة المرور", { exact: true }).fill(`test-${randomUUID()}`);
  await page.getByRole("button", { name: "إضافة مستخدم" }).click();
  const editField = page.getByRole("textbox", { name: `اسم الحساب ${username}`, exact: true });
  await editField.fill(`${username}.edited`);
  await page.getByRole("listitem").filter({ has: editField }).getByRole("button", { name: "حفظ الاسم" }).click();
  const updatedField = page.getByRole("textbox", { name: `اسم الحساب ${username}.edited`, exact: true });
  const updated = page.getByRole("listitem").filter({ has: updatedField });
  await updated.getByRole("button", { name: "تعطيل الحساب" }).click();
  await expect(updated).toContainText("معطّل");

  const ruleId = `e2e.rule.${randomUUID().slice(0, 8)}`;
  const ruleName = `ارتداد ${ruleId}`;
  await page.getByLabel("معرّف القيد").fill(ruleId);
  await page.getByLabel("اسم القيد", { exact: true }).fill(ruleName);
  await page.getByLabel("وصف القيد").fill("قاعدة اختبار");
  await page.getByLabel("الحد المطلوب").fill("0.4");
  await page.getByLabel("تفعيل القيد للدفعات الجديدة").check();
  await page.getByRole("button", { name: "حفظ القيد", exact: true }).click();
  const rule = page.getByRole("listitem").filter({ has: page.getByText(ruleName, { exact: true }) });
  await expect(rule).toContainText("نشط");
  await rule.getByRole("button", { name: "تعديل القيد" }).click();
  await page.getByLabel("الحد المطلوب").fill("0.6");
  await page.getByRole("button", { name: "حفظ القيد", exact: true }).click();
  await rule.getByRole("button", { name: "تعطيل القيد" }).click();
  await expect(rule).toContainText("معطّل");
  await rule.getByRole("button", { name: "عرض الإصدارات" }).click();
  await expect(rule.getByText("نشط وقت الحفظ", { exact: false })).toHaveCount(2);
  await expect(rule.getByText("معطّل وقت الحفظ", { exact: false })).toBeVisible();
});
