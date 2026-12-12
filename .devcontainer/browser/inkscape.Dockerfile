FROM lscr.io/linuxserver/inkscape:latest
# Register a native s6 service; the Alpine image did not start custom-services.d.
COPY creative-worker /etc/s6-overlay/s6-rc.d/svc-creative-worker/run
RUN command -v python3 \
    && chmod 755 /etc/s6-overlay/s6-rc.d/svc-creative-worker/run \
    && printf 'longrun\n' > /etc/s6-overlay/s6-rc.d/svc-creative-worker/type \
    && mkdir -p /etc/s6-overlay/s6-rc.d/svc-creative-worker/dependencies.d \
                /etc/s6-overlay/user-bundles.d/user/contents.d \
    && touch /etc/s6-overlay/s6-rc.d/svc-creative-worker/dependencies.d/init-services \
             /etc/s6-overlay/user-bundles.d/user/contents.d/svc-creative-worker
