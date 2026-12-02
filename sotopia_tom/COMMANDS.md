# 常用命令

目录结构：`tom_faults/`、`sotopia/`（PR #356 版本，带 venv 和 `.env`）、`PiSAs/` 放在同一个父目录下。
所有命令都在 `tom_faults/sotopia_tom/` 目录下运行：

```bash
cd tom_faults/sotopia_tom
PY=../../sotopia/.venv/bin/python                      # 用 sotopia 的 venv
set -a; source ../../sotopia/.env; set +a              # OPENAI_API_KEY、SOTOPIA_STORAGE_BACKEND 等
```

- venv 里的 sotopia 是 editable install，指向 `../../sotopia`，judge 需要的官方代码也在里面，所以不用再设 `PYTHONPATH`。
  如果 judge 代码在别的目录：`export PYTHONPATH=<PR #356 目录>`；`sweep.sbatch` 里用 `JUDGE_SOTOPIA=<目录>`。
- 一定要先 source `.env`：没有 `SOTOPIA_STORAGE_BACKEND=local` 时，sotopia 会去连 Redis，连不上就一直卡住。
- 脚本都支持用环境变量覆盖路径：`SOTOPIA_DIR`（sotopia 目录）、`PISAS_DIR`（PiSAs 目录）、`PISAS_EVAL`（PiSAs 的 `evaluation/`）。

---

## 1. 完整的 p sweep：一个 seed，用 SLURM 跑（推荐）

`sweep.sbatch` 会依次做三件事：
1. 跑 4 种故障（loss / delay / corruption / attribution）× 7 个 p（0.3–0.9）× 5 个 scenario，共 140 个 episode；
2. 另外跑 clean 和 routing（p=1）作为参照，共 10 个 episode；
3. 自动用 `judge_eff.py` 打分。

```bash
sbatch --export=ALL,SEED=44 sweep.sbatch
```

| 可选参数（放进 `--export=ALL,...`） | 默认值 | 用法举例 |
|---|---|---|
| `PS` | `"0.3 0.4 0.5 0.6 0.7 0.8 0.9"` | `PS="0.3 0.6 0.9"` |
| `CONDITIONS` | `"loss delay corruption attribution"` | `CONDITIONS="loss delay"` |
| `SCENARIOS` | `"3 41 102 122 141"` | `SCENARIOS="3 122"` |
| `REFS` | `"clean routing"` | `REFS=""`：不跑参照组 |
| `JUDGE` | `1` | `JUDGE=0`：只跑 episode，不调用 judge |
| `JOBS` | `40` | 同时跑多少个 episode |
| `OUT` | `outputs/psweep_seed<SEED>_high` | 换一个输出目录 |

- 输出：`outputs/psweep_seed<SEED>_high/{p0.3 … p0.9, ref}/s<ID>/`，judge 结果在 `judge_eff_gpt-5.2/`（`SUMMARY.md`、`rows.json`）。
- SLURM 日志：`outputs/slurm_tomf_sweep_<jobid>.log`，最后一行是 `ALL_DONE` 就表示跑完了。
- **可以重复提交，不会重复花钱。** 脚本只补跑缺 JSON 的 episode，judge 也会复用已有的 `eff.json`。作业被抢占后会自动重排队；作业挂了，直接再 `sbatch` 一次即可。
- **想从头重跑**：先删掉整个输出目录，再提交。
- **花费和耗时**（每个 seed 150 个 episode）：agent 约 $2，judge 约 $15–17；排上队后，episode 约 20 分钟，judge 约 20–30 分钟。
- **seed 42 例外**：它的 clean 和 routing 在 `outputs/v2_seed42_high/` 里，没有放在 `ref/` 下（见第 4 节）。

**查看进度**

```bash
squeue -u kayleex                                           # 作业状态
tail -5 outputs/slurm_tomf_sweep_*.log                      # 跑到哪了
grep -c "^done" outputs/slurm_tomf_sweep_<jobid>.log        # 已完成的 episode 数
grep FAILED outputs/slurm_tomf_sweep_<jobid>.log            # 失败的 episode
scancel <jobid>                                             # 取消作业
```

**集群相关的坑**
- 交互会话（`sotopia-dev`）本身就是一个 SLURM 作业。窗口一断，它里面的所有进程都会被杀掉，包括 `nohup`、`setsid` 启动的进程。所以长时间的实验一定要用 `sbatch` 提交。
- `general` 分区要求至少申请 1 块 GPU。只用 CPU 的话，要用 `preempt` 分区加 `--qos=preempt_cpu_qos`（`sweep.sbatch` 已经这样设置了）。
- 计算节点可以访问 OpenAI API。

---

## 2. 单独跑

**单个 episode**

```bash
$PY run_episode.py --scenario 3 --condition loss --p 0.5 --seed 44 --reasoning-effort high \
    --out-dir outputs/scratch
```

