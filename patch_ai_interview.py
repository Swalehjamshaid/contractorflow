from pathlib import Path
p=Path('/mnt/data/cf_fix_work/app.py')
s=p.read_text()
start=s.index("@app.post('/projects/{pid}/ai-plan/questions')")
answer=s.index("@app.post('/projects/{pid}/ai-plan/answer')", start)
generate=s.index("@app.post('/projects/{pid}/ai-plan/generate')", answer)
new_start='''@app.post('/projects/{pid}/ai-plan/questions')
def start_project_ai_interview(pid: int, request: Request, task_name: str = Form(...),
                               project_scope: str = Form(''), s: Session = Depends(db)):
    """Start a truly conversational, one-question-at-a-time Groq project interview."""
    u = require_user(request, s)
    if u.role not in ['owner_admin', 'operations_manager', 'project_manager']:
        raise HTTPException(403, 'Not permitted')
    p = project_for(s, u, pid)
    task_name = task_name.strip()[:200]
    if not task_name:
        request.session['notice'] = 'Please describe the main project task first.'
        return RedirectResponse(f'/projects/{pid}#ai-task-planner', 303)
    prompt = f"""You are ContractorFlow's friendly construction project interviewer.
Project: {p.name}. Client: {p.client or 'Not provided'}. Location: {p.address or 'Not provided'}.
Main task/scope: {task_name}. Details already supplied: {project_scope[:5000]}.
Ask exactly ONE concise, useful first question. Start by understanding the scope and dimensions. Do not ask for information already supplied. Use plain language and one question only. Later you will interview the owner about EVERY main task and subtask, vendor assignment, actual vendor company/contact, quote or contract amount, materials/labour responsibility, planned start, duration and deadline, dependencies, inspections and acceptance criteria. Never invent vendor details, prices or dates. If vendor not chosen, record that as not selected. Consider relevant local permits and safety, but ask jurisdiction where needed. Return ONLY JSON: {{"question":"...","hint":"why this matters, in one short sentence"}}"""
    try:
        raw, model = _groq_chat_completion([
            {'role':'system','content':'Return valid JSON only. Ask exactly one friendly question.'},
            {'role':'user','content':prompt}], max_tokens=700, temperature=0.2)
        data = json.loads(re.sub(r'^```(?:json)?\\s*|\\s*```$', '', raw.strip(), flags=re.I))
        question = str(data.get('question', '')).strip()[:500]
        if not question:
            raise ValueError('Groq did not return a question. Please try again.')
        request.session[f'ai_interview_{pid}'] = {
            'task_name': task_name, 'project_scope': project_scope[:5000],
            'questions': [{'question': question, 'hint': str(data.get('hint','')).strip()[:250]}],
            'answers': [], 'current_index': 0, 'model': model
        }
        request.session['notice'] = 'Groq is ready. Answer each question and it will choose the next one based on your response.'
    except Exception as exc:
        logger.exception('Groq project interview failed for project %s', pid)
        request.session.pop(f'ai_interview_{pid}', None)
        request.session['notice'] = f'Groq could not start the interview: {str(exc)[:260]}. Check GROQ_API_KEY and GROQ_MODEL in Railway Variables, then try again.'
    return RedirectResponse(f'/projects/{pid}#ai-task-planner', 303)


'''
new_answer='''@app.post('/projects/{pid}/ai-plan/answer')
def answer_project_ai_interview(pid: int, request: Request, answer: str = Form(''), s: Session = Depends(db)):
    """Save one answer, then ask Groq to choose the next relevant question dynamically."""
    u = require_user(request, s)
    if u.role not in ['owner_admin', 'operations_manager', 'project_manager']:
        raise HTTPException(403, 'Not permitted')
    p = project_for(s, u, pid)
    key = f'ai_interview_{pid}'
    interview = request.session.get(key)
    if not interview:
        request.session['notice'] = 'The AI interview has not started. Enter the main task and start Groq setup.'
        return RedirectResponse(f'/projects/{pid}#ai-task-planner', 303)
    questions = list(interview.get('questions') or [])
    index = int(interview.get('current_index', 0))
    answers = list(interview.get('answers') or [])
    if index >= len(questions):
        return RedirectResponse(f'/projects/{pid}#ai-task-planner', 303)
    value = answer.strip()[:5000]
    if not value:
        request.session['notice'] = 'Please answer the question, or type “Not sure yet”.'
        return RedirectResponse(f'/projects/{pid}#ai-task-planner', 303)
    answers.append({'question': questions[index]['question'], 'answer': value})
    interview['answers'] = answers
    # Ask Groq to decide what is still missing. This makes the interview adaptive,
    # instead of presenting a fixed questionnaire that ignores previous answers.
    followup_prompt = f"""You are interviewing a project owner for ContractorFlow.
Project: {p.name}. Main scope: {interview.get('task_name','')}. Initial details: {interview.get('project_scope','')}.
Conversation so far (question and owner answer): {json.dumps(answers, ensure_ascii=False)}.
Decide whether you have enough information to create a complete, practical work breakdown for this scope.
Before declaring done, make sure the plan can define all relevant stages and EACH actionable task/subtask, task sequence/dependencies, estimated duration and dates or clearly marked dates-to-confirm, labour/material/equipment needs, and vendor allocation per task. Ask for actual vendor/company name, contact person and phone/email, agreed amount, start date, completion date and working days where available. Never invent missing names, contact details, costs or dates; ask one question at a time. If vendor not selected, allow owner to say not selected. Ask follow-up questions about each important task when details are missing. Avoid repeating questions already answered. Keep questions relevant to this exact project and do not ask irrelevant construction questions.
If important details remain, return {{"done":false,"question":"one next question only","hint":"short reason"}}.
If enough details are collected to draft the full task plan, return {{"done":true,"question":"","hint":""}}.
Return ONLY valid JSON."""
    try:
        raw, model = _groq_chat_completion([
            {'role':'system','content':'You are an adaptive project interviewer. Return valid JSON only and ask at most one question.'},
            {'role':'user','content':followup_prompt}], max_tokens=900, temperature=0.15)
        data = json.loads(re.sub(r'^```(?:json)?\\s*|\\s*```$', '', raw.strip(), flags=re.I))
        if bool(data.get('done')):
            interview['current_index'] = len(questions)
            interview['ready_for_plan'] = True
            request.session[key] = interview
            request.session['notice'] = 'Groq has enough information to prepare the full task-by-task plan. Review and generate the draft.'
        else:
            next_question = str(data.get('question', '')).strip()[:500]
            if not next_question:
                raise ValueError('Groq did not return the next question. Please submit your answer again.')
            if len(questions) >= 30:
                interview['current_index'] = len(questions)
                interview['ready_for_plan'] = True
                request.session[key] = interview
                request.session['notice'] = 'The interview reached its question limit. Groq can now prepare a draft and list remaining unknowns for your review.'
            else:
                questions.append({'question': next_question, 'hint': str(data.get('hint','')).strip()[:250]})
                interview['questions'] = questions
                interview['current_index'] = len(answers)
                interview['ready_for_plan'] = False
                request.session[key] = interview
                request.session['notice'] = 'Answer saved. Groq selected the next question based on your answer.'
    except Exception as exc:
        # Keep the answer and current question in session so a transient API error
        # does not lose the owner's work. Retry by submitting the same answer.
        interview['answers'] = answers[:-1]
        interview['current_index'] = index
        request.session[key] = interview
        request.session['notice'] = f'Groq could not prepare the next question: {str(exc)[:240]}. Your previous answers are preserved; please try again.'
        logger.exception('Groq follow-up question failed for project %s', pid)
    return RedirectResponse(f'/projects/{pid}#ai-task-planner', 303)


'''
s=s[:start]+new_start+new_answer+s[generate:]
# expose one-time session notice on project page
old="""    return page(request, 'project_detail.html', user=u, project=p, tasks=tasks,"""
new="""    ai_notice = request.session.pop('notice', None)
    return page(request, 'project_detail.html', user=u, project=p, ai_notice=ai_notice, tasks=tasks,"""
