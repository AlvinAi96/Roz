# 来源与许可

[需求说明书](https://my.feishu.cn/docx/VMw1dbOuwo9nMxxcIKwcRse6nep)与
[开发技术方案](https://my.feishu.cn/docx/Wm4XdCjSsoZ8Brxe5OFcamNynjf)是两份独立文档。
旧版把两份链接记成同一份文档，现已更正。公开仓库只保留实现说明和进度，不发布原始飞书响应。

| 来源 | 用途与边界 |
|---|---|
| ASPIRE | 早期参考 Robosuite 适配、控制编码和举升示例，未复制源码或修改其工作区 |
| Robosuite 1.4.0、MuJoCo 3.3.0 | 仿真、本体、控制与判定，许可证分别为 BSD-3-Clause 和 Apache-2.0 |
| [LIBERO-PRO](https://github.com/uynitsuj/LIBERO-PRO/tree/47aaa8038930bcdc84ab9ea2867e2ffc8039ab4a) | 任务定义、官方初态、原生谓词。上游 MIT 许可，资产由独立依赖提供 |
| Codex CLI | 可选的在线编程策略，需要单独安装并认证。可核对实际调用，不认证云端权重 |

Roz 自身采用 [MIT](../LICENSE) 许可。版本号、指纹和公开示例仅说明对应的运行条件。历史记录见[产物说明](../artifacts/README.md)。

## 分割与规划依赖

本轮检查了本机已有的第三方依赖版本，并在 Roz 独立目录准备环境，未修改 ASPIRE。
SAM 3 代码取自 [Max-Fu/sam3](https://github.com/Max-Fu/sam3/tree/6fe87d64a5beb9084923d7a9e002741178635b09)，
规划依赖为 [PyRoki](https://github.com/chungmin99/pyroki/tree/388e43e1fc0d0ee382968d3dd72970fd62a0450c)
与 [jaxls](https://github.com/brentyi/jaxls/tree/50a58be88c5ef74532f09e3f55268b4f02c490e3)。
代码、模型权重和各自的授权条件由上游管理。依赖导入与真实任务验收分别记录。
