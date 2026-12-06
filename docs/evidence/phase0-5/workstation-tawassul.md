# Phase 0 workstation evidence - Tawassul

Captured: 2026-11-29T17:05:06.2302883+05:00
Repository drive free space: 6.3 GB
Checker exit code: 1
Docker hello-world exit code: 0

## Environment checker
```text
[OK]   windows       Microsoft Windows 11 Pro build 26200
[FAIL] wsl2          Set up an Ubuntu distribution using WSL version 2 (wsl --list --verbose).
[OK]   git           git version 2.50.0.windows.1
[FAIL] gh            The term 'gh' is not recognized as the name of a cmdlet, function, script file, or operable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
[FAIL] github login  The term 'gh' is not recognized as the name of a cmdlet, function, script file, or operable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
[FAIL] python        py exited with 103. No suitable Python runtime found
Pass --list (-0) to see all detected environments on your machine
or set environment variable PYLAUNCHER_ALLOW_INSTALL to use winget
or open the Microsoft Store to the requested version.
[FAIL] disk free     At least 40 GB free is required for images and k3d; found 6.3 GB on C:\.
[FAIL] node          node exited with 1.
[OK]   docker        Docker version 29.9.3, build 5457199
[OK]   compose       Docker Compose version v5.7.1
[OK]   daemon        linux 29.9.3
[OK]   kubectl       Client Version: v1.36.1
[FAIL] helm          The term 'helm' is not recognized as the name of a cmdlet, function, script file, or operable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
[FAIL] k3d           The term 'k3d' is not recognized as the name of a cmdlet, function, script file, or operable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
```

## Docker hello-world
```text

Hello from Docker!
This message shows that your installation appears to be working correctly.

To generate this message, Docker took the following steps:
 1. The Docker client contacted the Docker daemon.
 2. The Docker daemon pulled the "hello-world" image from the Docker Hub.
    (amd64)
 3. The Docker daemon created a new container from that image which runs the
    executable that produces the output you are currently reading.
 4. The Docker daemon streamed that output to the Docker client, which sent it
    to your terminal.

To try something more ambitious, you can run an Ubuntu container with:
 $ docker run -it ubuntu bash

Share images, automate workflows, and more with a free Docker ID:
 https://hub.docker.com/

For more examples and ideas, visit:
 https://docs.docker.com/get-started/

```
