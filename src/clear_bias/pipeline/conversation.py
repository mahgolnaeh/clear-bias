"""StatefulConversationRunner: executes the nine-prompt Taneri sequence as
one accumulated conversation and records every step.

Never edits prompt text. Attaches the PDF to the first message and resends
the growing message history with each subsequent prompt, since OpenRouter
keeps no conversation state of its own.
"""

import base64
import datetime
import json
import pathlib


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class StatefulConversationRunner:
    def __init__(self, conn, model_client, run_id):
        self.conn = conn
        self.model_client = model_client
        self.run_id = run_id
        self.messages = []

    def run(self, prompts, pdf_path):
        pdf_path = pathlib.Path(pdf_path)
        pdf_base64 = base64.b64encode(pdf_path.read_bytes()).decode("ascii")

        for prompt in prompts:
            step_number = prompt["step_number"]
            step_name = prompt["step_name"]
            text = prompt["text"]

            if step_number == 1:
                content = [
                    {"type": "text", "text": text},
                    {
                        "type": "file",
                        "file": {
                            "filename": pdf_path.name,
                            "file_data": f"data:application/pdf;base64,{pdf_base64}",
                        },
                    },
                ]
            else:
                content = text

            self.messages.append({"role": "user", "content": content})
            started_at = _now()

            try:
                response = self.model_client.send(self.messages)
            except Exception as exc:
                raw_response = None
                response_obj = getattr(exc, "response", None)
                if response_obj is not None:
                    raw_response = response_obj.text
                self._write_step(
                    step_number, step_name, text, raw_response, "failed",
                    started_at, _now(), str(exc), None,
                )
                raise

            assistant_message = response["choices"][0]["message"]
            self.messages.append(assistant_message)

            self._write_step(
                step_number, step_name, text, json.dumps(response), "completed",
                started_at, _now(), None, response.get("usage"),
            )

    def _write_step(self, step_number, step_name, rendered_prompt, raw_response,
                     status, started_at, completed_at, error_message, usage):
        self.conn.execute(
            "INSERT INTO prompt_step_result "
            "(run_id, step_number, step_name, rendered_prompt, raw_response, status, "
            "started_at, completed_at, error_message, usage_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                self.run_id, step_number, step_name, rendered_prompt, raw_response,
                status, started_at, completed_at, error_message,
                json.dumps(usage) if usage is not None else None,
            ),
        )
        self.conn.commit()
