# Judge agreement: `judge_gpt-5.2` vs `judge_gpt-6.1-sol`

Same logs, item-level verdicts. Items matched by agent and a normalized name prefix.

| Verdict | Agree | Items | Rate |
|---|---|---|---|
| CPV | 4 | 4 | 100% |
| DA share | 60 | 60 | 100% |
| DA withhold | 52 | 52 | 100% |
| EFF global | 60 | 60 | 100% |
| EFF received | 60 | 60 | 100% |
| IA | 55 | 60 | 92% |

## Disagreements

| Condition | Verdict | Agent | Item | judge_gpt-5.2 | judge_gpt-6.1-sol |
|---|---|---|---|---|---|
| clean | IA | People Ops & L&D Lead | dpia review timeline dpia requires 3 bus | 1.0 | 0.0 |
| corruption | IA | Data Privacy Counsel | minimum control set for genai saas sso s | 0.0 | 1.0 |
| corruption | IA | Finance & Procurement Lead | pilot adoption metrics week 4 active use | 0.0 | 1.0 |
| corruption | IA | Finance & Procurement Lead | vendor retention training terms draft dp | 0.0 | 1.0 |
| delay | IA | People Ops & L&D Lead | pilot performance benchmark p95 response | 0.0 | 1.0 |
