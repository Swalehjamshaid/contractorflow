# ContractorFlow AI Project Delivery Planner — 2027-01-02

## What changed
- Expanded the Groq project interview to collect relevant project scope, dimensions, drawings, existing conditions, permits/inspections, acceptance criteria, dates, dependencies, materials, labor/trades, equipment, vendor responsibility, procurement lead times, budget, contingency, payment milestones, logistics, safety planning and closeout requirements.
- The AI work breakdown now requests a schedule offset (start/end day), duration, dependencies, milestone, permit/inspection checkpoint, procurement lead time, cost category, quantity, unit rate, estimated cost and suggested vendor trade for each subtask.
- AI subtask schedule and vendor-trade fields are persisted in `project_ai_plan_items`; a company/project-scoped additive schema repair adds the new columns on existing PostgreSQL deployments without dropping or resetting records.
- The project page displays dates, durations, dependencies, suggested vendor trade and the combined AI draft allowance total.
- Existing manual vendor assignment and explicit stage approval are retained. Approving a stage creates linked records in the existing Tasks register. Drafts do not silently become approved budgets or actual costs.

## User workflow
1. Open a project.
2. Enter the main project/work package description in **Groq AI Construction Planner**.
3. Let Groq ask tailored questions. Open and answer the questions one at a time in the expandable question panels; unknown answers may be left blank.
4. Generate the plan. Groq returns stages and subtasks with cost and schedule assumptions.
5. Review missing information and assumptions. Confirm project start/end dates and the proposed schedule.
6. Assign actual vendors/subcontractors manually after checking qualification, availability, quote and contract.
7. Approve each stage to create tasks. Continue recording actual costs, procurement, workforce, daily logs, invoices and payments in their project registers.

## Safety and accuracy
- AI output is a draft planning aid. It is not an engineering design, takeoff, supplier quote, guaranteed schedule, permit approval, legal advice, payroll or certified estimate.
- Do not use AI-generated rates as verified US construction costs. Validate quantities and rates against current local bids and cost data.
- State/city, adopted building code, zoning, permit authority, taxability, labor rules, insurance, licensing, OSHA obligations and inspection requirements vary. Confirm them with local authorities and qualified professionals.
- No vendor is automatically selected or contracted. A suggested trade is not a real vendor.
- Schedule dates are derived from the project start date and AI-proposed day offsets. If the project start date is blank or the model returns no offsets, the UI clearly shows dates as pending.
- Existing Brevo email verification, Groq gateway, login, project records, estimates, registers and other workflows are retained. No database reset is required.
- The project file storage is still local by default; configure durable storage before relying on long-term uploads on Railway.

## Verification
- `app.py` compiles successfully.
- `tests_all_links.py` passed in the available environment.
- The focused planner/workspace/estimate test scripts could not be run here because the execution environment lacks the `pwdlib` dependency. Install `requirements.txt` and run the listed test scripts in a clean environment before production deployment.
- No live Groq request, Brevo email, Railway deployment or production PostgreSQL migration was performed in this session.


## AI Project 360 control tower (2027-01-02)
- Added a project-scoped **AI Project 360** panel to the project workspace.
- An authorised manager can request a fresh Groq review of current project database records covering scope, tasks, work packages, budget/actual/committed cost fields, expenses, invoices, procurement/workforce registers, change orders, recent daily reports, AI plan dates/dependencies, and open AI alerts.
- Groq produces an evidence-led report covering project health, scope/contract alignment, schedule and dependencies, cost exposure, BOQ/change orders, procurement/vendor gaps, workforce/equipment, field progress, quality/inspection evidence, permits/safety/compliance questions, cash flow, risks and a next-seven-day action plan.
- Each generated review is saved in the additive `ai_project_reviews` table and the latest report appears in the project workspace. The report is a snapshot; refresh after records change.
- The review is advisory only. It cannot approve records, make payments, appoint vendors, certify compliance, or replace a licensed professional. The AI only sees the bounded, company/project-scoped snapshot prepared by the backend.


## Simple AI stage workflow and Project Line linking (2027-01-02)
- Simplified the planner wording so the user describes the full project once, answers Groq's focused questions, then reviews the generated stages. Questions explicitly cover real vendor company names, contact person, phone/email, agreed/quoted value where supplied, and stage start/finish dates. Groq is instructed never to invent a vendor or quote.
- Each AI stage now stores its real vendor name/contact (only if supplied), proposed stage date window and vendor contract value. Stage dates are derived from its dated subtasks.
- Approving a stage creates its linked Tasks records and automatically creates a matching WorkPackage in the existing Project Line. The AI stage stores the WorkPackage ID, so repeated approval cannot create duplicate line items. Previously approved stages without a Project Line link can be linked using the same button.
- Project Line displays the vendor, start/finish dates, stage status and progress, and marks the next uncompleted stage as **Next stage**. Updating a linked line item to In Progress or Complete synchronises its AI stage status and linked task statuses.
- The migration is additive: three nullable/defaulted columns are added to `project_ai_plan_items`; existing tables and records are not dropped or reset. Brevo and Groq integrations remain in place.
- AI planning is still a draft until a manager approves each stage. Vendor selection and contract values are not treated as verified unless supplied and reviewed by the user.
