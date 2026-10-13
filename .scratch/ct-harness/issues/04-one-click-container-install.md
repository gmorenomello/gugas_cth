# How a containerized app gets a one-click install

Type: research
Status: resolved

## Question

For a local web app shipped as a container, what are the realistic ways to give students on macOS, Windows and Linux a one-click (or near one-click) install and launch? Compare Docker Desktop + compose with a launcher script, Podman, a Docker Desktop extension, and bundling tools. State plainly what the student must already have installed in each case, licensing limits (Docker Desktop terms for education), and how an API key and persistent local data (volumes) are handled.

## Answer

Researched 2026-10-12 from vendor documentation and terms pages. Full findings: [../research/04-one-click-container-install.md](../research/04-one-click-container-install.md)

- A true one-click install is not possible for a student with nothing installed. Every option needs a container runtime first, and on macOS and Windows that is a separate desktop app running a Linux VM. Honest wording: "install Docker once, then double-click".
- Recommended: a prebuilt multi-arch image (amd64 + arm64) on a public registry (GitHub Container Registry preferred, since Docker Hub limits anonymous pulls to 100 per 6 hours per address), plus one `compose.yaml` and a launcher script per OS that starts the app and opens the browser. Nothing is built locally. Upgrades are the same double-click.
- Runtime: Docker Desktop on macOS and Windows, Docker Engine on Linux. Podman Desktop is the documented fallback (no licence terms, explicit Windows Home support, more onboarding steps). A Docker Desktop extension and a custom bundling installer are rejected.
- Windows needs WSL 2 (administrator rights, possible restart), hardware virtualization and 8 GB RAM. Docker's requirements list names only Pro, Enterprise and Education editions, so Windows Home is unverified and must be tested.
- Licence: Docker Desktop is free for personal and educational use by an individual student. The August 2026 agreement excludes coordinated use by a department or research group on a shared project, which may need a paid subscription. Docker Desktop cannot be bundled or redistributed.
- API key: a first-run screen in the app, stored in the data volume, never in the image or compose file. Publish the port on `127.0.0.1` only.
- Data: one named volume. It survives image upgrades, but uninstalling Docker Desktop destroys it, so the in-app export is the backup.
- Nothing was run. Step counts come from documentation, and unsigned launchers may be blocked by macOS Gatekeeper. Trial on a clean machine per OS before writing install instructions.
