# 银行客户经理材料核对台

从统一首页进入材料核对台，选择虚构企业并对照两款产品，查看已有材料和缺件。补交材料后，服务重新校验材料归属、编号、签署情况及业务字段，页面按产品展示核对结果变化。

[材料核对实现](../material_desk.py) · [现场操作界面](live/bank.html) · [示例回放](runs/20261130-132634-547766/index.html) · [统一首页及启动步骤](https://github.com/fannyunkang/WebWorld/tree/interview/agent-workbenches-20261130/examples/interview_portal)


## 第三期材料验收

本机面试首页的银行卡片可同时选择企业和用例。[直接进入 A01 回款流水验收](http://127.0.0.1:8766/live/bank.html?company=CUST-1001&case=A01#testing)。选择「提交并核对」后，点「载入下一步」继续。每次核对保存回执，可以点先前的提交编号回看两款产品当时的已收集合、待补项、退回原因及手册原文。自由编辑字段时，如果输入或前序记录偏离冻结用例，工作台显示真实收退并标为自定义。页面底部的批次指标只来自独立标注的原序列；「现场复跑全部原用例」会重新向 HTTP 接口按序提交 24 份材料。

独立归档的 [HTTP 实测报告](acceptance/workbench-http-20261206.json) 给出错误接受率 0/13、错误拒绝率 0/11，全项通过 24/24。复跑及部署命令在银行仓库**外层根目录**执行。统一首页由 WebWorld 提供；在新的联合演示目录，运行以下入口安装命令，再启动统一首页，启动器会复制银行仓库中的工作台页面与脚本。

```powershell
$demo = 'LLaMA-Factory/examples/interview'
python "$demo/install_home.py" "../WebWorld/examples/interview_portal/面试演示.html"
$report = Join-Path "$demo/acceptance" ("http-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + ".json")
python .agents/skills/bank-material-eval/scripts/run_acceptance.py --portal http://127.0.0.1:8766 --out $report
python "$demo/acceptance/verify_workbench.py" --reference $report
```

最后一条需要 Python Playwright 和 Chrome。它从首页选择企业，实际执行 A01 的 5 步，用自定义发票先退回再修正，并逐份比对浏览器全量复跑与 Skill 报告中的 24 次判定、原因、产品状态和条款。

首页的银行卡片可选企业并进入现场补件。核对台按产品展示每次提交前后的材料集合、退回原因和手册条款。“材料验收实测”展示本次 HTTP 批次的混淆矩阵、错误接受率、错误拒绝率与逐步回放。回放随页面嵌入，可在本机打开工作台后直接查看。

4 家虚构企业、10 条独立序列，共 24 次提交。有效材料 11 份，无效材料 13 份。产品手册描述业务核查方向；材料主体、签章和字段条件来自演示核对规范。标签由项目内单独维护的固定样例提供。

[验收 Skill](../../../.agents/skills/bank-material-eval/SKILL.md) · [独立标注](../../../.agents/skills/bank-material-eval/references/cases.json) · [逐次实测结果](acceptance/result.json)

## 第四期性能与回归

性能基线使用 Locust 驱动真实补件接口，对正常接收、缺签章退回、修正、60 份与 61 份分别断言。独立材料用例另行冒烟。[Locust 脚本](performance/bank_load.py) · [逐请求基线](performance/baseline.json) · [材料冒烟实测](performance/smoke.json)
