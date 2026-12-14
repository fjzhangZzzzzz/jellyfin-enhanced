# Jellyfin Enhanced

Unofficial community server distribution for linux/amd64, built from [Jellyfin](https://github.com/jellyfin/jellyfin) with a small, reviewable patch set. This project is independent of the Jellyfin project and of the similarly named web UI plugin.

## 使用

下载 [正式发行版](https://github.com/fjzhangZzzzzz/jellyfin-enhanced/releases/latest) 中的 release.json，按 image 和 digest 拉取对应镜像。核对 OCI 来源、版本和提交后，沿用官方容器的数据卷与访问方式。首次切换前备份数据。功能默认关闭，配置见 [STRM 技术信息复用](docs/strm-probe-reuse.md)。

```bash
ref=$(jq -er '.image + "@" + .digest' release.json)
docker pull "$ref"
gh attestation verify "oci://$ref" --repo fjzhangZzzzzz/jellyfin-enhanced
```

产品版本为上游版本加修订号，例如 12.4-r1。正式镜像标签为版本和 sha-完整提交，Git 标签以 v 开头。服务端 API 保持上游版本。新版本须使用新的修订号和提交。

## 构建与测试

在干净的 Linux amd64 工作区准备 Bash、Docker、Git、curl、jq、Python 3、sudo 和 nsenter，执行 `bash scripts/check.sh`。只在隔离环境运行审阅过的测试，测试会创建断网容器并用 sudo 进入测试网络命名空间。脚本核对源码和 SDK 摘要、使用锁定的 NuGet 依赖、自托管发布服务端，并保留上游镜像的 Web 和 FFmpeg。可单独执行 `bash scripts/publish.sh baseline` 构建无补丁对照，需先准备 work/jf.tgz 和 work/sdk.tgz，下载位置见 scripts/check.sh。

## Source and license

The server is based on [Jellyfin 12.4](https://github.com/jellyfin/jellyfin/tree/83d0d0e7f76e23e2e085c8ff67d28b772d35967d). See [LICENSE](LICENSE) for GPL v2. The original notices remain in the upstream source. Each release includes the exact upstream server archive and the Enhanced sources, modifications, build scripts and dependency locks. Extract the Enhanced archive, place the upstream archive at work/jf.tgz, and use scripts/publish.sh candidate with the SDK pinned in upstream.env. See [changes](CHANGELOG.md) for modification details. The unmodified base image is pinned in upstream.env. Its [Web client](https://github.com/jellyfin/jellyfin-web) and [FFmpeg](https://github.com/jellyfin/jellyfin-ffmpeg) retain their own licenses. See the SPDX inventory for bundled dependencies.
