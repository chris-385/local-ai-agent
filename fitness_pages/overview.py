from datetime import date, timedelta

import streamlit as st

from fitness_ui import (
    GOAL_NAMES,
    add,
    compact_entry_list,
    data,
    flash,
    meal_diary_card,
    notify,
    nutrition_summary_card,
    page_header,
    profile,
    profile_form,
    weight_progress_chart,
)

flash()
p = profile()

if not p:
    page_header('Welcome to FitCoach', 'Set up your profile and start building healthier routines.', ':material/waving_hand:')
    profile_form(key='first_profile')
    st.stop()

goal = GOAL_NAMES.get(p.get('goal'), p.get('goal'))
page_header(f"Hi, {p.get('name', 'there')}", f"{date.today():%A, %d %B} · {goal}", ':material/today:')

weights = data('weight')
meals = data('meal')
workouts = data('workout')
targets = data('nutrition_targets')
target = targets[-1] if targets else {}
today = date.today().isoformat()
week_start = (date.today() - timedelta(days=date.today().weekday())).isoformat()

current_weight = weights[-1]['kg'] if weights else p.get('weight')
today_meals = [meal for meal in meals if meal['day'] == today]
today_workouts = [workout for workout in workouts if workout['day'] == today]
this_week = [workout for workout in workouts if week_start <= workout['day'] <= today]
nutrition_total = {
    nutrient: sum(float(meal.get(nutrient, 0)) for meal in today_meals)
    for nutrient in ('kcal', 'protein', 'carbs', 'fat')
}
active_minutes_today = sum(int(workout.get('minutes', 0)) for workout in today_workouts)

nutrition_summary_card(nutrition_total, target, active_minutes_today)

with st.container(horizontal=True, key='quick_actions', gap='xsmall'):
    st.page_link('fitness_pages/nutrition.py', label='Add meal', icon=':material/add_circle:')
    with st.popover('Log weight', icon=':material/monitor_weight:', key='log_weight_popover'):
        with st.form('weight', border=False):
            day = st.date_input('Date', date.today(), max_value=date.today())
            kg = st.number_input('Weight (kg)', 35., 300., float(current_weight or 75.), step=0.1)
            if st.form_submit_button('Save weight', icon=':material/check:', type='primary', width='stretch'):
                add('weight', day, {'kg': kg})
                notify('Weight saved.')
    st.page_link('fitness_pages/training.py', label='Add workout', icon=':material/fitness_center:')

diary_col, habits_col = st.columns([1.55, 1], gap='small')

with diary_col:
    meal_diary_card(today_meals, key='home_meal_diary')

with habits_col.container(border=False, height='stretch', key='habits_card'):
    st.subheader('Health snapshot', icon=':material/favorite:', anchor=False)
    with st.container(horizontal=True, gap='xsmall', key='health_metrics'):
        st.metric(
            'Weight', f'{current_weight:.1f} kg' if current_weight else '–',
            f"{current_weight - weights[0]['kg']:+.1f} kg" if len(weights) > 1 else None,
            delta_color='inverse' if goal == 'Lose weight' else 'normal' if goal == 'Build muscle' else 'off',
        )
        st.metric('Today', f'{active_minutes_today} min', f'{len(today_workouts)} sessions', delta_color='off', delta_arrow='off')
        st.metric(
            'This week', f"{len(this_week)} / {p.get('days', 3)}",
            f"{sum(int(workout.get('minutes', 0)) for workout in this_week)} min",
            delta_color='off', delta_arrow='off',
        )

progress_col, plans_col = st.columns([1.7, 1], gap='small')

with progress_col.container(border=False, height='stretch', key='weight_card'):
    st.subheader('Weight trend', icon=':material/query_stats:', anchor=False)
    if weights:
        weight_progress_chart(weights, p.get('target_weight'))
        st.caption('Recent measurements')
        compact_entry_list(weights, 'weight', 'weight_history', limit=3)
    else:
        st.caption('Log your weight to start seeing a trend here.')

with plans_col.container(border=False, height='stretch', key='plans_card'):
    st.subheader('Your plans', icon=':material/event_note:', anchor=False)
    for kind, label, path, icon in [
        ('training_plan', 'Training plan', 'fitness_pages/training.py', ':material/fitness_center:'),
        ('nutrition_plan', 'Meal plan', 'fitness_pages/nutrition.py', ':material/restaurant:'),
    ]:
        plans = data(kind)
        with st.container(horizontal=True, vertical_alignment='center'):
            st.page_link(path, label=label, icon=icon)
            st.space('stretch')
            st.badge(f"Active since {plans[-1]['day']}" if plans else 'Not created', color='green' if plans else 'gray')
    st.caption('Plans stay optional and can be generated whenever you need structure.')

st.caption(':material/health_and_safety: For adults. Review AI suggestions and photo estimates before using them.')
