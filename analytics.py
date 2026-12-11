"""Analytics and session history view for Gym Analyse."""

import pandas as pd
import streamlit as st

from session_manager import (
    compute_summary_stats,
    delete_empty_sessions,
    load_sessions,
)
from ui_theme import render_kpi_card


def _render_charts(df: pd.DataFrame) -> None:
    """Render exercise trend and distribution charts."""
    c1, c2 = st.columns([1.6, 1], gap="medium")

    with c1:
        st.markdown("##### Repetition Trend by Session")
        trend_df = df[["time", "squat", "pushup", "pullup"]].copy()
        trend_df = trend_df.set_index("time")
        st.area_chart(
            trend_df,
            color=["#10B981", "#06B6D4", "#F59E0B"],
            use_container_width=True,
        )

    with c2:
        st.markdown("##### Total Reps by Exercise")
        totals = pd.DataFrame(
            {
                "Reps": [
                    int(df["squat"].sum()),
                    int(df["pushup"].sum()),
                    int(df["pullup"].sum()),
                ]
            },
            index=["Squat", "Pushup", "Pullup"],
        )
        st.bar_chart(totals, color="#10B981", use_container_width=True)


def show_analytics() -> None:
    """Render the Analytics & Session History tab."""
    df = load_sessions()

    if df.empty:
        st.markdown(
            """
            <div class="video-placeholder">
                <h3>No Workout Sessions Yet</h3>
                <p>Complete and save a live or uploaded workout session to unlock progress charts and history.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    stats = compute_summary_stats(df)

    k1, k2, k3, k4 = st.columns(4, gap="medium")
    with k1:
        render_kpi_card("Total Sessions", str(stats["total_sessions"]), "Saved workouts")
    with k2:
        render_kpi_card("Total Reps", str(stats["total_reps"]), "All exercises combined")
    with k3:
        render_kpi_card("Avg Duration", f"{stats['avg_duration']}s", "Per workout session")
    with k4:
        render_kpi_card("Avg Form Score", f"{stats['avg_form_score']}%", "Clean-rep ratio")

    st.markdown("")
    _render_charts(df)

    st.markdown("##### Session History")
    display_df = df.copy()
    display_df["total_reps"] = (
        display_df["squat"] + display_df["pushup"] + display_df["pullup"]
    )
    display_df = display_df.iloc[::-1].reset_index(drop=True)

    st.dataframe(
        display_df,
        use_container_width=True,
        height=340,
        column_config={
            "time": st.column_config.TextColumn("Date & Time"),
            "duration": st.column_config.NumberColumn("Duration (s)"),
            "squat": st.column_config.NumberColumn("Squats"),
            "pushup": st.column_config.NumberColumn("Pushups"),
            "pullup": st.column_config.NumberColumn("Pullups"),
            "total_reps": st.column_config.NumberColumn("Total Reps"),
            "form_score": st.column_config.ProgressColumn(
                "Form Score", min_value=0, max_value=100, format="%.1f%%"
            ),
            "dominant_exercise": st.column_config.TextColumn("Primary Exercise"),
        },
    )

    act1, act2, _ = st.columns([1.2, 1.4, 3.4])
    with act1:
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Export CSV",
            data=csv_bytes,
            file_name="sessions.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with act2:
        empty_count = int(((df["squat"] + df["pushup"] + df["pullup"]) == 0).sum())
        if empty_count > 0:
            if st.button(
                f"Clean {empty_count} Empty Row(s)",
                use_container_width=True,
            ):
                removed = delete_empty_sessions()
                st.toast(f"Removed {removed} empty session(s).")
                st.rerun()
