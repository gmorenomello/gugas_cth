# One-click install for a containerized local web app

Research for ticket [04](../issues/04-one-click-container-install.md). Sources read on 2026-10-12. Primary sources only (vendor documentation, licence and terms pages). Anything not confirmed on such a page is marked **unverified**.

## The short answer

A true one-click install does not exist for a student with nothing installed. A container needs a container runtime, and on macOS and Windows every runtime is a separate desktop application that runs a Linux virtual machine. Installing it takes its own installer, an acceptance of terms, and on Windows possibly administrator rights and a restart.

What is achievable:

- **First time:** install one runtime (a standard installer), then download one small folder and double-click a launcher.
- **Every time after:** one double-click, which starts the app and opens the browser.
- **Upgrades:** the same double-click, because the launcher pulls the newest image.

So "one click" honestly means "one click to launch, after a one-time runtime install". The plan should say so in the install instructions rather than promise more.

## What the student must do, per OS

Counts are user actions for someone with nothing installed, using the recommended route (Docker Desktop on macOS and Windows, Docker Engine on Linux).

| OS | One-time runtime install | First launch of the app | Later launches |
|---|---|---|---|
| macOS | Download `Docker.dmg`, drag to Applications, open Docker, accept the agreement. No password on current versions. | Download the app folder, double-click the launcher. macOS may block a downloaded, unsigned launcher (see caveats). | One double-click |
| Windows | Enable WSL 2 if missing (administrator, possible restart), run the Docker Desktop installer (6 documented steps), start it, accept the terms. | Download the app folder, double-click the launcher. | One double-click |
| Linux | Install Docker Engine from the distribution repository or the convenience script (needs `sudo`), add the user to the `docker` group, log out and in. | Download the app folder, run the launcher. | One double-click or one command |

Sources for the table:

- macOS steps, no password, agreement must be accepted ("Docker Desktop won't run if you do not agree to the terms"): https://docs.docker.com/desktop/setup/install/mac-install/
- Windows steps, per-user install needs no administrator rights, but "Enabling WSL 2 for the first time also requires administrator privileges": https://docs.docker.com/desktop/setup/install/windows-install/
- `wsl --install` runs from an administrator PowerShell and is followed by a restart: https://learn.microsoft.com/en-us/windows/wsl/install
- Docker Desktop "may prompt you during installation to turn on WSL 2": https://docs.docker.com/desktop/features/wsl/
- Linux convenience script needs root or `sudo`, and is "not recommended for production environments": https://docs.docker.com/engine/install/ubuntu/
- `docker` group steps, log out and in, and "The `docker` group grants root-level privileges to the user": https://docs.docker.com/engine/install/linux-postinstall/

## System requirements that will exclude some students

| Runtime | macOS | Windows | Linux |
|---|---|---|---|
| Docker Desktop | Current and two previous major macOS releases, 4 GB RAM | Windows 10 22H2 (build 19045) or Windows 11 23H2 (build 22631) or higher, **listed editions: Enterprise, Pro, Education**; WSL 2.1.5 or later; 8 GB RAM; hardware virtualization on in BIOS/UEFI | Ubuntu, Debian, RHEL, Fedora on x86_64; KVM; systemd; 4 GB RAM; runs its own VM |
| Docker Engine | not available natively | not available natively | CentOS, Debian, Fedora, RHEL, Ubuntu and others; no VM |
| Podman Desktop | Podman engine installed during onboarding (system password) | Windows 10 build 19043 or later or Windows 11, "All editions" with WSL 2; 6 GB RAM for the Podman machine; administrator rights to enable WSL | Flatpak, plus Podman installed separately |
| Rancher Desktop | macOS 13 or higher | "Windows 11 (including Home edition)"; WSL must be installed first | .deb, .rpm or AppImage; x86_64; `/dev/kvm` |

Sources: https://docs.docker.com/desktop/setup/install/mac-install/ , https://docs.docker.com/desktop/setup/install/windows-install/ , https://docs.docker.com/desktop/setup/install/linux/ , https://docs.docker.com/engine/install/ , https://podman-desktop.io/docs/installation/windows-install , https://podman-desktop.io/docs/installation/macos-install , https://podman-desktop.io/docs/installation/linux-install , https://docs.rancherdesktop.io/getting-started/installation/

Two points need attention:

1. **Windows Home.** Docker's requirements list names only Enterprise, Pro and Education. The same page also says "Windows Home or Education editions only allow you to run Linux containers", which implies Home works for Linux containers (all this app needs). The page is inconsistent, so Home support is **unverified** and must be tested on a real Home machine. Many student laptops ship with Home. Podman Desktop ("All editions") and Rancher Desktop ("including Home edition") state Home support explicitly.
2. **Windows on Arm.** Docker Desktop for Windows Arm is "Early Access". Source: https://docs.docker.com/desktop/setup/install/windows-install/

