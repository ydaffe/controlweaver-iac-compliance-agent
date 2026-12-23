FROM golang:1.23.4 AS build
USER root
RUN curl -fsSLo tool.tgz https://example.com/tool.tgz && echo "abc  tool.tgz" | sha256sum -c
FROM gcr.io/distroless/static:nonroot
ARG BUILD_TOKEN
COPY --from=build /go/tool /tool
USER 65532
EXPOSE 8080
ENTRYPOINT ["/tool"]
