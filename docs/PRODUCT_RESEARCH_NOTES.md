# Product research notes

Research sources reviewed on 2027-01-01:

- Procore project management: https://www.procore.com/en/project-management — field productivity, offline access, daily logs, RFIs, submittals, drawings, photos/videos, scheduling and financial visibility.
- Procore project financials: https://www.procore.com/project-financials — real-time budgets, forecasting, change events, change orders and labor cost visibility.
- JobTread job costing: https://www.jobtread.com/features/job-costing — job profitability, vendor billing, bill approvals, cost categories and PO reconciliation.
- JobTread estimating: https://www.jobtread.com/features/estimating — estimate templates, takeoff, cost catalog, proposals and e-signatures.
- Buildertrend communication: https://buildertrend.com/communication/ — connected messages, files, client portals and subcontractor collaboration.

Design response in this release: use common construction-software patterns (portfolio overview, project drill-down, operational navigation, financial cards, task and evidence sections) with an original ContractorFlow visual system. No competitor assets, source code, or exact screens are reproduced.

## US buyer-demand validation for the first release (reviewed 2027-01-02)

The first commercial release should focus on small and midsize US contractors, remodelers and specialty trades rather than attempting to ship every enterprise ERP module at once.

Signals from published buyer research:

- Software Advice's 2026 analysis of 8,200+ construction-software buyer conversations reports estimating as the top requested capability (72%) and project management close behind (68%); about three-quarters wanted both in one platform. The analysis says 55% of buyers were small businesses and most generated under $5M revenue with five or fewer users. Source: https://www.softwareadvice.com/resources/construction-software-buyer-insights/
- Construction Briefing's December 2025 coverage of a survey of 683 US construction professionals reports material cost fluctuations (35%), finding qualified labour (30%) and cash flow management (24%) among top operational pressures; estimating/pricing and scheduling/project management were also leading skills gaps. Source: https://www.constructionbriefing.com/news/tech-adoption-rises-as-us-contractors-face-labour-and-cost-pressures/8105401.article
- A 2026 commercial-contractor report from ServiceTitan describes fragmented software stacks and identifies cost estimation/budgeting, bid management and planning/scheduling as leading AI use cases. Source: https://www.servicetitan.com/blog/commercial-contractors-industry-report
- AGC/Sage research reports broad use of cloud project management and mobile daily field reports, with mobile time tracking and access to project information among planned uses. Source: https://www.sage.com/en-us/blog/construction-hiring-and-business-outlook/

These are directional buyer-intent and industry survey signals, not a guarantee of product-market fit or proof that customers will pay for ContractorFlow. Validate willingness to pay through interviews, pilot users, retention and conversion data.

## Product decision: win one connected workflow first

Initial target customer:
- US residential remodeler, small general contractor or specialty trade contractor.
- Roughly 2–25 office/field users; small teams can start with fewer.
- Manages several active jobs and currently relies on spreadsheets, email, text messages and accounting software.
- Needs to prepare estimates quickly, send professional proposals, control job costs and coordinate field work.

First-release differentiator:

**Estimate → BOQ → Proposal → Accepted scope → Project workspace → Tasks / field logs → Expenses / invoices / collections → Job profitability.**

The project workspace remains the single place for all job transactions. Customer and vendor directories can be company-wide, but project estimates, costs, documents, field entries and invoices are project-scoped.

Do not lead with a claim of a full construction ERP. Prioritize reliable estimating, clear proposal output, simple project execution, job-cost visibility and low-friction onboarding. Add purchase-order matching, timecards, schedule dependencies, accounting integrations and compliance workflows in later validated releases.
