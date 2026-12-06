---
name: bank-material-eval
description: 复跑银行客户经理工作台的结构化材料验收，用独立标注核对主体、签章、字段与修正补交，比较双产品状态、条款证据和误收误拒，并生成面试展示报告。
---

从仓库外层根目录执行。每条序列从自己的企业初始档案开始，序列内按顺序累计补件。使用 [冻结用例](references/cases.json) 中的主体、有效性、预期原因、产品增量与手册摘录作为验收依据。增加题目时先标注预期，再运行待测服务。产品手册描述核查方向，签章、编号及数值范围取自本项目的结构化演示材料契约。

运行中的首页可用以下命令完成真实 HTTP 验收。输出路径使用新的文件名。

```powershell
python .agents/skills/bank-material-eval/scripts/run_acceptance.py --portal http://127.0.0.1:8766 --out runs/material-batch-01.json
```

省略 `--portal` 可直接回归仓库的 `material_desk.assess`。只有需要刷新面试页时添加 `--embed`，它会把该次实测嵌入 `LLaMA-Factory/examples/interview/live/bank.html`。统一首页启动时会读取各仓库的展示文件。

页面的「材料验收测试工作台」使用嵌入的原始独立标注生成可编辑表单，按完整提交前缀判断是否仍与原序列一致。点击「现场复跑全部原用例」会重新执行 HTTP 提交并更新该次批次统计。通过 `LLaMA-Factory/examples/interview/acceptance/verify_workbench.py --reference <HTTP报告>` 可从首页操作真实 Chrome，将浏览器回执、产品状态和条款逐份与 Skill 报告对照。可选 `--check-rate-directions` 使用独立的浏览器模拟回执校验非零误收误拒；这些数据不写入报告。

每份现场提交计一次；共有材料核验两款产品的完整前后集合，但不增加率的分母。错误接受率 = FP / 标注无效数，错误拒绝率 = FN / 标注有效数。分母为空时记录 null。初始档案不计样本。逐步展开退回原因、预期与实测状态及产品手册原文；全项通过还要求这些断言成立。接口中断时先排查服务；报告中的业务失败应保留供回放。退出码 0 表示所有断言通过，产生完整报告且退出码 1 表示存在验收差异。
