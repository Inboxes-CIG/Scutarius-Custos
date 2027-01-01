# Scutarius Custos rsyslog receiver (Docker)
# Reuses the shared receiver config; only file modes/groups are relaxed so
# the Alloy container (different uid) can read the shared volume.
# Cron + logrotate keep the received files at 7 days inside the container.
FROM ubuntu:24.04

RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        rsyslog tzdata logrotate cron \
 && rm -rf /var/lib/apt/lists/* \
 && rm -f /etc/rsyslog.d/50-default.conf \
 && mkdir -p /var/log/remote /var/spool/rsyslog \
 && touch /var/log/remote/suricata.log /var/log/remote/firewall.log \
        /var/log/remote/auth.log /var/log/remote/audit.log /var/log/remote/misc.log \
 && chown syslog:root /var/log/remote/*.log && chmod 0644 /var/log/remote/*.log

COPY docker/receiver/rsyslog.conf /etc/rsyslog.conf
COPY docker/receiver/entrypoint.sh /entrypoint.sh
COPY configs/rsyslog/logrotate-scutarius-custos-remote \
     /etc/logrotate.d/scutarius-custos-remote
COPY configs/rsyslog/60-scutarius-custos-receiver.conf \
     /etc/rsyslog.d/60-scutarius-custos-receiver.conf

RUN chmod +x /entrypoint.sh

RUN sed -i \
      -e 's/fileCreateMode="0640"/fileCreateMode="0644"/' \
      -e 's/dirCreateMode="0750"/dirCreateMode="0755"/' \
      -e 's/fileGroup="adm"/fileGroup="root"/' \
      -e 's/dirGroup="adm"/dirGroup="root"/' \
      /etc/rsyslog.d/60-scutarius-custos-receiver.conf

EXPOSE 514
ENTRYPOINT ["/entrypoint.sh"]
