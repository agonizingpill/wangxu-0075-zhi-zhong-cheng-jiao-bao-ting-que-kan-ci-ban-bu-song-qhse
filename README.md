# 纸钟 · 城郊报亭缺刊次班补送

池北车站报亭和塘西小报亭每天分早午两档收报。站员先记整捆数量，再电话催缺，已经收过的原号可能再次补送，缺刊也曾塞进错误路线车。服务保存每份预期原件和晨收序号，用本亭历史分位辅助留补，并按车次实际容量打包和独立签收。演示为合成调度数据。

| 身份 | 任务 |
|---|---|
| operator | 晨收确认、缺刊报告、模型预留和实物收件 |
| admin | 录历史计量、签发次班货袋 |
| viewer | 查车次、版本、缺刊和两次收报记录 |

1. 07:10 查 `SUB-1130` 早刊与池北晨柜 `CB-CRATE-00`。
2. 07:17 登实际收到 `CB-01` 与 `CB-02`，其余序号未收到。
3. 07:23 逐份记 `CB-03` 至 `CB-05` 的缺刊。
4. 07:27 查该亭同星期和早档十二个窗口的 50/90 分位。
5. 10:00 给西线 `VAN-W-A` 装两份补刊，为同线尚未晨点的亭留足空位后占满余位。
6. 10:35 池北独立签收两份新序号与相应原始缺刊。
7. 12:20 由 `VAN-W-B` 补剩下一份，并回读完整序号链。

## 启动

```sh
cp .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

使用 `docker compose port gateway 80`、`GET /health` 和 `GET /openapi.json`。通过 `POST /auth/login` 传 `username`、`password` 获取 Bearer Token。演示账户 `admin`、`operator`、`viewer` 的密码分别为 `admin-wangxu-demo`、`operator-wangxu-demo`、`viewer-wangxu-demo`。

读 `GET /delivery-schedule`；在 `/kiosks/{code}/editions/{issue}` 下走 `/morning`、`/shortages`、`/forecast`，读取 `/jobs/{id}`。管理员调用 `/vans/{van}/dispatch`，站员用 `/refill-receipts` 写真实收件。装车后可用 `GET /kiosks/{code}/editions/{issue}/vans/{van}/reservation` 回读当时留位：预留亭、位数和样本日期。

| 技术 | 用途 |
|---|---|
| Python / FastAPI | 实物、标识、调度与复核 |
| Python 计数次序统计 | 滚动条件分位及回退 |
| PostgreSQL | 车次容量与唯一原件、新件 |
| Redis / Nginx | 心跳与网关 |
| Docker Compose | 五服务 |

`.env.example` 提供三端口、数据库、JWT 和 seed 开关。初次可配置 `DEMO_ADMIN_PASSWORD`、`DEMO_OPERATOR_PASSWORD`、`DEMO_VIEWER_PASSWORD`，关闭演示 `SEED_DEMO=false`。本机可在 `backend/` 安装依赖，配置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID` 后运行 `uvicorn main:app` 与 `python -m core.queue_worker`。

量化使用过去不超过十二窗的缺刊计数和最近秩分位，优先同星期同档、其次同档、最后同报亭全档。小于六条拒估，零缺和未记录有别。返回计数分位、实际未装车与预留量。数据库中原始票、补刊序号和实物车位独立持久。 `Block` 枚举见 `backend/domain/contracts.py` 和迁移 010。MIT License，见 [LICENSE](LICENSE)。

同线首班装车前会先看本线同刊还没晨点的亭：把同日同档这些亭的缺数加总，取此前最近十二个记录齐全日子的九成分位留作空位；某一天缺任一亭的记录就跳过该日，实记零仍算齐全。齐全日不足六日则缓装。全点完就不留位。晨点与装车同时提交时，按装车入账时仍未点的亭留位，已经装上的货不挪。同一袋断线重试按原样回读，不再重复占位。缺刊仍逐份报。
