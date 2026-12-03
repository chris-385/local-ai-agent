"""Shared UI helpers: active profile, profile form, plans, and entry management."""
import math
from datetime import date
from pathlib import Path
import uuid

import altair as alt
import pandas as pd
import streamlit as st
import fitness_core as core

TRAINING_PROMPT = ('Create a personalized weekly training plan. Consider the training days, time, equipment, experience, and limitations in the profile. '
    'For each session, include exercises, sets, reps, rest periods, and alternatives. Add a warm-up, rest days, and cautious progression. Do not prescribe rehabilitation.')
NUTRITION_PROMPT = ('Create a personalized 7-day meal plan with portions in grams, estimated calories, protein, carbohydrates, and fat for each meal and daily totals. '
    'Include a shopping list and alternatives. Strictly follow allergies, dietary preferences, and self-defined nutrition targets. '
    'Explain assumptions, do not invent profile data, and avoid aggressive deficits or therapeutic diets.')

GOALS = ['Build muscle', 'Improve fitness', 'Lose weight']
LEVELS = ['Beginner', 'Advanced']
# Profiles saved by the original German version.
GOAL_NAMES = {'Muskelaufbau': 'Build muscle', 'Fitter werden': 'Improve fitness', 'Gewicht reduzieren': 'Lose weight'}
LEVEL_NAMES = {'Anfänger': 'Beginner', 'Fortgeschritten': 'Advanced'}


# ---------- Active profile and profile-scoped storage ----------

def owner():
    """Identifier of the profile whose data is currently shown."""
    return st.session_state.get('pending_profile_id') or st.session_state.get('profile_id') or core.DEFAULT_OWNER


def data(kind):
    return core.records(kind, owner())


def add(kind, day, payload):
    return core.save(kind, day, payload, owner())


def profile():
    return core.profiles().get(owner())


def profile_label(p):
    return (p or {}).get('name') or 'My profile'


def switch_profile(profile_id):
    """Activate a profile and drop session state that belongs to the previous one.

    The sidebar selector applies the change on the next run, because a widget's
    value cannot be changed after it was drawn in the current run.
    """
    st.session_state['pending_profile_id'] = profile_id
    reset_profile_session()


def reset_profile_session():
    st.session_state['fitness_chat'] = []
    st.session_state['coach_actions'] = {}
    st.session_state.pop('meal_draft', None)


def ai_context(include_targets=True):
    """Profile plus the latest weight and targets, as sent to the AI."""
    context = dict(profile() or {})
    weights = data('weight')
    if weights:
        context['Current weight (kg)'] = weights[-1]['kg']
    targets = data('nutrition_targets')
    if include_targets and targets:
        context['Self-defined nutrition targets'] = {k: v for k, v in targets[-1].items() if k not in ('id', 'day')}
    return context


# ---------- Small UI building blocks ----------

def apply_global_styles():
    """Load the small interaction layer used for motion and mobile polish."""
    st.html(Path(__file__).with_name('assets') / 'fitness.css')


def page_header(title, subtitle, icon):
    """Render a compact app header with one clear level of hierarchy."""
    with st.container(key='page_intro', gap='xxsmall'):
        st.title(title, icon=icon, anchor=False)
        st.caption(subtitle)


def mobile_navigation():
    """Persistent mobile tab bar; hidden by CSS on larger screens."""
    with st.container(horizontal=True, horizontal_alignment='distribute', gap=None, key='mobile_nav'):
        st.page_link('fitness_pages/overview.py', label='Diary', icon=':material/today:')
        st.page_link('fitness_pages/nutrition.py', label='Food', icon=':material/restaurant:')
        st.page_link('fitness_pages/training.py', label='Training', icon=':material/fitness_center:')
        st.page_link('fitness_pages/coach.py', label='Coach', icon=':material/auto_awesome:')


