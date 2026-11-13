ARG CKAN_DEV_IMAGE=docker.io/library/ckanext-auscope-core-ckan-dev:latest
FROM ${CKAN_DEV_IMAGE}

USER root
COPY tests/functional/requirements.txt /tmp/composite-functional-requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/composite-functional-requirements.txt

COPY . /srv/app/src_extensions/ckanext-auscope-composite
WORKDIR /srv/app/src_extensions/ckanext-auscope-composite
RUN python -m pip install --no-cache-dir --no-deps --no-build-isolation .

USER ckan
