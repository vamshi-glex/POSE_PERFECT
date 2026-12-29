
import time


class VoicePipeline:
    def __init__(self, llm, tts):
        self.llm = llm
        self.tts = tts

        self.last_spoken_at = 0
        self.last_issue=None
        self.last_feedback_at=0

        self.cooldown = 5
        self.repeat_interval=20

    def _find_form_issue(self, exercise, metrics):

        if metrics.get("issue"):
            return metrics["issue"]

        if exercise == "Squats":

            depth = metrics.get("depth_status", "")
            back_angle = metrics.get("back_angle", 180)

            if depth == "TOO HIGH":
                return "Your squat is not deep enough. Go a little lower."

            if isinstance(back_angle, (int, float)) and back_angle < 130:
                return "Keep your chest up. You are leaning too far forward."

        elif exercise == "Push-ups":

            alignment = metrics.get("body_alignment", "")
            hip_status = metrics.get("hip_status", "")

            if alignment == "Poor Form":
                return "Keep your body straight during the push-up."

            if hip_status == "SAGGING":
                return "Your hips are sagging. Keep your body in a straight line."

            if hip_status == "PIKED UP":
                return "Lower your hips and maintain a straight body."

        elif exercise == "Biceps Curls (Dumbbell)":

            if metrics.get("swing_status") == "SWINGING":
                return "Avoid swinging your body. Keep your torso still."

            if metrics.get("shoulder_status") == "ELBOW DRIFTING":
                return "Keep your elbows close to your body."

        elif exercise == "Shoulder Press":

            if metrics.get("back_arch_status") == "Excessive Arch":
                return "Avoid arching your lower back. Tighten your core."

            if metrics.get("back_arch_status") == "Slight Arch":
                return "Brace your core and keep your back stable."

        elif exercise == "Lunges":

            if metrics.get("balance_status") == "OFF BALANCE":
                return "Focus on your balance. Keep your feet hip-width apart."

        return None

    def process_event(self, event, exercise, metrics):

        issue = self._find_form_issue(exercise, metrics)

        if event == "no_pose_detected" and not issue:
            issue = "Please step into the camera frame."

        if not issue and event not in [
            "workout_started",
            "set_completed",
            "workout_completed"
        ]:
            return None

        now = time.time()
        if issue == self.last_issue:

            if now - self.last_feedback_at < self.repeat_interval:
                return None

        if now - self.last_spoken_at < self.cooldown:
            return None

        text = self.llm.give_feedback(event, issue)

        if not text:
            return None

        audio = self.tts.speak(text)

        if not audio:
            return None

        self.last_spoken_at = time.time()
        self.last_feedback_at = self.last_spoken_at
        self.last_issue = issue

        return audio, text


def autoplay_audio(audio_bytes):
    if audio_bytes:
        import streamlit as st

        st.audio(
            audio_bytes,
            format="audio/mp3",
            autoplay=True
        )
