## 12.4-r1

- Based on Jellyfin 12.4, linux/amd64. Community changes to MediaSourceManager and FFProbeVideoInfo and new StrmReuse provider, 2026-12-15.
- Opt-in STRM probe reuse with version and track validation, concurrent request coalescing and persistent bindings. Configure trusted paths explicitly.
- Use the digest in release.json. Compare the pinned official base before upgrading. Back up the data directory, then recreate the container on the same volumes. For rollback use the official base of the same version and remove the STRM-specific settings.
- Source archives, checksums and SPDX inventory are attached. See README and LICENSE for build and distribution details.