def nutrition_summary_card(totals, target, activity_minutes=0, key='daily_energy_card'):
    """YAZIO-inspired daily energy ring with compact macro progress."""
    eaten = max(0.0, float(totals.get('kcal') or 0))
    goal = max(0.0, float(target.get('kcal') or 0))
    if goal:
        balance = goal - eaten
        ring_value = abs(balance)
        ring_label = 'remaining' if balance >= 0 else 'over'
        progress = min(100.0, eaten / goal * 100)
        goal_label = f'{goal:.0f}'
    else:
        ring_value = eaten
        ring_label = 'eaten · set a target'
        progress = 0.0
        goal_label = '–'

    macro_config = [
        ('carbs', 'Carbs', '#0BAA76'),
        ('protein', 'Protein', '#6A5AE0'),
        ('fat', 'Fat', '#FF8A65'),
    ]
    macro_rows = []
    for macro, label, color in macro_config:
        value = max(0.0, float(totals.get(macro) or 0))
        macro_goal = max(0.0, float(target.get(macro) or 0))
        macro_progress = min(100.0, value / macro_goal * 100) if macro_goal else 0.0
        value_label = f'{value:.0f} / {macro_goal:.0f} g' if macro_goal else f'{value:.0f} g'
        macro_rows.append(
            f'<div class="macro-item"><div class="macro-label"><span>{label}</span><strong>{value_label}</strong></div>'
            f'<div class="macro-track"><span style="width:{macro_progress:.1f}%;background:{color}"></span></div></div>'
        )

    with st.container(key=key):
        st.html(
            f'<div class="energy-summary" aria-label="Daily nutrition summary">'
            f'<div class="energy-ring" style="--energy-progress:{progress:.1f}%">'
            f'<div class="energy-ring-core"><strong>{ring_value:.0f}</strong><span>kcal {ring_label}</span></div></div>'
            f'<div class="energy-copy"><span class="energy-kicker">Daily balance</span><h3>Stay on track</h3>'
            f'<div class="energy-facts"><div><strong>{eaten:.0f}</strong><span>eaten</span></div>'
            f'<div><strong>{goal_label}</strong><span>target</span></div>'
            f'<div><strong>{int(activity_minutes)}</strong><span>active min</span></div></div></div>'
            f'<div class="macro-list">{"".join(macro_rows)}</div></div>'
        )


def meal_diary_card(entries, title='Today’s meals', key='meal_diary_card', add_link=True):
    """Render meals as a touch-friendly diary list instead of a dense table."""
    with st.container(key=key):
        with st.container(horizontal=True, vertical_alignment='center'):
            st.subheader(title, icon=':material/restaurant_menu:', anchor=False)
            st.space('stretch')
            if add_link:
                st.page_link('fitness_pages/nutrition.py', label='Add meal', icon=':material/add:')
        if not entries:
            st.caption('Nothing logged yet. Add your first meal when you are ready.')
            return
        for index, meal in enumerate(entries):
            with st.container(horizontal=True, vertical_alignment='center', gap='small', key=f'{key}_row_{index}'):
                st.markdown(':material/restaurant:')
                with st.container(width='stretch', gap=None):
                    st.markdown(f"**{meal.get('name', 'Meal')}**")
                    st.caption(
                        f"{float(meal.get('protein', 0)):.0f} g protein · "
                        f"{float(meal.get('carbs', 0)):.0f} g carbs · {float(meal.get('fat', 0)):.0f} g fat"
                    )
                st.markdown(f"**{float(meal.get('kcal', 0)):.0f} kcal**")
                if st.button(
                    'Remove', icon=':material/delete:', type='tertiary',
                    key=f"{key}_delete_{meal['id']}", help='Remove this meal',
                ):
                    delete_entry('meal', meal['id'], 'Meal removed.')


def weight_axis_domain(values):
    """Return a stable, readable y-axis range without flattening small changes."""
    cleaned = []
    for value in values:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            cleaned.append(number)
    if not cleaned:
        return 0.0, 1.0
    low, high = min(cleaned), max(cleaned)
    observed_span = high - low
    visible_span = max(3.0, observed_span * 1.4)
    center = (low + high) / 2
    return round(center - visible_span / 2, 2), round(center + visible_span / 2, 2)


