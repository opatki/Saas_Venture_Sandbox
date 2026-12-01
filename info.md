

0:00–0:30 · Intro and period filter
Hello everyone, I’ll be taking you through our deductions page.
This page answers the question every small-business owner has like
Which of my expenses can I write off, and how much tax does that save me? 
Every transaction gets an AI recommendation with a confidence score and anything the AI is unsure about goes to a human for manual review. 
Most of the AI functionality will be built in the upcoming weeks but this is the user interface in which we’ll integrate
**point at the title and the period pills in the top right**


Say: "I'll change the period and everything on the page recomputes."
Do: Click 7D, then 90D, then back to 30D.
Show code: DeductionsPage.tsx:31-38 and useDeductions.ts:13-16
const period = usePeriodStore((s) => s.period)
...
const { data, loading, error, truncated, refetch } = useDeductions(period)


query Deductions($from: Date!, $to: Date!, $after: String) {
  transactions(first: 30, after: $after, from: $from, to: $to) {
Say: "The period lives in a small Zustand store. One GraphQL query returns each transaction with its newest deduction finding. The server takes the owner from the JWT, so the page never sends a user id."
Optional, if there's time: useDeductions.ts:7-12 and :46. The server caps query cost at 500, so the hook walks the cursor 30 rows at a time, up to MAX_ROWS = 600. That way totals are never computed from a partial list.

0:30–1:15 · KPI row and Deductions by Category
Do: Hover over the three KPI cards, then point at the category table.
Say: "Three numbers. Deductible amount is the total write-off. Projected tax savings is that total times the marginal rate from the user's profile, and the hint under it shows the arithmetic. Needs Review is the count of items waiting on a human. Below that, the same rows are grouped by category, with a Source badge: Auto-identified, Mixed use, or Manual."
Show code: deductions.ts:105-114
export function kpis(rows: DecisionRow[], marginalRate: Scaled): Kpis {
  const deductibleTotal = rows.reduce((sum, r) => sum + r.deductible, 0n)
  return {
    deductibleTotal,
    transactionCount: rows.filter((r) => r.deductible > 0n).length,
    taxSavings: percentOf(deductibleTotal, marginalRate),
    needsReviewCount: rows.filter((r) => r.needsReview).length,
  }
}
Say: "The 0n literals are BigInts, which is deliberate. Money here is never a float."
Show code: money.ts:3-9 and :21-24
 * Exact decimal math for money, with no floats. A value is a bigint scaled by 10^6 ...
export type Scaled = bigint
const SCALE = 1_000_000n
...
export function percentOf(amount: Scaled, percent: Scaled): Scaled {
  return (amount * percent) / (100n * SCALE)
}
Say: "Amounts are scaled integers, so sums and the rate multiplication are exact. Rounding to cents happens only when we display."
Then, in one line: marginalRate.ts:14-15 is the 24% default. If a profile has no rate, the page says so in a note instead of silently guessing.

1:15–1:50 · Needs Review queue and the Decisions table
Do: Point at the queue on the right, then scroll to the Deduction Decisions table. Point at the amber left border, the confidence bars and the badges.
Say: "Here is the human-in-the-loop part. Anything below 80% confidence lands in this queue, sorted worst first, so the riskiest decision is on top. The table below shows every decision with a confidence bar and a status badge. Amber rows are the ones waiting on a person. Manual entries show 'Manual' because we never invent a confidence score for something the user typed."
Show code: config/deductions.ts:9 and :18-22
export const CONFIDENCE_THRESHOLD = 80

export function isNeedsReview(decision: Decision, confidence: number | null): boolean {
  if (decision === 'USER_ENTERED' || decision === 'USER_CONFIRMED' || decision === 'PERSONAL')
    return false
  return decision === 'NEEDS_REVIEW' || (confidence !== null && confidence < CONFIDENCE_THRESHOLD)
}
Say: "One constant, 80, drives the queue, the badges, the bar colours and the review panel. The rule is also enforced in the database."



1:50–2:35 · Business-use slider
Do: In the table, find Travel Vendor (60%). Drag its slider to 80% and watch the Deductible cell, the KPI cards and the category totals move while you drag. Release. Watch the Needs Review count drop and the badge change to "User confirmed".
Say: "For mixed-use expenses like a trip that's partly personal, the user can tell us the real business share. While I drag, it's only a preview. Deductible, the KPIs and the category totals all recompute live, and nothing has been saved. Only when I let go does it save, once."
Show code 1: BusinessUseSlider.tsx:27-31 and :84-88
 * Business use as an inline slider. Moving it only previews ... the percentage is saved once, on release.
...
onChange={(e) => { if (!saving) onPreview(transactionId, Number(e.target.value)) }}
onPointerDown={begin}
onPointerUp={onPointerUp}
Say: "onChange only reports a preview. The save happens on pointer up. Keyboard users get the same behaviour through a 600 ms debounce, so one adjustment is one audit row."


Show code 3, the server-side guard: DeductionDecisionService.java:65-80
@Transactional
public DeductionFindingDto setBusinessUse(String ownerId, String transactionId, BigDecimal businessUsePct) {
    if (businessUsePct == null || businessUsePct.signum() < 0 || businessUsePct.compareTo(BigDecimal.valueOf(100)) > 0 ...
    boolean adjustable = (current.getDecision() == FindingDecision.NEEDS_REVIEW
            || current.getDecision() == FindingDecision.USER_CONFIRMED)
            && !FIXED_BUSINESS_USE_CATEGORIES.contains(current.getCategory().getName());
Say: "The client only sends a percentage. The server computes the dollar amount and re-checks eligibility, so a tampered request can't change a meal's fixed 50% or a personal row."

2:35–3:35 · Review panel: summary, Explain, Ask
Do: Click Review on Professional Services Vendor. The slide-over opens. Point at the three summary cards, then click Explain this decision and let it stream. Then click Ask ExpenseFlow with the pre-filled question.
Say: "Clicking Review opens one shared panel. It loads its own data by transaction id, so any page can host it. Top: the recommendation, the deductible amount and the confidence. Explain streams a plain-English reason, token by token. Ask lets the user question the decision in their own words, and the answer is grounded in the saved explanation."
Show code 1: DeductionsTable.tsx:134-141 and DeductionReviewPanelProvider.tsx:44-57
<button type="button" onClick={() => open(r.id)} aria-label={`${badge.action} ${r.merchant}`}>


const open = useCallback((id: string, options?: OpenOptions) => {
  ...
  setTransactionId(id)
}, [])
Say: "The table owns the button and its label. The provider is mounted once for the whole app, and it remembers which element had focus so closing the panel returns it there."
Show code 2, streaming: useExplainStream.ts:111-125
const onText = (piece: string) => {
  if (signal.aborted) return
  stream.buffer += piece
  stream.frame ??= requestAnimationFrame(() => { stream.frame = null; flush(stream) })
}
Say: "Tokens collect in a buffer and flush at most once per animation frame, so the UI re-renders per frame, not per token. Switching transactions aborts the old stream."


Say: "Today the model behind Explain is a mock provider. Real agent outputs and citations are future work, and the panel is already built for them."



3:35–4:35 · Confirm, Mark personal, and the cache
Do: With the panel still open on Professional Services, click Confirm deduction. 
Say: "Confirm keeps the current percentage and marks it as the user's decision.


Do: Close the panel, open Advertising Vendor and click Mark personal. 
Say: "Mark personal sets business use to zero. Notice the page behind the panel updated with no reload and no refetch."


Show code 1, why it updates: deductionDecisions.ts:96-111
 * Puts the saved finding first on the transaction in the cache. The API returns findings newest
 * first and every host reads the first one ...
function prependFinding(cache, transactionId, finding) {
  cache.modify({
    id: cache.identify({ __typename: 'Transaction', id: transactionId }),
    fields: { deductionFindings(existing = [], { toReference }) {
        const ref = toReference(finding)
        return ref ? [ref, ...existing] : existing } },
Say: "The mutation returns the new finding. We put it at the front of that transaction's history in the Apollo cache, and the KPIs, queue and table all re-render from the same cache."



0:00–0:10 · The idea
Say: "The ticket asked for one set of rules that behaves the same on my laptop and in CI, so problems get caught before code reaches dev. There are four gates: lint, typecheck, test coverage and build. All four run locally with the same commands CI uses."
Show code: package.json:10-16


Say: "These scripts are the whole interface. CI doesn't have its own rules, it just calls these same commands."

0:10–0:30 · Linting
Show code 1: eslint.config.js:10-25


Say: "This is an ESLint flat config. It combines @typescript-eslint in its strictest type-aware mode, the React and React Hooks rules, and jsx-a11y for accessibility. The strict mode catches real bugs: unsafe any, un-awaited promises, conditions that can never be false. And --max-warnings 0 means even a warning fails the build, so nothing sits in the 'we'll fix it later' pile."



0:30–0:40 · Strict TypeScript and Prettier
Show code: tsconfig.app.json:19-25


Say: "That's the 'strict TypeScript' requirement. tsc -b, our typecheck step, fails on unused variables, implicit any and similar. Formatting is handled separately by Prettier, with no semicolons, single quotes and a 100-column width, set in .prettierrc."

0:40–0:50 · Coverage threshold
Show code: vite.config.ts:17-37
// SCRUM-158: `npm run test:coverage` fails below 70% of lines in these paths.
coverage: {
  provider: 'v8',
  include: [
    'src/api/**',
    'src/auth/**',
    'src/components/**',
    'src/layouts/MobileNav.tsx',
    'src/pages/**',
  ],
  exclude: [
    '**/*.test.{ts,tsx}',
    'src/components/deduction-review/panelFixtures.ts',
    'src/components/deduction-review/panelTestUtils.tsx',
  ],
  reporter: ['text', 'html', 'json-summary'],
  thresholds: { lines: 70 },
},
Say: "For our coverage, we include api, auth, components, the mobile nav and pages, with test files excluded. We also exclude two test-only helper files that live beside the code. thresholds: { lines: 70 } is the gate. If line coverage in those folders falls under 70%, the test command exits non-zero and CI goes red. The json-summary reporter writes a machine-readable file the CI report reads."

0:50–1:00 · How CI wires it together
Show code: frontend-ci.yaml:3-9 and :43-57


Say: "On every pull request into dev or main that touches frontend/, GitHub Actions installs dependencies and runs lint, typecheck, coverage and build in that order. If any step fails the PR can't be merged green. It then builds the base branch too and posts one sticky comment on the PR with a pass/fail table, coverage compared with base, and bundle size compared with base."


