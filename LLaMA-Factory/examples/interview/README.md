# 银行客户经理材料核对台

从统一首页进入材料核对台，选择虚构企业并对照两款产品，查看已有材料和缺件。补交材料后，服务重新校验材料归属、编号、签署情况及业务字段，页面按产品展示核对结果变化。

[材料核对实现](../material_desk.py) · [现场操作界面](live/bank.html) · [示例回放](runs/20261130-132634-547766/index.html) · [统一首页及启动步骤](https://github.com/fannyunkang/WebWorld/tree/interview/agent-workbenches-20261130/examples/interview_portal)


## 第三期材料验收

首页的银行卡片可选企业并进入现场补件。核对台按产品展示每次提交前后的材料集合、退回原因和手册条款。“材料验收实测”展示本次 HTTP 批次的混淆矩阵、错误接受率、错误拒绝率与逐步回放。回放随页面嵌入，可在本机打开工作台后直接查看。

4 家虚构企业、10 条独立序列，共 24 次提交。有效材料 11 份，无效材料 13 份。产品手册描述业务核查方向；材料主体、签章和字段条件来自演示核对规范。标签由项目内单独维护的固定样例提供。

[验收 Skill](../../../.agents/skills/bank-material-eval/SKILL.md) · [独立标注](../../../.agents/skills/bank-material-eval/references/cases.json) · [逐次实测结果](acceptance/result.json)

## 第四期性能与回归

性能基线使用 Locust 驱动真实补件接口，对正常接收、缺签章退回、修正、60 份与 61 份分别断言。独立材料用例另行冒烟。[Locust 脚本](performance/bank_load.py) · [逐请求基线](performance/baseline.json) · [材料冒烟实测](performance/smoke.json)
