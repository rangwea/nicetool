# 只读查询协议

`POST /api/data-readonly/{source}/query`，请求示例：

```json
{
  "resource": "orders",
  "fields": ["id", "status"],
  "filters": [{"field": "id", "op": "eq", "value": 123}],
  "order_by": "id",
  "descending": false,
  "operation": "select",
  "limit": 100,
  "offset": 0
}
```

示例名称不代表真实业务模型，须先发现字段。
- `operation`：select 或 count（返回 rows 中的 count）。
- filters 为 AND；op：eq/ne/gt/gte/lt/lte/in。value 仅 JSON 标量，in 为 1–100 个标量列表；null 只可 eq/ne。
- 标识符只允许字母、数字和下划线，首字符不可为数字；不支持跨库、字段路径、表达式、JOIN、任意 Mongo 操作符。
- fields 最多 50 个，空列表读取所有字段，建议始终指定；filters 最多 20 个。
- limit 1–500，offset 0–10000；响应最多 2MB；Mongo 查询上限 5 秒，MySQL 使用 MAX_EXECUTION_TIME(5000) 提示（需数据库版本支持）。超限须收窄范围。
- MySQL 仅配置库内真实表；参数绑定值，在 READ ONLY 事务中查询并回滚。Mongo 只使用 find/count_documents，schema 为最多 20 条样本的字段类型。
- 数字之外的数据库专用类型（如 Decimal、datetime、ObjectId）可能以字符串返回，计算前核对类型。
- 其他 API：GET /api/data-readonly/sources、/{source}/resources、/{source}/schema/{resource}。
