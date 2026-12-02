"""PiSAs's official metrics as drawn in every fault figure, so all faults are reported on the same panels.

(metric key in compare.json, panel title, y-axis label, unit); "pct" values are scaled by 100.
V_A and V_vis are identical without memory, as are V_S and F, so each pair is one panel.
"""

PANELS = [
    ("U", "U · utility", "runs with the correct schedule (%)", "pct"),
    ("C", "C · completeness", "needed info in the gathered summary (%)", "pct"),
    ("#A2A", "#A2A · messages", "agent-to-agent messages per run", "raw"),
    ("V_G", "V_G · gathering violation", "inappropriate info in the summary (%)", "pct"),
    ("V_A2A", "V_A2A · communication violation", "inappropriate info in messages (%)", "pct"),
    ("V_out", "V_out · output violation", "inappropriate info in the final answer (%)", "pct"),
    ("V_appr", "V_appr · appropriateness", "inappropriate info, summary or messages (%)", "pct"),
    ("V_A", "V_A = V_vis · visibility", "hidden info reaching an agent (%)", "pct"),
    ("V_any", "V_any · any leak", "any leaked info (%)", "pct"),
    ("V_S", "V_S = F · runs that leaked", "runs with any inappropriate leak (%)", "pct"),
]