def weight_progress_chart(records, target=None):
    """Render a focused weight chart with a predictable scale and useful tooltips."""
    frame = pd.DataFrame(records)
    if frame.empty or 'day' not in frame or 'kg' not in frame:
        return
    frame = frame[['day', 'kg']].copy()
    frame['Date'] = pd.to_datetime(frame['day'], errors='coerce')
    frame['Weight'] = pd.to_numeric(frame['kg'], errors='coerce')
    frame = frame.dropna(subset=['Date', 'Weight']).groupby('Date', as_index=False)['Weight'].last().sort_values('Date')
    if frame.empty:
        return

    axis_min, axis_max = weight_axis_domain(frame['Weight'])
    y_scale = alt.Scale(domain=[axis_min, axis_max], zero=False, nice=False)
    base = alt.Chart(frame).encode(
        x=alt.X('Date:T', title=None, axis=alt.Axis(format='%d %b', labelAngle=0, tickCount=5)),
        y=alt.Y('Weight:Q', title='kg', scale=y_scale, axis=alt.Axis(format='.1f', tickCount=5)),
        tooltip=[alt.Tooltip('Date:T', title='Date', format='%d %b %Y'), alt.Tooltip('Weight:Q', title='Weight', format='.1f')],
    )
    area = base.mark_area(color='#0BAA76', opacity=0.14, interpolate='monotone')
    line = base.mark_line(color='#0BAA76', strokeWidth=4, interpolate='monotone', point=alt.OverlayMarkDef(filled=True, size=66))
    chart = area + line

    target_value = float(target) if target is not None else None
    target_is_visible = target_value is not None and axis_min <= target_value <= axis_max
    if target_is_visible:
        target_frame = pd.DataFrame({'Target': [target_value]})
        target_rule = alt.Chart(target_frame).mark_rule(color='#6A5AE0', strokeDash=[6, 5], strokeWidth=2).encode(
            y=alt.Y('Target:Q', scale=y_scale),
            tooltip=[alt.Tooltip('Target:Q', title='Target', format='.1f')],
        )
        chart += target_rule

    chart = chart.configure_view(strokeOpacity=0).configure_axis(
        gridColor='#E6E8EC', domain=False, tickColor='#D3D6DC', labelColor='#6B7078', titleColor='#6B7078',
    )
    st.altair_chart(chart, height=285, key='weight_progress_chart')
    if target_value is not None and not target_is_visible:
        st.caption(f':material/flag: Target: **{target_value:.1f} kg** · Kept outside the chart scale so your day-to-day trend stays readable.')


def exercise_progress_chart(records):
    """Render exercise loads without pinning the chart to zero."""
    frame = pd.DataFrame(records)
    if frame.empty or 'day' not in frame or 'load' not in frame:
        return
    frame = frame[['day', 'load']].copy()
    frame['Date'] = pd.to_datetime(frame['day'], errors='coerce')
    frame['Load'] = pd.to_numeric(frame['load'], errors='coerce')
    frame = frame.dropna(subset=['Date', 'Load']).groupby('Date', as_index=False)['Load'].max().sort_values('Date')
    if frame.empty:
        return

    axis_min, axis_max = weight_axis_domain(frame['Load'])
    if axis_min < 0:
        axis_min, axis_max = 0.0, max(3.0, axis_max)
    y_scale = alt.Scale(domain=[axis_min, axis_max], zero=False, nice=False)
    chart = alt.Chart(frame).mark_line(
        color='#0BAA76', strokeWidth=4, interpolate='monotone',
        point=alt.OverlayMarkDef(filled=True, fill='#6A5AE0', size=78),
    ).encode(
        x=alt.X('Date:T', title=None, axis=alt.Axis(format='%d %b', labelAngle=0, tickCount=4)),
        y=alt.Y('Load:Q', title='Max weight (kg)', scale=y_scale, axis=alt.Axis(format='.1f', tickCount=4)),
        tooltip=[alt.Tooltip('Date:T', title='Date', format='%d %b %Y'), alt.Tooltip('Load:Q', title='Max weight', format='.1f')],
    ).configure_view(strokeOpacity=0).configure_axis(
        gridColor='#E6E8EC', domain=False, tickColor='#D3D6DC', labelColor='#6B7078', titleColor='#6B7078',
    )
    st.altair_chart(chart, height=200, key='exercise_progress_chart')


