# STRM 技术信息复用

默认关闭。JF_STRM_MODE 可设 off、observe 或 enforce。仅对单一 HTTP 视频源生效。配置 JF_STRM_ORIGIN 为不带结尾斜杠的受信 HTTP 来源。JF_STRM_PATHS 每行一条本地根目录到远程根目录映射，均以 / 开头和结尾，匹配必须唯一。以下仅为合成示例。

```yaml
environment:
  JF_STRM_MODE: enforce
  JF_STRM_ORIGIN: http://example.invalid:5244
  JF_STRM_PATHS: |
    /media/Movies/=/example/Movies/
```

受管路径仅适用于可信环境下的 OpenList 签名链接。需要外部同步提供核验文件，例如 /media/Movies/ 下的 STRM 指向 /d/example/Movies/lab/orbit.mkv，签名格式见 tests/trial.py。服务器检查路径和有效期，源站校验签名。只读挂载 /proof，持久化 /cache。不要启用未经来源验证的链接。

文件名为解码后远端父目录（示例为 /example/Movies/lab）UTF-8 大写 SHA256 加 .json。Schema=2，Parent 为目录摘要，Batch 为递增整数，Checked 为核验起点 Unix 秒。Files 以文件名索引 Sha1、Size 和 Generation（32 位十六进制随机值，内容改变或删除后重新出现时更新）。独立同步端应完整刷新、排除歧义后原子替换记录。满 30 分钟失效。

/cache/strm-v2 仅保存批次和绑定指纹。首次缺少可信绑定时探测一次。重启后重新核对轨道、源和外挂文件。无有效记录不能复用。日志中的 StrmReuse 描述协商结果，不代表播放器首帧时延。回退时使用同一上游版本的官方镜像，保留数据并去掉增强配置。跨版本迁移须先验证匹配的备份。
