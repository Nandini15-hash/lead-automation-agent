# Prompt pack
| Version | Change | Why |
|---|---|---|
| v1 | Schema only | Baseline for comparison |
| v2 | Untrusted-data rule, unit and date conventions, field definitions, Hinglish examples | Aims at budget/timeline errors, injection and noisy input |

Design notes: the schema (`app/schemas.py`, injected at `{schema}`) has no score or action field, so the model cannot choose either. Lead text is masked, `<` is escaped, and it is wrapped in `<lead_message>`. Invalid output is returned to the model with the validation error. Follow-ups are templates in `app/actions.py`, so there is no generation prompt.
