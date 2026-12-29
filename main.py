
import os
import time

import pandas as pd
import streamlit as st

from groq import Groq
from streamlit_webrtc import webrtc_streamer, WebRtcMode
 

from services.auth.login_wall import render_login_wall
from services.state.session_defaults import initial_session_defaults
from services.config.workout_config import EXERCISE_OPTIONS

from services.ui.style_loader import (
    load_css,
    inject_local_font,
    inject_webrtc_styles
)

from services.persistence.exercise_repository import (
    init_db,
    get_users_exercises
)

from services.vision.exercise_video_processor import VideoProcessorClass
from services.tracking.metrics import sync_metrics_update

from services.coaching.llm import LLMCoach
from services.coaching.tts import TextToSpeech
from services.coaching.voice_pipeline import VoicePipeline
from services.coaching.voice_pipeline import autoplay_audio
 
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from the project root
load_dotenv(Path(__file__).resolve().parent / ".env")


# ==========================================
# VOICE PIPELINE INITIALIZATION
# ==========================================


def initialize_voice_pipeline():

    # 1. Load environment variables
    from pathlib import Path
    from dotenv import load_dotenv

    BASE_DIR = Path(__file__).resolve().parent
    load_dotenv(BASE_DIR / ".env")

    # 2. Check API key
    api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not api_key:
        try:
            api_key = st.secrets.get("GROQ_API_KEY", "").strip()
        except Exception:
            api_key = ""

    # 3. If API key is missing
    if not api_key:
        st.session_state.voice_pipeline = None
        st.error("AI Voice Coach Not Connected. Check GROQ_API_KEY.")
        return

    # 4. Initialize voice pipeline
    try:
        groq_client = Groq(api_key=api_key)

        llm_coach = LLMCoach(groq_client)
        tts = TextToSpeech()

        st.session_state.voice_pipeline = VoicePipeline(
            llm_coach,
            tts
        )

        st.success("AI Voice Coach Connected")

    except Exception as e:
        st.session_state.voice_pipeline = None
        st.error(f"Voice Coach initialization failed: {e}")


# ==========================================
# PLAY PENDING VOICE FEEDBACK
# ==========================================

def render_voice_feedback():

    audio = st.session_state.get("audio_to_play")

    if audio:
        autoplay_audio(audio)
        st.session_state.audio_to_play = None

    feedback = st.session_state.get("coach_feedback")

    if feedback:
        st.info(f"🎙️ AI Coach: {feedback}")
        st.session_state.coach_feedback = None


# ==========================================
# TRIGGER VOICE EVENT
# ==========================================

def trigger_voice_event(event, exercise, metrics=None):

    pipeline = st.session_state.get("voice_pipeline")

    if not pipeline:
        return

    try:
        result = pipeline.process_event(
            event=event,
            exercise=exercise,
            metrics=metrics or {}
        )

        if result:
            (
                st.session_state.audio_to_play,
                st.session_state.coach_feedback
            ) = result

    except Exception as e:
        st.warning(f"Voice feedback error: {e}")


# ==========================================
# MAIN APPLICATION
# ==========================================

