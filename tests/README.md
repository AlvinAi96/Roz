# 验证入口

在仓库根目录使用 Roz 的虚拟环境运行 `python -m unittest discover -s tests -v`。测试按模块命名，可用 `python -m unittest tests.test_vla -v` 等命令单独复核。

轻量测试验证工具协议、权限、计数、记录和调度。固定掩码或动作块是输入夹具，只覆盖契约。原生测试读取已安装的 Robosuite 或 LIBERO-PRO，见[安装说明](../docs/installation.md)。需要独立分割或逆解服务时，按测试文件的首部声明设置套接字。未准备依赖时应看到跳过，与原生通过分开记录。

最终三次在线任务是单独封存的验收批次。单元测试和本地固定程序从不自动触发该批次。