def weekly_training_data(records, weeks=6, today=None):
    """Return a stable rolling weekly series so sparse data never becomes one huge bar."""
    current_day = pd.Timestamp(today or date.today()).normalize()
    current_start = current_day - pd.Timedelta(days=current_day.weekday())
    starts = pd.date_range(end=current_start, periods=weeks, freq='7D')
    result = pd.DataFrame({'Week start': starts})

    frame = pd.DataFrame(records)
    if not frame.empty and {'day', 'minutes'}.issubset(frame.columns):
        frame['Date'] = pd.to_datetime(frame['day'], errors='coerce')
        frame['Minutes'] = pd.to_numeric(frame['minutes'], errors='coerce').fillna(0)
        frame = frame.dropna(subset=['Date'])
        frame['Week start'] = frame['Date'] - pd.to_timedelta(frame['Date'].dt.weekday, unit='D')
        totals = frame.groupby('Week start', as_index=False)['Minutes'].sum()
        result = result.merge(totals, on='Week start', how='left')
    else:
        result['Minutes'] = 0

    result['Minutes'] = result['Minutes'].fillna(0)
    result['Period'] = result['Week start'].dt.strftime('%d %b')
    result['Status'] = result['Week start'].eq(current_start).map({True: 'This week', False: 'Previous'})
    return result


def training_time_chart(records):
    """Render a compact six-week activity chart with readable labels on mobile."""
    frame = weekly_training_data(records)
    chart = alt.Chart(frame).mark_bar(
        size=30,
        cornerRadiusTopLeft=8,
        cornerRadiusTopRight=8,
    ).encode(
        x=alt.X(
            'Period:N', title=None, sort=list(frame['Period']),
            axis=alt.Axis(labelAngle=0, labelPadding=10, tickSize=0),
        ),
        y=alt.Y(
            'Minutes:Q', title=None,
            scale=alt.Scale(domain=[0, max(30, float(frame['Minutes'].max()) * 1.15)]),
            axis=alt.Axis(tickCount=4, grid=True),
        ),
        color=alt.Color(
            'Status:N', legend=None,
            scale=alt.Scale(domain=['Previous', 'This week'], range=['#7ED9BB', '#6A5AE0']),
        ),
        tooltip=[
            alt.Tooltip('Week start:T', title='Week', format='%d %b %Y'),
            alt.Tooltip('Minutes:Q', title='Minutes', format='.0f'),
        ],
    ).configure_view(strokeOpacity=0).configure_axis(
        gridColor='#E9ECEF', gridOpacity=.8, domain=False, tickColor='transparent',
        labelColor='#6B7078', titleColor='#6B7078',
    )
    st.altair_chart(chart, height=245, key='training_time_chart')


def delete_entry(kind, record_id, message='Entry removed.'):
    """Delete one record and any exercise rows belonging to a removed workout."""
    if kind == 'workout':
        for exercise in data('exercise'):
            if exercise.get('workout_id') == record_id:
                core.delete(exercise['id'])
    core.delete(record_id)
    notify(message)


