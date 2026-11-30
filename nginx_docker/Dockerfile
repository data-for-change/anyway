# the anyway image to take the static assets from; CI passes this commit's sha-tagged image
ARG ANYWAY_IMAGE=ghcr.io/data-for-change/anyway/anyway:latest
FROM ${ANYWAY_IMAGE} AS builder
RUN flask assets build

FROM nginx:stable
COPY --from=builder /anyway/static /opt/anyway/static
COPY default.conf /etc/nginx/conf.d/default.conf
COPY anyway_upstream.conf /etc/nginx/anyway_upstream.conf
COPY anyway_proxy.conf /etc/nginx/anyway_proxy.conf
