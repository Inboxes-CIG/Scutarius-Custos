#!/bin/sh
# Start cron (daily logrotate for /var/log/remote/*.log), then rsyslog foreground.
cron || true
exec rsyslogd -n
