FROM ghcr.io/linuxserver/inkscape@sha256:f18c1949494c746a126986214ecb995ad8ce97ca37ba54bee43045a9add1773f
USER root
ENV PYTHONDONTWRITEBYTECODE=1
COPY tools/upstream/inkscape/ /opt/creative/upstream/
COPY tools/site_mcp/ /opt/creative/
COPY .devcontainer/browser/site-mcp-service /etc/s6-overlay/s6-rc.d/svc-creative-mcp/run
COPY .devcontainer/browser/site-ipc-init /etc/s6-overlay/s6-rc.d/init-creative-ipc/run
RUN chmod 755 /etc/s6-overlay/s6-rc.d/svc-creative-mcp/run /etc/s6-overlay/s6-rc.d/init-creative-ipc/run \
    && printf 'longrun\n' > /etc/s6-overlay/s6-rc.d/svc-creative-mcp/type \
    && printf 'oneshot\n' > /etc/s6-overlay/s6-rc.d/init-creative-ipc/type \
    && printf '/etc/s6-overlay/s6-rc.d/init-creative-ipc/run\n' > /etc/s6-overlay/s6-rc.d/init-creative-ipc/up \
    && mkdir -p /etc/s6-overlay/s6-rc.d/svc-creative-mcp/dependencies.d \
                /etc/s6-overlay/s6-rc.d/init-creative-ipc/dependencies.d \
    && touch /etc/s6-overlay/s6-rc.d/init-creative-ipc/dependencies.d/init-services \
             /etc/s6-overlay/s6-rc.d/svc-creative-mcp/dependencies.d/init-creative-ipc \
    && if [ -d /etc/s6-overlay/user-bundles.d/user/contents.d ]; then \
         touch /etc/s6-overlay/user-bundles.d/user/contents.d/svc-creative-mcp; \
       else mkdir -p /etc/s6-overlay/s6-rc.d/user/contents.d \
         && touch /etc/s6-overlay/s6-rc.d/user/contents.d/svc-creative-mcp; fi

COPY web-ui/ /opt/creative/web-ui/
RUN python3 /opt/creative/web-ui/install.py
ENV SELKIES_WEB_ROOT=/usr/share/selkies/web
