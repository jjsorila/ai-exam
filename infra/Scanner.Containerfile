# The official scanner distribution supplies JVM bytecode and its POSIX launcher.
FROM --platform=linux/amd64 docker.io/sonarsource/sonar-scanner-cli@sha256:8bb84373f00346f9a579adb7ccb2999f8cd050ab7167fa9ae08a16069de03c84 AS distribution
FROM docker.io/library/sonarqube:26.3.0.120487-community
COPY --from=distribution /opt/sonar-scanner /opt/sonar-scanner
ENV SONAR_USER_HOME=/tmp/sonar-home
WORKDIR /tmp
ENTRYPOINT ["/opt/sonar-scanner/bin/sonar-scanner"]
CMD ["--version"]