def main():

    # =====================================
    # 1. PAGE CONFIGURATION
    # =====================================

    st.set_page_config(
        page_icon="🏋️‍♀️",
        page_title="A SMART WORKOUT COMPANION",
        initial_sidebar_state="expanded",
        layout="centered"
    )

    # =====================================
    # 2. LOAD STYLES
    # =====================================

    load_css(
        os.path.join(
            os.getcwd(),
            "static",
            "style.css"
        )
    )

    inject_local_font(
        os.path.join(
            os.getcwd(),
            "static",
            "AdobeClean.otf"
        ),
        "AdobeClean"
    )

    inject_webrtc_styles()

    # =====================================
    # 3. DATABASE
    # =====================================

    init_db()

    # =====================================
    # 4. LOGIN
    # =====================================

    if not render_login_wall():
        return

    # =====================================
    # 5. SESSION DEFAULTS
    # =====================================

    initial_session_defaults()

    st.session_state.setdefault("audio_to_play", None)
    st.session_state.setdefault("coach_feedback", None)

    initialize_voice_pipeline()

    workout_started = st.session_state.get(
        "workout_started",
        False
    )

    # =====================================
    # 6. SIDEBAR
    # =====================================

    with st.sidebar:

        st.title("🏋️‍♂️ POSE PERFECT")

        username = st.session_state.get("username")

        if username:
            st.caption(f"👤 Logged in as {username}")

        st.divider()

        st.subheader("Workout Plan")

        if not workout_started:

            plan_exercise = st.selectbox(
                "Exercise",
                options=EXERCISE_OPTIONS,
                key="plan_exercise"
            )

            plan_sets = st.number_input(
                "Sets",
                min_value=0,
                max_value=50,
                key="plan_sets",
                step=1
            )

            plan_reps = st.number_input(
                "Reps per Set",
                min_value=0,
                max_value=50,
                key="plan_reps",
                step=1
            )

            if st.button(
                "Start Workout",
                width="stretch",
                key="start_session_button"
            ):

                if plan_sets <= 0 or plan_reps <= 0:

                    st.warning(
                        "Please select valid sets and reps."
                    )

                else:

                    st.session_state.exercise_type = plan_exercise

                    st.session_state.target_sets = int(plan_sets)

                    st.session_state.reps_per_set = int(plan_reps)

                    st.session_state.reps = 0

                    st.session_state.current_set_reps = 0

                    st.session_state.sets_completed = 0

                    st.session_state.set_cycle_started_at = time.time()

                    st.session_state.last_saved_sets_completed = 0

                    st.session_state.last_notified_sets_completed = 0

                    st.session_state.last_notified_workout_complete = False

                    st.session_state.workout_completed = False

                    st.session_state.workout_started = True

                    # Voice message when workout starts
                    trigger_voice_event(
                        event="workout_started",
                        exercise=plan_exercise,
                        metrics={}
                    )

                    st.rerun()

        else:

            exercise = st.session_state.get(
                "exercise_type",
                "Squats"
            )

            sets = st.session_state.get("target_sets", 0)

            reps = st.session_state.get("reps_per_set", 0)

            st.info(
                f"**{exercise}** — {sets} Sets / {reps} Reps"
            )

            if st.button(
                "End Workout",
                key="end_session_button",
                width="stretch"
            ):

                # Voice message when manually ending workout
                trigger_voice_event(
                    event="workout_completed",
                    exercise=exercise,
                    metrics={}
                )

                st.session_state.workout_started = False

                st.rerun()

        # =====================================
        # 7. PROGRESS
        # =====================================

        if workout_started:

            st.divider()

            st.subheader("📊 Progress")

            total_reps = st.session_state.get("reps", 0)

            current_set_reps = st.session_state.get(
                "current_set_reps",
                0
            )

            sets_completed = st.session_state.get(
                "sets_completed",
                0
            )

            reps_per_set = st.session_state.get(
                "reps_per_set",
                0
            )

            target_sets = st.session_state.get(
                "target_sets",
                0
            )

            st.metric("Total Reps", total_reps)

            st.metric(
                "Current Set Reps",
                f"{current_set_reps} / {reps_per_set}"
            )

            st.metric(
                "Sets Completed",
                f"{sets_completed} / {target_sets}"
            )

            # =====================================
            # 8. EXERCISE METRICS
            # =====================================

            st.divider()

            exercise = st.session_state.get(
                "exercise_type",
                ""
            )

            metric_configs = {

                "Squats": [
                    ("Knee Angle", "knee_angle", "°"),
                    ("Back Angle", "back_angle", "°"),
                    ("Depth Status", "depth_status", "")
                ],

                "Push-ups": [
                    ("Elbow Angle", "elbow_angle", "°"),
                    ("Body Alignment", "body_alignment", ""),
                    ("Hip Position", "hip_status", "")
                ],

                "Biceps Curls (Dumbbell)": [
                    ("Elbow Angle", "elbow_angle", "°"),
                    ("Shoulder Stability", "shoulder_status", ""),
                    ("Swing Detection", "swing_status", "")
                ],

                "Shoulder Press": [
                    ("Elbow Angle", "elbow_angle", "°"),
                    ("Arm Extension", "extension_status", ""),
                    ("Back Arch", "back_arch_status", "")
                ],

                "Lunges": [
                    ("Front Knee Angle", "front_knee_angle", "°"),
                    ("Torso Angle", "torso_angle", "°"),
                    ("Balance Status", "balance_status", "")
                ]
            }

            if exercise in metric_configs:

                st.subheader(f"{exercise} Metrics")

                for label, key, suffix in metric_configs[exercise]:

                    value = st.session_state.get(key, "Waiting")

                    if suffix == "°":
                        value = f"{value}°"

                    st.metric(label, value)

    # =====================================
    # 9. MAIN PAGE
    # =====================================

    st.title("🏋️ Pose Perfect")

    st.markdown(
        "#### Real-time pose detection with proactive AI voice coaching"
    )

    # Display pending start/end messages
    render_voice_feedback()

    if not workout_started:

        st.divider()

        st.markdown("### 👈 Set your workout plan")

        st.info(
            """
            **Your AI workout coach is ready!**

            1. Choose your exercise in the sidebar.
            2. Select the number of sets.
            3. Enter your target reps.
            4. Click **Start Workout** to activate your camera.

            Your real-time exercise analysis will appear here.
            """
        )

        st.divider()

    else:

        st.subheader("📹 Live Workout Analysis")

        context = webrtc_streamer(
            key="exercise-analysis",

            mode=WebRtcMode.SENDRECV,

            video_processor_factory=VideoProcessorClass,

            rtc_configuration={
                "iceServers": [
                    {
                        "urls": [
                            "stun:stun.l.google.com:19302"
                        ]
                    }
                ]
            },

            media_stream_constraints={
                "video": True,
                "audio": False
            },

            async_processing=True
        )

        # Update metrics and trigger voice events
        sync_metrics_update(context)
        audio=st.session_state.get("audio_to_play")
        if audio:
            autoplay_audio(audio)
            st.session_state.audio_to_play = None
        feedback=st.session_state.get("coach_feedback")
        if feedback:
            st.info(f"🎙️ AI Coach: {feedback}")
            
        

        # Play any feedback generated by metrics update
        render_voice_feedback()

        # Refresh progress while camera is running
        if context and context.state.playing:

            time.sleep(0.25)

            st.rerun()

    # =====================================
    # 10. WORKOUT HISTORY
    # =====================================

    st.divider()

    st.subheader("📊 Workout History")

    user_id = st.session_state.get("user_id")

    if user_id is not None:

        history_rows = get_users_exercises(user_id)

        history_data = []

        for row in history_rows:

            history_data.append({

                "Exercise": row["exercise_name"],

                "Reps": row["reps"],

                "Sets": row["sets"],

                "Time (sec)": row["time"],

                "Date": row["created_at"]

            })

        df = pd.DataFrame(history_data)

        if not df.empty:

            df["Date"] = pd.to_datetime(
                df["Date"],
                errors="coerce"
            ).dt.date

            agg_df = (

                df.groupby(["Exercise", "Date"])

                .agg({

                    "Reps": "sum",

                    "Sets": "sum",

                    "Time (sec)": "sum"

                })

                .reset_index()

            )

            agg_df.index += 1

            st.dataframe(
                agg_df,
                use_container_width=True
            )

        else:

            st.info("No workout history found.")

    else:

        st.info("User information unavailable.")


# =====================================
# 11. APPLICATION ENTRY POINT
# =====================================

if __name__ == "__main__":
    main()