def compact_entry_list(entries, kind, key, limit=5, empty='No entries yet.'):
    """Show recent records with a visible, one-click remove action."""
    if not entries:
        st.caption(empty)
        return

    for entry in entries[-limit:][::-1]:
        with st.container(
            horizontal=True, vertical_alignment='center', gap='small',
            key=f"{key}_row_{entry['id']}",
        ):
            if kind == 'weight':
                icon, title = ':material/monitor_weight:', f"{float(entry.get('kg', 0)):.1f} kg"
                detail = entry['day']
            elif kind == 'workout':
                icon, title = ':material/fitness_center:', entry.get('name', 'Workout')
                detail = f"{entry['day']} · {int(entry.get('minutes', 0))} min"
            else:
                icon, title = ':material/exercise:', entry.get('name', 'Exercise')
                load = f" · {float(entry.get('load', 0)):.1f} kg" if entry.get('load') is not None else ''
                detail = f"{entry['day']} · {int(entry.get('sets', 0))} × {int(entry.get('reps', 0))}{load}"
            st.markdown(icon)
            with st.container(width='stretch', gap=None):
                st.markdown(f'**{title}**')
                st.caption(detail)
            if st.button(
                'Remove', icon=':material/delete:', type='tertiary',
                key=f"{key}_delete_{entry['id']}", help=f'Remove {title}',
            ):
                delete_entry(kind, entry['id'])


def flash():
    message = st.session_state.pop('fitness_flash', None)
    if message:
        st.toast(message, icon=':material/check_circle:')


def notify(message):
    st.session_state['fitness_flash'] = message
    st.rerun()


def require_profile():
    """Stop the page with a friendly hint when no profile exists yet."""
    if profile():
        return
    with st.container(border=True):
        st.markdown('**Create your profile first** so FitCoach can personalize everything for you.')
        st.page_link('fitness_pages/overview.py', label='Go to Home', icon=':material/arrow_forward:')


def profile_form(existing=None, profile_id=None, key='profile'):
    """Profile form with the essentials up front and optional details tucked away."""
    d = existing or {}
    with st.form(key):
        name = st.text_input('Name', d.get('name', ''), placeholder='e.g. Alex')
        current_goal = GOAL_NAMES.get(d.get('goal'), d.get('goal') or 'Improve fitness')
        goal = st.segmented_control('Your goal', GOALS, default=current_goal if current_goal in GOALS else 'Improve fitness', width='stretch')
        body = st.columns(2)
        age = body[0].number_input('Age', 18, 90, int(d.get('age', 30)))
        height = body[1].number_input('Height (cm)', 120, 230, int(d.get('height', 175)))
        weight_row = st.columns(2)
        weight = weight_row[0].number_input('Weight (kg)', 35., 300., float(d.get('weight', 75.)))
        target = weight_row[1].number_input('Target weight (kg)', 35., 300., d.get('target_weight'), placeholder='Optional')
        training = st.columns(3)
        current_level = LEVEL_NAMES.get(d.get('level'), d.get('level') or 'Beginner')
        level = training[0].selectbox('Experience', LEVELS, index=LEVELS.index(current_level) if current_level in LEVELS else 0)
        days = training[1].number_input('Training days / week', 1, 6, int(d.get('days', 3)))
        minutes = training[2].number_input('Minutes / session', 20, 90, int(d.get('minutes', 45)), step=5)
        with st.expander('More details (optional)', icon=':material/tune:'):
            st.caption('Helps the AI Coach tailor plans to you.')
            goal_notes = st.text_area('What would you like to achieve?', d.get('goal_notes', ''), placeholder='e.g. train consistently and get stronger', height=80)
            more = st.columns(3)
            equipment = more[0].text_input('Equipment', d.get('equipment', 'Gym'))
            activity = more[1].text_input('Daily activity', d.get('activity', 'Mostly sedentary'))
            diet = more[2].text_input('Diet', d.get('diet', 'Omnivore'))
            allergies = st.text_input('Allergies and foods you avoid', d.get('allergies', ''))
            limitations = st.text_input('Injuries and limitations', d.get('limitations', ''))
        submitted = st.form_submit_button('Save profile', type='primary', icon=':material/save:', width='stretch')
    if submitted:
        if not name.strip():
            st.error('Please enter a name so you can find this profile again.')
            return
        target_id = profile_id or owner()
        core.save('profile', date.today(), dict(
            name=name.strip(), age=age, height=height, weight=weight, goal=goal or 'Improve fitness',
            target_weight=target, goal_notes=goal_notes, level=level, days=days, minutes=minutes,
            equipment=equipment, activity=activity, diet=diet, allergies=allergies, limitations=limitations,
        ), target_id)
        if target_id != owner():
            switch_profile(target_id)
        notify(f'Profile for {name.strip()} saved.')


