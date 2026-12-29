# 多源数据关联建模软件（重构版）

一个可在本机运行的实体关联工作台：导入两份异构数据，按阻塞字段生成候选，用字段规则计算可解释的相似度，人工复核后导出 CSV。

后端是 FastAPI + Pydantic，前端是 Vue 3 + TypeScript + Vite + Pinia + Vue Router。匹配算法与 HTTP 层、存储层分离，便于替换算法或接入数据库。

## 一键启动

双击项目根目录的 **`一键启动.bat`**，或在 PowerShell 中运行：

```powershell
.\一键启动.bat
```

脚本会自动检查 Python、后端依赖和前端构建产物，在 8001 端口启动服务并打开浏览器。如果服务已经在运行，则直接打开页面，不会重复启动。

- 首次运行如果缺少 Python 依赖，会自动执行 `pip install -e .`
- 缺少 `frontend/dist` 时，会尝试用 pnpm 或 npm 安装并构建前端
- 按 `Ctrl+C` 或关闭控制台窗口停止服务
- 可以追加参数，例如 `.\一键启动.bat -Port 8002 -NoBrowser`

## 手动启动

如果不想使用一键脚本，也可以按下面的步骤手动运行。环境要求：Python 3.10+、Node.js 20+、pnpm（或 npm）。

```powershell
# 在项目根目录执行
python -m pip install -e ".[test]"

cd frontend
pnpm install
pnpm build
cd ..

python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

打开 <http://127.0.0.1:8001/>，API 文档在 <http://127.0.0.1:8001/docs>。

前端构建产物在 `frontend/dist`，FastAPI 会托管它，并为 Vue Router 的 history 路由提供 fallback。修改前端后需要重新执行 `pnpm build`，或使用下面的开发模式。

## 开发模式

开两个终端。

后端（8001 端口）：

```powershell
python -m uvicorn app.main:app --reload --port 8001
```

前端（5173 端口，`/api` 自动代理到 8001）：

```powershell
cd frontend
pnpm dev
```

访问 <http://127.0.0.1:5173/>。开发时不需要重复构建 `dist`。

## 示例流程

1. 点击「载入示例」，或分别导入 `frontend/public/samples/customers_left.csv` 与 `customers_right.csv`。
2. 阻塞字段保持 `email`；默认规则会映射 `name → full_name` 和 `phone → mobile`。
3. 点击「开始匹配」，结果会按高置信 / 灰区 / 低置信分层。
4. 在结果卡片上确认或拒绝，填写复核理由；状态和理由会进入审计记录。
5. 点击「导出 CSV」，文件带 UTF-8 BOM，可直接用 Excel 打开。

示例数据是合成数据，不包含真实个人信息。

## 匹配方式

每条字段规则可以独立选择匹配方式：

- **完全匹配**（`exact`）：两侧值经过规范化（全角/半角、大小写、首尾空白、连续空白）后完全相等，相似度为 1 或 0。
- **模糊匹配**（`jaro_winkler`）：按 Jaro-Winkler 算法计算 0 到 1 的相似度，适合姓名、地址等存在轻微差异的字段。

示例默认映射为 `name → full_name` 模糊匹配、`phone → mobile` 完全匹配；在结果证据中会直接标出每条字段使用的是哪种方式。规则行末尾的数字是权重，相似度按权重加权后得到总分。

## 目录结构

```text
一键启动.bat        双击启动入口
scripts/
  start.ps1         启动检查、依赖安装、前端构建与浏览器打开

app/
  main.py           HTTP 路由、文件解析、静态前端托管与 SPA fallback
  schemas.py        API 请求契约与校验
  matching.py       纯算法：规范化、Jaro-Winkler、加权评分、阻塞候选
  services.py       导入 / 匹配 / 复核 / 导出用例编排
  repositories.py   内存仓储（可替换为 SQLite / PostgreSQL）

frontend/
  index.html
  vite.config.ts    开发端口与 /api 代理
  src/
    api/            类型化 HTTP 客户端
    components/     按领域拆分的 Vue 组件
      datasets/     数据源导入
      matching/     字段规则与匹配配置
      results/      结果、证据、复核弹窗
      layout/       页头、页脚、提示
      ui/           通用展示组件
    composables/    横切 UI 状态（toast）
    domain/         纯前端领域逻辑（默认映射、配置校验）
    router/         Vue Router（history 模式）
    stores/         Pinia 工作台 store
    styles/         设计变量、基础样式、布局、业务样式、响应式
    types/          与 API 对齐的 TypeScript 类型
    utils/          格式化工具
    views/          路由页面
  public/samples/   示例数据，构建时复制到 dist

tests/              pytest API / 算法测试
```

前端分层约定：

- `api/client.ts` 是唯一网络出口，页面和 store 不直接拼 `fetch`。
- `stores/workbench.ts` 负责工作流状态与动作；组件只负责展示和触发动作。
- `domain/rules.ts` 不依赖 Vue，默认字段映射和配置校验可单独测试。
- 组件按业务域放在子目录，跨域通用组件放 `ui/`。
- 样式使用全局设计变量与语义化类名，不依赖运行时 CSS-in-JS；新增页面时优先复用现有 token 和基础组件。

## API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查与运行参数 |
| GET | `/api/datasets` | 数据集元数据列表 |
| POST | `/api/datasets/import` | multipart 导入 CSV / JSON（≤ 20 MB） |
| GET | `/api/runs` | 运行记录摘要 |
| POST | `/api/runs` | 创建匹配运行 |
| GET | `/api/runs/{run_id}` | 运行详情与结果 |
| POST | `/api/results/{result_id}/review` | 确认 / 拒绝并记录理由 |
| GET | `/api/runs/{run_id}/export` | 导出结果 CSV |

匹配请求示例：

```json
{
  "left_dataset_id": "ds-1",
  "right_dataset_id": "ds-2",
  "blocking_field": "email",
  "rules": [
    { "left": "name", "right": "full_name", "method": "jaro_winkler", "weight": 0.7 },
    { "left": "phone", "right": "mobile", "method": "exact", "weight": 0.3 }
  ],
  "high_threshold": 0.86,
  "review_threshold": 0.65
}
```

## 验证

```powershell
python -m pytest -q
python -m compileall app

cd frontend
pnpm typecheck
pnpm build
```

测试覆盖：Jaro-Winkler 已知用例、阈值边界、阻塞候选、CSV / JSON / GB18030 导入、参数校验、复核审计、CSV 导出与静态前端路由。

## 设计边界

- 数据保存在进程内存中，重启即清空；适合本地演示与小样本验证。
- 默认每个阻塞键下生成候选，候选对上限 20,000，超过会明确报错。
- 匹配分数是规则加权相似度，不是概率；没有真实标注数据时不把阈值当成准确率保证。
- 文件解析只读取内容，不执行上传文件。
- 认证/RBAC、数据库、后台任务、限流、字段级脱敏属于生产化后续工作。
- 前端使用 history 路由；若自行更换部署方式，需要保留 SPA fallback 或改用 hash 路由。

## 后续扩展点

- 替换 `repositories.py` 为 SQLite/SQLAlchemy，保持 service 接口不变。
- 在 `matching.py` 增加更多比较器（日期、地址、电话归一化）并注册到方法枚举。
- 前端新增页面时在 `views/` 与 `router/` 注册，把复用逻辑放 `domain/` 或 `composables/`。
- 大数据量场景将候选生成与打分移到后台任务，前端增加任务状态页。
