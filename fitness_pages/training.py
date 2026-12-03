from datetime import date, timedelta
import pandas as pd
import streamlit as st
from fitness_ui import (
    TRAINING_PROMPT,
    add,
    compact_entry_list,
    data,
    exercise_progress_chart,
    flash,
    notify,
    page_header,
    plan_panel,
    training_time_chart,
)

flash()
page_header('Training', 'Log your workouts, see your progress, and follow your plan.', ':material/fitness_center:')
view = st.segmented_control('Section', ['Log workout', 'Progress', 'Plan'], default='Log workout', key='training_view', label_visibility='collapsed', width='stretch')
workouts = data('workout')
exercises = data('exercise')

if view == 'Plan':
    plan_panel('training_plan', TRAINING_PROMPT)

elif view == 'Progress':
    week_start = date.today() - timedelta(days=date.today().weekday())
    this_week = [w for w in workouts if week_start.isoformat() <= w['day'] <= date.today().isoformat()]
    with st.container(horizontal=True, key='training_metrics', gap='xsmall'):
        with st.container(key='training_week_tile', height='stretch'):
            st.metric('Sessions', len(this_week), icon=':material/calendar_today:')
        with st.container(key='training_minutes_tile', height='stretch'):
            st.metric('Minutes', sum(w['minutes'] for w in this_week), icon=':material/timer:')
        with st.container(key='training_total_tile', height='stretch'):
            st.metric('All workouts', len(workouts), icon=':material/fitness_center:')
    if not workouts:
        st.info('Log your first workout to see your progress here.', icon=':material/trending_up:')
        st.stop()
    with st.container(border=False, key='training_time_card'):
        st.subheader('Weekly activity', icon=':material/bar_chart:', anchor=False)
        st.caption('Your active minutes across the last six weeks')
        training_time_chart(workouts)

    lift_col, history_col = st.columns([1.15, 1], gap='small')
    with lift_col.container(border=False, height='stretch', key='exercise_progress_card'):
        st.subheader('Exercise progress', icon=':material/trending_up:', anchor=False)
        if exercises:
            selected = st.selectbox('Exercise', sorted({e['name'] for e in exercises}), key='progress_exercise')
            selected_entries = [e for e in exercises if e['name'] == selected]
            exercise_progress_chart(selected_entries)
            compact_entry_list(selected_entries, 'exercise', 'exercise_history', limit=3)
        else:
            st.caption('Add exercises when logging a workout to track your strength.')
    with history_col.container(border=False, height='stretch', key='workout_history_card'):
        st.subheader('Recent workouts', icon=':material/history:', anchor=False)
        compact_entry_list(workouts, 'workout', 'workout_history', limit=5)

else:
    with st.container(key='entry_shell'):
        st.subheader('Add today’s workout', icon=':material/add_circle:', anchor=False)
        st.caption('The essentials first. Exercises and notes stay optional.')
        with st.form('workout', border=False):
            basics = st.columns([1, 1.6, 0.8])
            day = basics[0].date_input('Date', date.today(), max_value=date.today())
            title = basics[1].text_input('Workout', placeholder='e.g. Full body A')
            minutes = basics[2].number_input('Minutes', 1, 600, 45, step=5)
            with st.expander('Exercises and notes (optional)', icon=':material/add:'):
                st.caption('Add one row per exercise. Leave this section empty for a quick workout log.')
                rows = st.data_editor(
                    pd.DataFrame({'name': pd.Series(dtype='str'), 'sets': pd.Series(dtype='int'), 'reps': pd.Series(dtype='int'), 'load': pd.Series(dtype='float')}),
                    num_rows='dynamic', hide_index=True, key='exercise_rows',
                    column_config={
                        'name': st.column_config.TextColumn('Exercise', required=True),
                        'sets': st.column_config.NumberColumn('Sets', min_value=1, max_value=30, default=3),
                        'reps': st.column_config.NumberColumn('Reps', min_value=1, max_value=200, default=10),
                        'load': st.column_config.NumberColumn('Weight (kg)', min_value=0., max_value=1000., step=0.5, default=0.),
                    },
                )
                notes = st.text_input('Notes', placeholder='How did it feel?')
            if st.form_submit_button('Save workout', type='primary', icon=':material/save:', width='stretch'):
                if not title.strip():
                    st.error('Please give your workout a name.')
                else:
                    workout_id = add('workout', day, {'name': title.strip(), 'minutes': minutes, 'notes': notes})
                    count = 0
                    for row in rows.dropna(subset=['name']).to_dict('records'):
                        if str(row['name']).strip():
                            add('exercise', day, dict(
                                name=str(row['name']).strip(), sets=int(row.get('sets') or 1), reps=int(row.get('reps') or 1),
                                load=float(row.get('load') or 0.), notes='', workout_id=workout_id,
                            ))
                            count += 1
                    notify(f'Workout saved{f" with {count} exercises" if count else ""}.')
    if workouts:
        last = workouts[-1]
        st.caption(f":material/history: Last workout: **{last['name']}** on {last['day']} ({last['minutes']} min)")
