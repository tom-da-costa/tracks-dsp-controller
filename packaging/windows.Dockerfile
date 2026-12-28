# Windows executable (web app, with the simulated DSP as `sim`) cross-built with Wine.
#   docker buildx build --build-arg NAME=tracks-dsp-controller-windows-amd64 \
#     -f packaging/windows.Dockerfile -o dist .
FROM --platform=$BUILDPLATFORM node:22-alpine AS web
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build   # into /src/src/tracks_dsp_controller/web

FROM tobix/pywine:3.12 AS build
WORKDIR /src
COPY . .
COPY --from=web /src/src/tracks_dsp_controller/web ./src/tracks_dsp_controller/web
ARG NAME=tracks-dsp-controller-windows-amd64
RUN packaging/build_windows_wine.sh "$NAME"

FROM scratch
COPY --from=build /src/dist/ /