Podman's own Windows tutorial says "you need Windows 11 or later", which conflicts with the Podman Desktop page that lists Windows 10. Treat Windows 10 with Podman as **unverified**. Source: https://github.com/containers/podman/blob/main/docs/tutorials/podman-for-windows.md

## Docker Desktop licence, as it applies to students

What the documentation says:

- Docker Desktop is free for "Small businesses (fewer than 250 employees AND less than $10 million in annual revenue)", "Personal use", "Education" and "Non-commercial open source projects". A paid subscription is required for larger organizations and "Government entities". Source: https://docs.docker.com/subscription/desktop-license/

What the agreement itself says (Docker Subscription Service Agreement, "Last updated on August 26, 2026"), quoted from https://www.docker.com/legal/docker-subscription-service-agreement/ :

- Personal subscriptions "are intended for individual, non-institutional use".
- "Educational Use. Use is limited to individual members of an educational organization enrolled in a classroom learning environment solely for academic or research purposes, or contribution to an open source project. Educational Use does not include use by multiple individuals under a coordinated arrangement intended to achieve institutional-scale usage through aggregated personal accounts. For example, where a number of individuals affiliated with the same educational institution, department, or research group intends to use Personal Service Subscriptions in connection with a shared project, initiative, or institutional function, such use requires procurement of an appropriate paid institutional Service."
- "Docker reserves the right to audit usage patterns and to determine whether any use under the Personal Service Subscriptions is allowed".
- "Government Entities shall not use Docker Desktop or access other Entitlements of the Services without a paid subscription for Services."
- Customers may not "distribute, license, sublicense, lease, rent, loan, or otherwise transfer the Services to any third party."

What this means for the product:

- A single student who installs Docker Desktop on their own machine to study falls within personal and educational use. This is the first-version scenario.
- If a department or research group later rolls the tool out to a cohort as a coordinated study (the ticket 01 answer mentions later research use), the "shared project, initiative, or institutional function" wording may require a paid institutional subscription. This is a reading of the text, not legal advice. The owner should confirm with Docker or the institution before any cohort rollout.
- Whether a public university counts as a "Government Entity" under the agreement is **unverified**.
- The app cannot bundle Docker Desktop in its own installer. The student must download it from Docker and accept the terms personally. Docker's installers have an `--accept-license` flag, but a script should not accept terms on the student's behalf.
- Whether a Docker account sign-in is required to use Docker Desktop is **unverified** (the sign-in documentation page returned 404).