if old not in s: raise SystemExit('project detail return pattern missing')
s=s.replace(old,new,1)
p.write_text(s)

# Show the status/error message prominently and clarify dynamic AI flow.
t=Path('/mnt/data/cf_fix_work/templates/project_detail.html')
h=t.read_text()
h=h.replace('One simple AI setup — Groq plans every stage', 'Groq interviews you and plans every task')
h=h.replace('Describe the complete project once. Groq asks the missing questions, builds the stages and tasks, and captures vendor names, contacts and timelines where you provide them. Approve each stage to save it and automatically show it in Project Line.', 'Start with the main task. Groq asks one question, uses your answer to choose the next question, and continues until it has enough information to plan every task and subtask. It collects real vendor details, contract amounts and task timelines. Review and approve the plan before it is saved to Project Line.')
h=h.replace('✦ Start simple AI project setup', '✦ Start Groq interview')
h=h.replace('Groq asks one question at a time. Your answers are saved as you go. If you do not know an answer, type “Not sure yet”.', 'Groq chooses every next question from your previous answers. It will ask about each relevant task, vendor, cost and timeline. If you do not know an answer, type “Not sure yet”.')
# add status message immediately inside planner section
needle='<section class="surface-card" id="ai-task-planner" style="margin:22px 0">\n'
replacement=needle+' {% if ai_notice %}<div class="notice" role="status" style="margin:12px 0;padding:12px;border-radius:10px">{{ ai_notice }}</div>{% endif %}\n'
if needle not in h: raise SystemExit('template section needle missing')
h=h.replace(needle,replacement,1)
t.write_text(h)
