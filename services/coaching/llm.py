 
from services.config.workout_config import PROMPT


class LLMCoach:
    def __init__(self, groq_client):
        if groq_client is None:
            raise ValueError("Groq client is not initialized. Check GROQ_API_KEY.")

        self.client = groq_client
        self.history = []
        self.system_prompt = PROMPT

    def give_feedback(self, event, issue):
        prompt = f"Event: {event}"

        if issue:
            prompt += f" Form Issue: {issue}"

        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.history[-10:],
            {"role": "user", "content": prompt}
        ]

        response = self.client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            temperature=0.4
        )

        text = response.choices[0].message.content

        if not text:
            return "Keep going! Focus on your form."

        text = text.strip()

        self.history.append({"role": "user", "content": prompt})
        self.history.append({"role": "assistant", "content": text})

        return text
 