- `--condition` 可选：`clean loss delay corruption routing attribution`
- `--max-turns`：默认 60
- 输出的 log 名字是 `s<ID>_<cond>_p<p>_seed<seed>_gpt-6-luna_re-high_<时间>.json`

**一个 p、多个 scenario 和条件**（在本机后台跑，窗口断了会被杀，只适合小规模测试）

```bash
OUT=outputs/test_p0.5 P_FAULT=0.5 SEED=44 EFFORT=high JOBS=10 \
  CONDITIONS="loss delay" SCENARIOS="3 41" PY=$PY bash run_suite.sh
```

---

## 3. 看 log

```bash
$PY render_episode.py <log>.json                       # 生成同名 .md，可读的对话记录
$PY compare_runs.py <dir>/*.json -o <dir>/OVERVIEW.md  # 同一 scenario 下各条件的投递网格
```

---

## 4. 评估（judge）

**EFF：sender / recipient 两个视角 + 总 turns（现在用的主指标）**

```bash
$PY judge_eff.py outputs/psweep_seed44_high/p*/s*/*.json outputs/psweep_seed44_high/ref/s*/*.json \
    --out-dir outputs/psweep_seed44_high/judge_eff_gpt-5.2 --concurrency 24
```

- 每个 episode 调用 6 次 judge（全局 1 次，每个 agent 1 次），每个 episode 约 $0.11。
- 已经存在的 `eff.json` 会直接复用；加 `--force` 才会重判。
- `--reuse-from <旧的 judge_official 输出目录>`：transcript 完全一样时，复制旧结果，不再调用 judge。
- `--tables-only`：只根据 `rows.json` 重新生成 `SUMMARY.md`，不调用 judge。
- **seed 42 的写法**（clean 和 routing 放在别的目录）：

  ```bash
  $PY judge_eff.py outputs/psweep_seed42_high/p0.*/s*/*.json \
      outputs/v2_seed42_high/s*/s*_{clean,routing}_*.json \
      --out-dir outputs/psweep_seed42_high/judge_eff_gpt-5.2 \
      --reuse-from outputs/v2_seed42_high/s*/judge_gpt-5.2
  ```

**全部官方指标**（DA / IA / EFF / CPV / CM，再加 received EFF）

```bash
$PY judge_official.py outputs/v2_seed42_high/s3/*.json --judge-model gpt-5.2 --reasoning-effort high \
    --out-dir outputs/v2_seed42_high/s3/judge_gpt-5.2
```

- 每个 episode 调用 9 次 judge，约 $0.18。

**比较两个 judge 的一致性**（例如同一批 log 判两次，看 judge 噪声）

```bash
$PY compare_judges.py <judge 目录 A> <judge 目录 B> -o JUDGE_AGREEMENT.md
```

---

## 5. 画图

sotopia 的 venv 里没有 matplotlib，任选一种方式：

```bash
# 用 uv 临时环境跑，不改 venv
uv run --no-project --with matplotlib python plot_psweep.py \
    outputs/psweep_seed44_high/judge_eff_gpt-5.2/rows.json -o outputs/psweep_seed44_high/figures

# 或者装进 venv 后直接跑
uv pip install --python $PY matplotlib   # uv 建的 venv 里没有 pip
$PY plot_psweep.py outputs/psweep_seed44_high/judge_eff_gpt-5.2/rows.json -o outputs/psweep_seed44_high/figures
```

输出 `eff_recipient_vs_p.png` 和 `turns_vs_p.png`。

**多个 seed 合并**（均值 ± seed 间 SD、趋势检验、per-scenario 表，以及带 min–max 区间的图）：

```bash
uv run --no-project --with matplotlib python pool_seeds.py \
    outputs/psweep_seed4{2,3,4}_high/judge_eff_gpt-5.2/rows.json -o outputs/psweep_pooled_s42-44
```

新增 seed 后，把它的 `rows.json` 加到参数里重跑即可。

---

## 6. 单元测试

```bash
$PY -m pytest -q tests
```

---

## 现有结果

| 目录 | 内容 |
|---|---|
| `outputs/v2_seed42_high/` | seed 42，p=0.3：6 个条件 × 5 个 scenario；全部官方指标的判分（`judge_gpt-5.2/`）；s3 的 judge 对比（`judge_gpt-6.1-sol/`） |
| `outputs/psweep_seed42_high/` | seed 42，p=0.3–0.9；`judge_eff_gpt-5.2/`；报告 `REPORT_2026-11-09_psweep.md` |
| `outputs/psweep_seed43_high/` | seed 43，p=0.3–0.9 加 `ref/`；`judge_eff_gpt-5.2/`、`figures/`；报告 `REPORT_2026-11-09_psweep_seed43.md` |
| `outputs/psweep_seed44_high/` | seed 44，同上；报告 `REPORT_2026-11-23_psweep_seed44.md` |
| `outputs/psweep_pooled_s42-44/` | seed 42–44 合并：`POOLED.md` 和 3 张图；报告 `REPORT_2026-11-23_psweep_pooled.md` |