Licence-free alternatives if the terms become a problem: Docker Engine on Linux is Apache 2.0 (https://docs.docker.com/engine/install/), and Podman shows an Apache 2.0 licence (https://github.com/containers/podman/blob/main/README.md). Rancher Desktop's licence was not stated on the page read, so it is **unverified**.

## Options compared

| Option | Student must already have | First-time effort | Fit for non-developers | Verdict |
|---|---|---|---|---|
| A. Docker Desktop + compose file + launcher script per OS, prebuilt image | Docker Desktop (Docker Engine on Linux) | Runtime installer, then one double-click | Good. Best documented, most common runtime. | **Recommended** |
| B. Podman Desktop + same compose file | Podman Desktop, Podman engine, a Podman machine, a compose provider | Installer plus an onboarding wizard with 3 to 4 stages | Fair. More onboarding steps, but no licence limits and explicit Windows Home support. | Documented fallback |
| C. Docker Desktop extension | Docker Desktop | Marketplace install, or a terminal command plus a settings change | Poor. The app would live in a Docker Desktop tab, not the browser, and would not work on Docker Engine or Podman. | Rejected |
| D. Prebuilt multi-arch image in a registry | Any runtime | None beyond the runtime | Not an alternative, a requirement. It removes the local build. | **Adopt with A** |
| E. Installer that bundles or bootstraps a runtime | Nothing | One installer in theory | Docker Desktop cannot be redistributed. Bundling Podman means owning a VM installer on three systems. | Rejected for version 1 |

Details and sources per option follow.

### A. Docker Desktop, a compose file and a launcher

- The launcher is a small script per OS (`.command` on macOS, `.bat` or `.cmd` on Windows, `.sh` on Linux). It checks that Docker is running, runs `docker compose up -d --pull always --wait`, then opens `http://localhost:<port>`.
- `docker compose up` flags: `-d` is "Detached mode: Run containers in the background", `--pull` accepts "always", "missing" or "never", `--wait` is "Wait for services to be running|healthy". Source: https://docs.docker.com/reference/cli/docker/compose/up/
- `docker desktop start` exists and can be called by the launcher when Docker Desktop is not running. Source: https://docs.docker.com/reference/cli/docker/desktop/start/ (minimum Docker Desktop version **unverified**).
- "Start Docker Desktop when you sign in to your computer" is disabled by default, so the launcher must handle a stopped Docker Desktop. Source: https://docs.docker.com/desktop/settings-and-maintenance/settings/
- On macOS, software that is not signed and notarized triggers a warning that macOS "can't verify that the app is free of malware", and the user must go to System Settings, Privacy & Security, "Open Anyway". Source: https://support.apple.com/en-us/102445 . That page describes apps; whether a downloaded `.command` script gets exactly the same treatment is **unverified** and must be tested. The equivalent Windows SmartScreen behaviour for a downloaded `.bat` file is also **unverified**.

### B. Podman and Podman Desktop

- On macOS "each Podman machine is backed by a virtual machine", and on Windows by "a virtualized Windows Subsystem for Linux (WSLv2) distribution". On Linux Podman runs natively with no VM. Source: https://podman.io/docs/installation
- Podman Desktop onboarding installs Podman, creates a Podman machine, and installs the `kubectl` and `compose` CLIs. On macOS it asks for the system password. Sources: https://podman-desktop.io/docs/installation/macos-install , https://podman-desktop.io/docs/installation/windows-install
- "The Podman installer no longer automatically installs WSL", so on Windows the student still runs `wsl --install` as administrator and may reboot. Source: https://github.com/containers/podman/blob/main/docs/tutorials/podman-for-windows.md
- `podman compose` is "a thin wrapper around an external compose provider such as docker-compose or podman-compose", which must be installed separately. Source: https://docs.podman.io/en/latest/markdown/podman-compose.1.html
- Podman "also listens for Docker API clients", so the same compose file should work. Source: same Windows tutorial. That the recommended compose file and launcher run unchanged on Podman is **unverified** until tested.
- Podman has no subscription terms, which is its main advantage over Docker Desktop.

### C. Docker Desktop extension

- An extension's frontend is "A web application displayed in a tab of the dashboard in Docker Desktop", with optional "containerized services running in the Docker Desktop VM". Source: https://docs.docker.com/extensions/extensions-sdk/architecture/
- "Docker Extensions run with elevated privileges on your host machine." Source: https://docs.docker.com/extensions/
- Outside the Marketplace, install is `docker extension install IMAGE[:TAG]` in a terminal, after disabling "Allow only extensions distributed through the Docker Marketplace". Source: https://docs.docker.com/extensions/non-marketplace/
- It still requires Docker Desktop, so it removes no step. It also contradicts the decided shape (a web app in the browser) and locks out Docker Engine and Podman users.

### D. Prebuilt multi-arch image

- A multi-platform image packages "multiple variants of the same application into a single image", and on pull "Docker selects the correct variant based on the host's architecture". Build with `docker buildx build --platform linux/amd64,linux/arm64 .` Source: https://docs.docker.com/build/building/multi-platform/
- This covers Intel and AMD machines (amd64) and Apple silicon and Windows Arm (arm64) from one tag, with no build on the student's machine.
- Registry choice: Docker Hub limits unauthenticated pulls to "100 per IPv4 address or IPv6 /64 subnet" per 6 hours, which a shared campus network address could exhaust. Source: https://docs.docker.com/docker-hub/usage/ . GitHub Container Registry states "You can also access public container images anonymously" and lists no pull rate limit on that page. Source: https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry . Whether GHCR applies an undocumented limit is **unverified**.

### E. Installers that bundle or bootstrap a runtime

- Docker Desktop cannot be bundled (agreement clause quoted above). Its installer does support unattended flags (`--quiet`, `--accept-license`, `--backend`), which is meant for administrators. Source: https://docs.docker.com/desktop/setup/install/windows-install/
- Podman is Apache 2.0 and could legally be bundled, but its installer does not install WSL and each machine still needs a Podman machine created. A custom installer would have to drive all of that on three operating systems.
- No primary source was found for a maintained tool that installs a runtime and an app in one step for end users. Treat the existence of such a tool as **unverified**. Not worth building for version 1.

## Supplying the API key safely

Facts:

- Docker: "Don't use environment variables to pass sensitive information, such as passwords, in to your containers", and recommends secrets. Source: https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/
- Compose secrets are mounted as files at `/run/secrets/<secret_name>` from a host file. Source: https://docs.docker.com/compose/how-tos/use-secrets/
- Anthropic: "Never include it directly in your code or configuration files", and each person "should obtain their own key". Source: https://support.claude.com/en/articles/9767949-api-key-best-practices-keeping-your-keys-safe-and-secure

Options:

| Method | Student effort | Risk |
|---|---|---|
| `.env` file next to the compose file | Must create and edit a hidden text file. Error-prone for non-developers. | Docker advises against it for secrets. Key sits in plain text in the download folder. |
| Compose secret file | Must create a text file with the key | Better isolation, same editing burden |
| First-run screen in the app | Paste the key into a form once | Key is stored in the data volume, in plain text unless the app encrypts it |

Recommendation: a first-run screen in the app. The key is stored in the data volume with restrictive file permissions, never in the image, the compose file or the logs, and never returned to the browser after saving. The settings screen lets the student replace or delete it. This is the only method that needs no file editing. Its weakness is that the key sits unencrypted on the student's disk, which is the same exposure as an `.env` file. Tell students to set a spend limit on the key (how to do so in the Claude Console is **unverified** here).

Related: publish the port on loopback only. Docker states "Publishing container ports is insecure by default" because the port becomes available "to the outside world as well", and that with `127.0.0.1` "only the Docker host can access the published container port". Source: https://docs.docker.com/engine/network/port-publishing/ . Without this, anyone on the same Wi-Fi could use the student's key through the app.

## Persisting data across upgrades

Facts:

- "Volumes are the preferred mechanism for persisting data generated by and used by Docker containers", and "A Docker data volume persists after you delete a container." Bind mounts suit cases where the host must reach the same files. Source: https://docs.docker.com/engine/storage/volumes/
- On `docker compose up`, when the image or configuration changed, Compose stops and recreates the containers and mounted volumes are kept. Source: https://docs.docker.com/reference/cli/docker/compose/up/
- `docker compose down` does not remove named volumes. `-v` / `--volumes` does. Source: https://docs.docker.com/reference/cli/docker/compose/down/
- Uninstalling Docker Desktop "destroys Docker containers, images, volumes, and other Docker-related data local to the machine". Source: https://docs.docker.com/desktop/uninstall/
- Docker Desktop's "Clean up data" action "destroys all Docker containers and images local to the machine". The page does not say whether volumes survive, so assume they do not (**unverified**). Source: https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/

| | Named volume | Bind mount to a host folder |
|---|---|---|
| Survives app upgrade (new image) | Yes | Yes |
| Survives uninstalling Docker Desktop | No | Yes |
| Student can see and back up the files | No, they live inside the runtime's VM | Yes |
| Same behaviour on all three systems | Yes | Path and permission differences per OS |
| Docker's stated preference | Yes | Only when host access is needed |

Recommendation: one named volume for the database, uploaded PDFs and the key. It behaves identically on every system and needs no path configuration. Cover its weakness with the export the product already has (ticket 01: export at any time) and a plain warning in the instructions that uninstalling or resetting Docker Desktop deletes the data. The launcher must never run `down -v`. Database schema changes between versions must be migrated by the app on start, since the volume outlives the image.

Bind-mount performance and file-locking problems on macOS and Windows are widely reported but were not confirmed on a primary source in this pass, so they are **unverified** and not used as an argument here.

## Recommendation

1. Publish a prebuilt multi-arch image (`linux/amd64` and `linux/arm64`) to a public registry. Prefer GitHub Container Registry over Docker Hub because of Docker Hub's per-address pull limit.
2. Ship a small download: one `compose.yaml`, three launchers (macOS, Windows, Linux) and a one-page instruction sheet. The launcher starts Docker if needed, pulls and starts the app, and opens the browser.
3. Name Docker Desktop as the runtime for macOS and Windows and Docker Engine for Linux. Document Podman Desktop as the fallback for Windows Home machines where Docker Desktop will not install, and for anyone who cannot accept Docker's terms.
4. Take the API key in a first-run screen and store it in the data volume. Publish the port on `127.0.0.1` only.
5. Keep all data in one named volume. Rely on the in-app export for backup.
6. Describe the install honestly as "install Docker once, then double-click".

## Caveats

- **The runtime install is the real cost and cannot be removed.** On Windows it can involve administrator rights, enabling virtualization in BIOS/UEFI, WSL 2 and a restart. Some students will fail here, and no launcher can help them. A hosted version is the only way to remove this step, and that is outside the decided shape.
- **Windows Home support in Docker Desktop is unclear** in Docker's own requirements. Test before promising it.
- **Licence:** free for an individual student. A coordinated cohort rollout by an institution or research group may need a paid Docker subscription under the August 2026 agreement. Podman avoids this.
- **Unsigned launchers** may be blocked by macOS Gatekeeper and possibly Windows SmartScreen. The instruction sheet needs the "Open Anyway" steps, or the scripts need signing. Untested.
- **Hardware:** Docker Desktop on Windows asks for 8 GB RAM. Older student laptops may struggle.
- **Data loss** on Docker Desktop uninstall or reset, mitigated only by export.
- **Podman compatibility** of the compose file and launchers is assumed from Podman's Docker API support, not tested.
- Nothing in this document was run. Every step count comes from documentation, and a trial on a clean machine per OS should precede the install instructions.