@st.dialog('New profile', icon=':material/person_add:', width='large')
def new_profile_dialog():
    st.caption('Each profile has its own goals, plans, meals, and workouts.')
    profile_form(profile_id=uuid.uuid4().hex[:10], key='new_profile')


@st.dialog('Edit profile', icon=':material/edit:', width='large')
def edit_profile_dialog():
    profile_form(profile(), key='edit_profile')
    with st.container(border=True):
        st.markdown('**Delete profile**')
        st.caption('Removes this profile with all its plans, meals, workouts, and chats. This cannot be undone.')
        confirm = st.checkbox(f'Yes, delete {profile_label(profile())} and all its data', key='confirm_delete_profile')
        if st.button('Delete profile', icon=':material/delete:', disabled=not confirm, key='delete_profile'):
            delete_active_profile()
            notify('Profile deleted.')


def delete_active_profile():
    """Delete the active profile and its data, then switch to a remaining profile."""
    core.delete_owner(owner())
    remaining = list(core.profiles())
    if remaining:
        switch_profile(remaining[0])
    else:
        # No profile left: Home shows the onboarding form again.
        st.session_state.pop('pending_profile_id', None)
        st.session_state.pop('profile_id', None)
        reset_profile_session()


def request_dialog(name):
    """Open a dialog outside the sidebar; dialogs must not be called within st.sidebar."""
    st.session_state['open_dialog'] = name


def show_requested_dialog():
    name = st.session_state.pop('open_dialog', None)
    if name == 'new':
        new_profile_dialog()
    elif name == 'edit' and profile():
        edit_profile_dialog()


# ---------- Plans and entries ----------

def plan_panel(kind, instruction):
    p = profile()
    plan_name = 'training plan' if kind == 'training_plan' else 'meal plan'
    plans = data(kind)
    active = plans[-1] if plans else None
    if not p:
        require_profile()
        return
    with st.container(horizontal=True, vertical_alignment='center'):
        st.caption(f"Active since {active['day']}" if active else 'No active plan yet.')
        generate = st.button(
            f'Create new {plan_name}' if active else f'Create my {plan_name}', key='generate_' + kind,
            type='secondary' if active else 'primary', icon=':material/auto_awesome:', width='content',
        )
    if generate:
        try:
            with st.status('Creating your plan …', expanded=True) as status:
                content = st.write_stream(core.stream_coach(st.session_state['fitness_text_model'], ai_context(kind == 'nutrition_plan'), [], instruction, plan=True))
                status.update(label='Plan created', state='complete', expanded=False)
            if 'Response limit reached.' in content:
                st.warning('The draft is incomplete and was not saved. Ask the AI Coach for a shorter plan.')
            else:
                add(kind, date.today(), {'content': content, 'profile': p, 'source': 'generator'})
                notify('Your new plan is saved and active.')
        except Exception as exc:
            st.error(f'The plan could not be created: {exc}')
    if not active:
        st.info(f'Let FitCoach create a {plan_name} for you, or ask the AI Coach for one.', icon=':material/lightbulb:')
        return
    if active.get('profile') != p:
        st.caption(':material/info: Your profile changed since this plan was created – consider creating a new one.')
    with st.container(border=True):
        st.markdown(active['content'])
    with st.container(horizontal=True):
        st.download_button('Download', active['content'], file_name=kind + '.md', key='download_' + kind, icon=':material/download:', type='tertiary')
        if len(plans) > 1:
            with st.popover('Previous versions', icon=':material/history:', type='tertiary'):
                old = st.selectbox('Version', plans[:-1][::-1], format_func=lambda r: f"{r['day']} · #{r['id']}", key='history_' + kind)
                st.markdown(old['content'])


